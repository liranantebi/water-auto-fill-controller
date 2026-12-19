# Water Auto-Fill Controller

An automated, fail-safe water delivery system, for tap water or filtered water such as Reverse Osmosis (RO), built around a **Seeed Studio XIAO ESP32-C6** running **ESPHome (Native Zigbee)**. Designed to keep a humidifier topped off automatically without modifying the appliance's internal electronics, while providing multi-layer flood protection and Home Assistant integration.

---

## Why This Design?

* **Non-Invasive, Any Water:** Works with tap water and RO water. RO water has very low electrical conductivity (low TDS), which contact sensors can miss, and the humidifier's internal 3-wire harness uses a proprietary digital bus. Using external **XKC-Y25-V** non-contact capacitive sensors senses water through the plastic tank wall with zero modification to the humidifier.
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
| **Plumbing** | 12V NC 1/4" Solenoid Valve | Food-grade valve, rated for the line pressure; stays closed with no power |
| **Spike Protection** | 1N4007 Flyback Diode | Wired across solenoid leads (silver stripe on `+12V`) |
| **Power** | 12V DC Supply + 12V→5V 5A Buck Converter | Single 12V input powers valve, 5V sensors, relay, and XIAO |
| **Status Indicators** | Optional Green & Red LEDs (220–330Ω resistors) | Visual refill and fault/timeout status |

---

## Pinout & Wiring Map (Seeed XIAO ESP32-C6)

All negative (`GND`) rails (3.3V, 5V, and 12V) share a **common ground**.

Full wiring: [`schematics/water-auto-fill-controller.svg`](schematics/water-auto-fill-controller.svg) (printable: `.pdf`). Edit `schematics/water-auto-fill-controller.kicad_sch` in KiCad, never the exports.

| XIAO Pin | GPIO | Connected Component | Notes |
| :--- | :--- | :--- | :--- |
| **Internal** | `GPIO3` | RF Switch Enable | Software-only (LOW = enabled) |
| **Internal** | `GPIO14` | Ceramic Antenna Select | Software-only (LOW = onboard ceramic) |
| **Internal** | `GPIO9` | Onboard `BOOT` button | Hold 5s to clear a lockout (never hold while powering up) |
| **Internal** | `GPIO15` | Onboard Yellow `USER` LED | Pulses every 5s as a visual heartbeat |
| **D0** | `GPIO0` | Floor Leak Sensor (`S`) | Powered by `3V3`; read via 12dB ADC |
| **D1** | `GPIO1` | Low Tank XKC-Y25-V | Via Adafruit 757 (`B1 → A1`) |
| **D2** | `GPIO2` | High Tank XKC-Y25-V | Via Adafruit 757 (`B2 → A2`) |
| **D3** | `GPIO21` | Relay `IN` / MOSFET `Signal (+)` | Active-HIGH valve trigger |
| **D4** | `GPIO22` | Optional Green/Blue LED | ON while refilling |
| **D5** | `GPIO23` | Optional Red LED | Solid = High/Leak fault · Blinking = Timeout |
| **D8** | `GPIO19` | Optional external reset button | Button to `GND`, internal pull-up; hold 5s to clear a lockout |

---

## Control & Multi-Layer Safety Logic

### Normal Operation & Anti-Short-Cycling

1. **Start Fill:** When `Tank Low Water` goes `OFF` (dry), `Auto Refill Enabled` is `ON`, no fault is active, and no cooldown is running, the controller opens `Solenoid Valve`.
2. **Stop Fill:** When `Tank Low Water` turns `ON` (wet) for 2 seconds, the valve closes.
3. **Post-Fill Cooldown:** After a normal fill completes, automatic refilling pauses for a configurable **Refill Cooldown** (default **5 hours / 300 min**). This prevents nighttime relay chatter and (with RO water) reduces membrane TDS creep while keeping all safety sensors active 24/7.

### Three Layers of Defense

* **1st Level — High Tank Sensor (`Tank High Water`):** If water ever reaches the upper sensor, the valve slams shut immediately and latches `Refill Lockout Fault` (solid Red LED).
* **2nd Level — Floor Leak Sensor (`Floor Leak Detected`):** Monitors analog voltage on `GPIO0` (default threshold `> 0.35 V`, tunable for the water used). Any leak immediately closes the valve and latches `Refill Lockout Fault` (solid Red LED).
* **3rd Level — Max Fill Timeout (`Max Fill Timeout`):** Configurable safety timer (default **10 min / 600 s**). If the valve stays open too long, it forces the valve closed and latches lockout (blinking Red LED).

*(All latched faults require manually toggling **Reset Fault Lockout** in Home Assistant, or holding the onboard **BOOT** button or the optional external reset button for 5 seconds, to resume automatic refilling. A latched fault is saved in flash and survives reboots and power cuts.)*

### Maintenance Mode (Logs & Wireless Updates)

Zigbee cannot carry log text, and ESPHome has no firmware updates over Zigbee. Wi-Fi is used for both, but only while `Maintenance Mode` is `ON`:

* **ON:** closes the valve, blocks all refills (also manual ones), then starts Wi-Fi. Leak and High sensors still latch faults.
* **OFF:** by hand, by itself after 15 min, or by any reboot. Wi-Fi stops and refilling continues if needed. Turning it `ON` again restarts the 15 min.
* **Updates:** an update that resets within its first minute is rolled back to the previous firmware. After 10 such boots in a row the chip pauses 1 min in ESPHome safe mode, with the valve pin held LOW and Wi-Fi off.
* **Secrets:** `main.yaml` needs `secrets.yaml` (ignored by git); see `secrets.example.yaml`.

