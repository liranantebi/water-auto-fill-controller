# Automated RO Water Refill System

An automated, fail-safe Reverse Osmosis (RO) water delivery system built around a **Seeed Studio XIAO ESP32-C6** running **ESPHome (Native Zigbee)**. Designed to keep a humidifier topped off automatically without modifying the appliance's internal electronics, while providing multi-layer flood protection and Home Assistant integration.

---

## Why This Design?

* **Non-Invasive & RO-Water Compatible:** Pure pre-mineralized RO water has very low electrical conductivity (low TDS), and the humidifier's internal 3-wire harness uses a proprietary digital bus. Using external **XKC-Y25-V** non-contact capacitive sensors senses water through the plastic tank wall with zero modification to the humidifier.
* **100% Local Safety Logic:** All fill control, fault latching, and safety timers run locally on the ESP32-C6. Even if Home Assistant reboots or the Zigbee network drops mid-fill, the controller still shuts the valve off safely.
* **Hardware Fail-Safe:** Pairing a **Normally Open (NO)** relay contact with a **Normally Closed (NC)** 12V solenoid valve guarantees that any power outage immediately stops water flow.

---

## Hardware & Bill of Materials

| Category | Component | Role |
| :--- | :--- | :--- |
| **Microcontroller** | Seeed Studio XIAO ESP32-C6 (4MB) | Runs ESPHome + Native Zigbee (End Device) |
| **Tank Level Sensors** | 2× XKC-Y25-V Non-Contact Sensors | **Low:** Normal fill/stop · **High:** 1st-level overflow cutoff |
| **Level Shifting** | Adafruit 757 (4-Ch Bi-Directional) | Drops 5V XKC-Y25-V sensor outputs to 3.3V for ESP32-C6 GPIOs |
| **Leak Detection** | Red Conductive Water Sensor | Sits in drip tray / floor; analog ADC 2nd-level defense |
| **Valve Driver** | Songle SRD-05VDC-SL-C Relay *(H-trigger)* | Switches 12V solenoid *(drop-in swappable with opto-isolated MOSFET)* |
| **Plumbing** | 12V NC 1/4" RO Solenoid Valve | Food-grade valve; stays closed with no power |
| **Spike Protection** | 1N4007 Flyback Diode | Wired across solenoid leads (silver stripe on `+12V`) |
| **Power** | 12V DC Supply + 12V→5V 5A Buck Converter | Single 12V input powers valve, 5V sensors, relay, and XIAO |
| **Status Indicators** | Optional Green & Red LEDs (220–330Ω resistors) | Visual refill and fault/timeout status |

---

## Pinout & Wiring Map (Seeed XIAO ESP32-C6)

All negative (`GND`) rails (3.3V, 5V, and 12V) share a **common ground**.

| XIAO Pin | GPIO | Connected Component | Notes |
| :--- | :--- | :--- | :--- |
| **Internal** | `GPIO3` | RF Switch Enable | Software-only (LOW = enabled) |
| **Internal** | `GPIO14` | Ceramic Antenna Select | Software-only (LOW = onboard ceramic) |
| **Internal** | `GPIO15` | Onboard Yellow `USER` LED | Pulses every 5s as a visual heartbeat |
| **D0** | `GPIO0` | Floor Leak Sensor (`S`) | Powered by `3V3`; read via 12dB ADC |
| **D1** | `GPIO1` | Low Tank XKC-Y25-V | Via Adafruit 757 (`B1 → A1`) |
| **D2** | `GPIO2` | High Tank XKC-Y25-V | Via Adafruit 757 (`B2 → A2`) |
| **D3** | `GPIO21` | Relay `IN` / MOSFET `Signal (+)` | Active-HIGH valve trigger |
| **D4** | `GPIO22` | Optional Green/Blue LED | ON while refilling |
| **D5** | `GPIO23` | Optional Red LED | Solid = High/Leak fault · Blinking = Timeout |

---

## Control & Multi-Layer Safety Logic

### Normal Operation & Anti-Short-Cycling

1. **Start Fill:** When `Tank Low Water` goes `OFF` (dry), `Auto Refill Enabled` is `ON`, no fault is active, and no cooldown is running, the controller opens `RO Solenoid Valve`.
2. **Stop Fill:** When `Tank Low Water` turns `ON` (wet) for 2 seconds, the valve closes.
3. **Post-Fill Cooldown:** After a normal fill completes, automatic refilling pauses for a configurable **Refill Cooldown** (default **5 hours / 300 min**). This prevents nighttime relay chatter and reduces RO membrane TDS creep while keeping all safety sensors active 24/7.

### Three Layers of Defense

* **1st Level — High Tank Sensor (`Tank High Water`):** If water ever reaches the upper sensor, the valve slams shut immediately and latches `Refill Lockout Fault` (solid Red LED).
* **2nd Level — Floor Leak Sensor (`Floor Leak Detected`):** Monitors analog voltage on `GPIO0` (default threshold `> 0.35 V`, tunable for pure RO water). Any leak immediately closes the valve and latches `Refill Lockout Fault` (solid Red LED).
* **3rd Level — Max Fill Timeout (`Max Fill Timeout`):** Configurable safety timer (default **10 min / 600 s**). If the valve stays open too long, it forces the valve closed and latches lockout (blinking Red LED).

*(All latched faults require manually toggling **Reset Fault Lockout** in Home Assistant to resume automatic refilling.)*

---

## Home Assistant (Zigbee) Entities

### Controls

* **`Auto Refill Enabled`:** Master toggle and **remote emergency stop**—turning this `OFF` immediately closes the valve, clears any active cooldown, and blocks future refills.
* **`Max Fill Timeout`:** Configurable safety cutoff (`30–1800 s`, saved in flash).
* **`Refill Cooldown`:** Configurable post-fill wait timer (`0–720 min`, saved in flash; set to `0` to disable for testing).
* **`Reset Fault Lockout`:** Momentary switch to clear a latched High-water, Leak, or Timeout fault.
* **`RO Solenoid Valve`:** Manual valve switch for bench testing and debugging (still protected by local safety guards).

### Sensors

* **`Tank Low Water`** / **`Tank High Water`**
* **`Floor Leak Detected`** & **`Leak Sensor Voltage`** (raw ADC voltage for RO water calibration)
* **`Refill Lockout Fault`**
* **`RO Refill Uptime`** (60-second Zigbee keep-alive heartbeat)

---

## Testing & Deployment Checklist

1. **Bench-test dry** before connecting plumbing—verify Low starts/stops the valve, High latches lockout, and `Auto Refill Enabled = OFF` stops an active fill.
2. **Calibrate the floor leak sensor** with a few drops of your actual pure RO water and adjust the `0.35 V` threshold in YAML if needed.
3. **Live-test over a sink/drain** to time a full refill after a 5-hour cooldown, then set `Max Fill Timeout` to \~1.5× that duration.