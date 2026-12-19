# Firmware Versions

The running version is in the boot log: `Project diy.water-auto-fill version X.Y.Z`
(`diy.ro-auto-refill` before 1.3.2).
Firmware before 1.1.1 does not print a version, so identify it by its `compiled on` time.

Numbering: last digit = fix or no behaviour change, middle = new or changed behaviour, first = major redesign.

## 1.3.2 - flashed 2026-12-19

* Renamed, because the controller is not limited to RO water. Same control logic as 1.3.1.
* Device `ro-auto-refill` is now `water-auto-fill`, `RO Solenoid Valve` is now `Solenoid Valve` and
  `RO Refill Uptime` is now `Uptime`. Saved settings, a latched fault and the boot count are kept.
* The Zigbee model name changes too, so Home Assistant may need the device to be paired again. Check
  automations and dashboards that use the old names.
* The running 1.3.1 still answers to its old network name, so the first wireless update needs
  `esphome run main.yaml --device ro-auto-refill.local`.
* Confirmed on the device: flashing over USB and updating over Wi-Fi both work.

## 1.3.1 - flashed 2026-12-18

* Fixed: the chip restarted about every 13 s until it joined Zigbee. A join attempt that failed halfway was
  treated as a factory reset. Now it tries again without restarting (up to 10 retries, then every 10 min).
  Confirmed on the device: 3 failed attempts without a restart, then joined after 49 s.
* The valve stays closed for the first 30 s after every boot, so a device that keeps restarting can never fill.
* Fixed: a tank, leak or lockout state already present at boot was shown as "off" in Home Assistant.

## 1.3.0 - flashed 2026-12-18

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
* Bench log `2026-12-18 19:40.txt`: no reboot in the 56 s recorded, but only because no network was open to
  join. The reboot problem of 1.0.0 was still there (fixed in 1.3.1).

## 1.0.0 - compiled 2026-12-17 16:45:27, ESPHome 2026.11.3 (ESP-IDF 5.5.6)

* First committed version (`bb6a277`).
* Known problem: reboots about every 13 s (log `2026-12-18 18:23.txt`). Most likely the failed-join restart
  fixed in 1.3.1.
