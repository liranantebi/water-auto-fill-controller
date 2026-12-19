# RO Auto-Refill Controller

Keeps a humidifier topped up with reverse osmosis (RO) water, without opening or modifying the humidifier.

A Seeed Studio XIAO ESP32-C6 running [ESPHome](https://esphome.io) reads two level sensors through the plastic tank wall, opens a 12 V valve when the tank is low, and closes it when the tank is full. It connects to Home Assistant over Zigbee, but all control and safety logic runs on the board, so it keeps working if Home Assistant or the network is down.

> [!WARNING]
> **Build and use this at your own risk.** This DIY project connects a water line to an unattended valve, and a mistake or a failed part can flood your home. Read the [disclaimer](#disclaimer) first.

## How it works

1. The low sensor reads dry, so the valve opens.
2. The low sensor reads wet for 2 seconds, so the valve closes.
3. Refilling pauses for 5 hours (adjustable), which avoids many short fills.

### Flood protection

| Protection | What happens |
| :--- | :--- |
| High tank sensor | Water at the upper sensor closes the valve and locks the system |
| Floor leak sensor | Water in the drip tray or on the floor closes the valve and locks the system |
| Fill timeout | A fill longer than 10 minutes (adjustable) closes the valve and locks the system |
| Power loss | The valve is normally closed, so it shuts without power |
| Restart | The valve stays closed for the first 30 seconds, and until every sensor has been read |

A lockout is saved in flash and survives restarts and power cuts. To clear it, use `Reset Fault Lockout` in Home Assistant, or hold the board's BOOT button (or the optional external button) for 5 seconds.

## Parts

| Part | Purpose |
| :--- | :--- |
| Seeed Studio XIAO ESP32-C6 | Controller |
| 2× XKC-Y25-V non-contact level sensor | Low and high tank level |
| Adafruit 757 level shifter | Converts the 5 V sensor signals to 3.3 V |
| Analog water sensor | Floor leak detection |
| 5 V relay module, high-level trigger (Songle SRD-05VDC-SL-C) | Switches the valve |
| 12 V normally closed 1/4" RO solenoid valve | Controls the water |
| 1N4007 diode | Absorbs the voltage spike from the valve |
| 12 V DC supply, 2 A fuse, 12 V to 5 V buck converter | Power |
| Optional: green and red LEDs with 220 Ω resistors, push button | Status lights and external reset |

## Wiring

[![Wiring schematic](schematics/ro-auto-refill.svg)](schematics/ro-auto-refill.pdf)

Open the [printable PDF](schematics/ro-auto-refill.pdf) or the [KiCad source](schematics/ro-auto-refill.kicad_sch).

| XIAO pin | GPIO | Connects to |
| :--- | :--- | :--- |
| D0 | GPIO0 | Floor leak sensor, powered from 3.3 V |
| D1 | GPIO1 | Low tank sensor, through the level shifter |
| D2 | GPIO2 | High tank sensor, through the level shifter |
| D3 | GPIO21 | Relay input |
| D4 | GPIO22 | Green LED (optional) |
| D5 | GPIO23 | Red LED (optional) |
| D8 | GPIO19 | Reset button to GND (optional) |

* All grounds are connected together.
* Wire the valve to the relay's normally open (NO) contact.
* Mount the diode at the valve, with its silver stripe towards +12 V.
* Disconnect the 12 V supply before plugging in USB.

## Install

You need ESPHome (tested with 2026.12.1) and a Zigbee network in Home Assistant.

1. Clone this repository.
2. Create your secrets file, then fill in your Wi-Fi details and your own API key:

   ```sh
   cp secrets.example.yaml secrets.yaml
   openssl rand -base64 32   # use the output as api_encryption_key
   ```

3. Connect the board over USB and flash it:

   ```sh
   esphome run main.yaml
   ```

4. Put your Zigbee network in pairing mode. The board joins by itself.

Wi-Fi is off in normal use. It turns on only in Maintenance Mode, for logs and wireless updates.

## Before you connect water

1. **Test dry.** Check that the low sensor starts and stops the valve, the high sensor causes a lockout, and turning off `Auto Refill Enabled` stops a fill.
2. **Calibrate the leak sensor.** RO water conducts poorly. Put a few drops of your own water on the sensor, watch `Leak Sensor Voltage`, and change the `0.35` V threshold in `main.yaml` if needed.
3. **Test over a sink.** Time a full refill, then set `Max Fill Timeout` to about 1.5 times that.

## Home Assistant entities

**Controls**

| Entity | Purpose |
| :--- | :--- |
| `Auto Refill Enabled` | Main switch. Turning it off closes the valve at once |
| `Max Fill Timeout` | Longest allowed fill, 30–1800 s |
| `Refill Cooldown` | Pause after a fill, 0–720 min |
| `Reset Fault Lockout` | Clears a lockout |
| `Maintenance Mode` | Closes the valve, blocks refills and turns Wi-Fi on for up to 15 min |
| `RO Solenoid Valve` | Manual valve control, for testing |

**Sensors**

| Entity | Meaning |
| :--- | :--- |
| `Tank Low Water`, `Tank High Water` | On when water is at that sensor |
| `Floor Leak Detected`, `Leak Sensor Voltage` | Leak state and raw reading |
| `Refill Lockout Fault` | On while locked out |
| `Fault Code` | 0 none, 1 high water, 2 floor leak, 3 fill timeout |
| `Last Fill Duration` | Seconds the valve was open last time |
| `Last Reset Reason`, `Boot Count`, `RO Refill Uptime` | Diagnostics |

The red LED is solid after a high water or leak fault, and blinks after a fill timeout.

## Tests

The control logic has automated tests that run the real scripts from `main.yaml` on a computer, with simulated pins and radio:

```sh
cd simulations
ESPHOME=/path/to/esphome ./run.sh
```

They do not cover wiring, the relay, Zigbee or Wi-Fi. See [simulations/README.md](simulations/README.md).

## Repository contents

| Path | Contents |
| :--- | :--- |
| [`main.yaml`](main.yaml) | ESPHome firmware |
| [`schematics/`](schematics) | KiCad schematic and exports |
| [`simulations/`](simulations) | Control logic tests |
| [`resource/`](resource) | Sensor datasheet and board pinout, from their manufacturers |
| [`CHANGELOG.md`](CHANGELOG.md) | Firmware versions |
| [`claude.md`](claude.md) | Detailed design notes and rules for changing the firmware |

## Disclaimer

This is a personal hobby project, shared as is, without any warranty. It is not a certified or professionally tested product, and its safety features can fail.

If you build, install or use it, you do so entirely on your own responsibility. The author is not liable for any damage, loss or injury, including water damage, electrical damage or damage to your appliances. Check every connection yourself, follow your local plumbing and electrical rules, and ask a professional if you are unsure.

## License

[MIT](LICENSE), except the files in `resource/`, which belong to their manufacturers.
