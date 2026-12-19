# Firmware Versions

The running version is in the boot log: `Project diy.ro-auto-refill version X.Y.Z`.
Firmware before 1.1.1 does not print a version, so identify it by its `compiled on` time.

Numbering: last digit = fix or no behaviour change, middle = new or changed behaviour, first = major redesign.

## 1.3.0 - not flashed yet

* New switch `Maintenance Mode`: closes the valve, blocks refills and turns Wi-Fi on for live logs and wireless updates.
  It turns itself off after 15 min and after any reboot. Wi-Fi is never on otherwise.
* New sensors: `Fault Code`, `Last Reset Reason`, `Boot Count`, `Last Fill Duration`.
* Optional external reset button on D8 (GPIO19) to GND: hold 5 s to clear a lockout, same as the BOOT button.
* An update that resets within its first minute is rolled back to the previous firmware.
* Needs `secrets.yaml` (see `secrets.example.yaml`). Flash this version over USB, then re-pair the device.

## 1.2.0 - not flashed yet

* Hold the onboard BOOT button for 5 s to clear a lockout without Home Assistant. Ignored when there is no fault.

## 1.1.1 - not flashed yet

* Adds the firmware version. Same control logic as 1.1.0.

## 1.1.0 - compiled 2026-12-18 19:35:17, ESPHome 2026.12.1 (ESP-IDF 6.1.1)

* Faults are saved in flash and survive reboots. Only `Reset Fault Lockout` clears them.
* Boot checks all three sensors before the valve may open.
* States are re-sent with `zigbee.report`, and only while joined.
* Fixed: the fill timeout closed the valve but never locked out.
* Fixed: the 60 s sync could hide a high-water alarm.
* Fixed: Reset and re-enabling auto refill now act at once.
* Logs the reset reason at boot.
* Bench log `2026-12-18 19:40.txt`: no reboot in the 56 s recorded (1.0.0 rebooted every 13 s).

## 1.0.0 - compiled 2026-12-17 16:45:27, ESPHome 2026.11.3 (ESP-IDF 5.5.6)

* First committed version (`bb6a277`).
* Known problem: reboots about every 13 s (log `2026-12-18 18:23.txt`). Cause not proven: 1.1.0 changed both this
  config and the ESPHome version.