### Boot & Zigbee Sync

* **Boot:** Restores any latched fault, then keeps the valve blocked until all three sensors have delivered a real reading and another 30 s have passed, then acts on those readings. Each restart also restarts `Max Fill Timeout`, so without this wait a device that keeps restarting could fill without limit. Boot never clears a fault.
* **Sync:** On joining and every 60 s, current states are re-sent to Home Assistant with `zigbee.report`. Nothing is sent while the device is not joined.
* **Joining:** A failed join attempt is retried without a restart, up to 10 times and then every 10 min. This needs the join filter in `on_boot` (priority 200): without it, ESPHome reboots after each attempt that fails halfway.

---

## Changing the Firmware (read before editing `main.yaml`)

The control logic has automated tests in `simulations/`. They run the real scripts from `main.yaml` on a computer with faked pins and radio. See `simulations/README.md`.

1. **After every change to `main.yaml`**, run `cd simulations && ESPHOME=/path/to/esphome ./run.sh` (about 2 minutes, needs ESPHome; use the version that Home Assistant builds with, currently 2026.12.1). All tests must pass. Also run `esphome compile main.yaml` (needs `secrets.yaml`), because the simulation does not cover pins, Zigbee or Wi-Fi.
2. **When behaviour changes, update `simulations/test_logic.py` in the same change:** add or adjust a test for it. For a bug fix, add a test that fails without the fix. Never loosen a safety test just to make it pass.
3. **When the structure of `main.yaml` changes** (pins, platforms, entity IDs, section comments), update `simulations/make_sim.py`. It rewrites `main.yaml` by matching text, so renames can break it.
4. **Raise the firmware version** (`project: version:` in `main.yaml`) for every change that will be flashed, and describe it at the top of `CHANGELOG.md`. Always name the version when discussing a log or a bug.
5. **Update this file** when behaviour, defaults, or entities change.
6. **When a pin or wire changes**, update `schematics/water-auto-fill-controller.kicad_sch`, raise its `rev`, and run `schematics/export.sh`. It checks for unconnected pins, not whether the pins match `main.yaml`, so compare those by hand.

The project was called "RO Auto-Refill" before firmware 1.3.2, so older logs and commits use `ro-auto-refill`, `RO Solenoid Valve` and `RO Refill Uptime`. The internal ID `ro_valve` is unchanged: the tests share it with the old firmware.

Rules that past bugs taught us:

* Never call `publish_state()` or `invalidate_state()` on a sensor to refresh Home Assistant. The tank sensors only publish when their pin changes, so a forced value hides the real one. Use `zigbee.report`.
* Closing the valve runs `script.stop: max_fill_timer`. Inside that script, closing the valve must be the last step, or the lockout after it never happens.
* Wi-Fi and the API must keep `reboot_timeout: 0s`. The defaults reboot the device when there is no network.
* Add new Zigbee entities at the end of their list. Inserting one earlier renumbers the endpoints of the existing ones.
* Every binary sensor sent over Zigbee needs `trigger_on_initial_state: true`, otherwise Home Assistant never gets its first state after a boot. The two buttons must not have it.
* After an ESPHome update, check that the join filter still matches `app_signal_handler` in ESPHome's `zigbee_esp32.cpp`. The simulation does not cover it.
* If the valve pin changes, change it in `safe_mode` too.
* Never clear `refill_lockout` or `fault_code` anywhere except `Reset Fault Lockout` (both buttons call that same switch).

---

## Home Assistant (Zigbee) Entities

### Controls

* **`Auto Refill Enabled`:** Master toggle and **remote emergency stop**—turning this `OFF` immediately closes the valve, clears any active cooldown, and blocks future refills.
* **`Max Fill Timeout`:** Configurable safety cutoff (`30–1800 s`, saved in flash).
* **`Refill Cooldown`:** Configurable post-fill wait timer (`0–720 min`, saved in flash; set to `0` to disable for testing).
* **`Reset Fault Lockout`:** Momentary switch to clear a latched High-water, Leak, or Timeout fault.
* **`Maintenance Mode`:** Closes the valve, blocks refills and turns Wi-Fi on for logs and wireless updates. Turns itself off after 15 min.
* **`Solenoid Valve`:** Manual valve switch for bench testing and debugging (still protected by local safety guards).

### Sensors

* **`Tank Low Water`** / **`Tank High Water`**
* **`Floor Leak Detected`** & **`Leak Sensor Voltage`** (raw ADC voltage for calibration)
* **`Refill Lockout Fault`**
* **`Fault Code`**: 0 none · 1 high water · 2 floor leak · 3 fill timeout
* **`Last Reset Reason`**: 1 power on · 3 software (update) · 4 crash · 5/6/7 watchdog · 9 brownout · 11 USB
* **`Boot Count`**: boots since the flash was last erased; a fast rise means a reboot loop
* **`Last Fill Duration`**: seconds the valve was open last time; use it to set `Max Fill Timeout`
* **`Uptime`** (60-second Zigbee keep-alive heartbeat)

---

## Testing & Deployment Checklist

1. **Bench-test dry** before connecting plumbing—verify Low starts/stops the valve, High latches lockout, and `Auto Refill Enabled = OFF` stops an active fill.
2. **Calibrate the floor leak sensor** with a few drops of the water you will use (RO water gives the weakest signal) and adjust the `0.35 V` threshold in YAML if needed.
3. **Live-test over a sink/drain** to time a full refill after a 5-hour cooldown, then set `Max Fill Timeout` to \~1.5× that duration.