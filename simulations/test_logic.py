"""Pass/fail tests for the control logic in main.yaml. Run with ./run.sh

Scenarios run in real time, all at once (~75 s). Each is a list of boots:
(duration, [(time, "<low> <high> <leak volts> <joined> <command>"), ...])
Ending a boot kills the process, like a crash or power cut. Saved values are kept.
"""
import os
import re
import threading
import unittest

from run_scenarios import run

V = os.environ.get("SIM_VARIANT", "new")
DRY, LOW_WET, HIGH_WET = "0 0 0 0 -", "1 0 0 0 -", "1 1 0 0 -"
LEAK = "0 0 0.6 0 -"

SCENARIOS = {
    "dry_boot": [(5, [(0, DRY)])],
    "full_boot": [(9, [(0, LOW_WET)])],
    "normal_fill": [(24, [(0, DRY), (6, LOW_WET), (10, DRY)])],
    "no_cooldown": [(20, [(0, "0 0 0 0 cool0"), (6, LOW_WET), (10, DRY)])],
    "high_fault": [(14, [(0, DRY), (5, "0 1 0 0 -"), (8, DRY)])],
    "high_reboot": [(9, [(0, DRY), (4, "0 1 0 0 -")]), (12, [(0, DRY)])],
    "leak_midfill": [(14, [(0, DRY), (5, LEAK), (10, DRY)])],
    "leak_reboot": [(5, [(0, LEAK)]), (12, [(0, DRY)])],
    "timeout": [(45, [(0, "0 0 0 0 t30")]), (10, [(0, DRY)])],
    "reset_clears": [(5, [(0, LEAK)]), (12, [(0, DRY), (4, "0 0 0 0 reset")]), (6, [(0, DRY)])],
    "reset_still_wet": [(16, [(0, LEAK), (5, "0 0 0.6 0 reset")])],
    "button_hold": [(14, [(0, LEAK), (4, DRY), (5, "0 0 0 0 hold"), (12, DRY)]), (5, [(0, DRY)])],
    "button_short": [(14, [(0, LEAK), (4, DRY), (5, "0 0 0 0 hold"), (9, DRY)])],
    "button_still_wet": [(14, [(0, LEAK), (4, "0 0 0.6 0 hold")])],
    "button_no_fault": [(22, [(0, DRY), (5, LOW_WET), (9, DRY), (13, "0 0 0 0 hold")])],
    "ext_hold": [(14, [(0, LEAK), (4, DRY), (5, "0 0 0 0 exthold"), (12, DRY)])],
    "ext_short": [(14, [(0, LEAK), (4, DRY), (5, "0 0 0 0 exthold"), (9, DRY)])],
    "ext_stuck": [(5, [(0, LEAK)]), (14, [(0, "0 0 0 0 exthold")])],
    "manual_at_boot": [(1, [(0, "0 0 0 0 valve")])],
    "manual_in_fault": [(10, [(0, LEAK), (5, "0 0 0.6 0 valve")])],
    "emergency_stop": [(14, [(0, DRY), (5, "0 0 0 0 disable")]), (12, [(0, DRY), (8, "0 0 0 0 enable")])],
    "high_before_boot_sync": [(16, [(0, "0 0 0 1 -"), (7.5, "0 1 0 1 -")])],
    "high_before_60s_sync": [(70, [(0, "0 0 0 1 -"), (59.5, "0 1 0 1 -")])],
    "maint_midfill": [(16, [(0, DRY), (5, "0 0 0 0 maint"), (8, "0 0 0 0 valve"), (12, "0 0 0 0 unmaint")])],
    "maint_timeout": [(26, [(0, DRY), (5, "0 0 0 0 maint")])],
    "maint_restart": [(28, [(0, DRY), (4, "0 0 0 0 maint"), (12, "0 0 0 0 -"), (13, "0 0 0 0 maint")])],
    "maint_leak": [(16, [(0, DRY), (4, "0 0 0 0 maint"), (7, "0 0 0.6 0 -"), (11, "0 0 0.6 0 unmaint")])],
    "maint_reset": [(12, [(0, LEAK), (4, "0 0 0 0 maint"), (6, "0 0 0 0 reset")])],
    "maint_reboot": [(7, [(0, DRY), (4, "0 0 0 0 maint")]), (6, [(0, DRY)])],
    "full_then_dry": [(14, [(0, LOW_WET), (6, DRY)])],
    "wait_dry": [(36, [(0, DRY), (10, "0 0 0 0 valve")])],
    "wait_restart_loop": [(13, [(0, DRY)])] * 3,
    "wait_leak": [(36, [(0, DRY), (5, LEAK), (10, DRY), (15, "0 0 0 0 reset")])],
    "joined": [(65, [(0, "0 0 0 1 -")])],
    "not_joined": [(65, [(0, DRY)])],
}
BOOT_WAIT = ("wait_dry", "wait_restart_loop", "wait_leak")  # With the real 30 s wait, skipped in the others
LOGS = {}


def setUpModule():
    def play(name, boots):
        LOGS[name] = [
            [(float(m[1]), m[2]) for m in (re.match(r"\s*([\d.]+)s (.*)", x) for x in
             run(V, steps, dur, "test_" + name, fresh=(i == 0), boot_wait=name in BOOT_WAIT)) if m]
            for i, (dur, steps) in enumerate(boots)]
    threads = [threading.Thread(target=play, args=x) for x in SCENARIOS.items()]
    [t.start() for t in threads]
    [t.join() for t in threads]


class Version(unittest.TestCase):
    def test_changelog_matches_firmware_version(self):
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        with open(os.path.join(root, "main.yaml")) as f:
            version = re.search(r'^    version: "([^"]+)"', f.read(), re.M)[1]
        with open(os.path.join(root, "CHANGELOG.md")) as f:
            newest = re.search(r"^## (\S+)", f.read(), re.M)[1]
        self.assertEqual(version, newest, "add the new version at the top of CHANGELOG.md")
        self.assertLessEqual(len(version), 15, "Zigbee cuts the version at 15 characters")


class Network(unittest.TestCase):
    """The simulation has no Wi-Fi, so check the settings in main.yaml that keep it harmless."""

    @classmethod
    def setUpClass(cls):
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        with open(os.path.join(root, "main.yaml")) as f:
            cls.yaml = f.read()

    def block(self, name):
        return re.search(rf"^{name}:\n((?:[ #].*\n|\n)+)", self.yaml, re.M)[1]

    def test_wifi_is_off_at_boot_and_only_maintenance_turns_it_on(self):
        self.assertRegex(self.block("wifi"), r"(?m)^  enable_on_boot: false")
        self.assertEqual(self.yaml.count("wifi.enable"), 1)
        self.assertIn("wifi.enable", self.yaml[self.yaml.index("id: maintenance_mode\n    name"):])

    def test_missing_network_never_reboots_the_controller(self):
        for name in ("wifi", "api"):
            self.assertRegex(self.block(name), r"(?m)^  reboot_timeout: 0s", name)

    def test_safe_mode_holds_the_valve_pin_low(self):
        pin = re.search(r'name: "RO Solenoid Valve"\n.*\n    pin: GPIO(\d+)', self.yaml)[1]
        safe = self.block("safe_mode")
        self.assertIn(f"gpio_set_level(GPIO_NUM_{pin}, 0)", safe)
        self.assertIn(f"gpio_set_direction(GPIO_NUM_{pin}, GPIO_MODE_OUTPUT)", safe)


class FirstState(unittest.TestCase):
    """Zigbee only gets a binary sensor's first state with this option. The simulation has no Zigbee."""

    def test_first_reading_reaches_home_assistant_but_buttons_do_not_fire_at_boot(self):
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
        with open(os.path.join(root, "main.yaml")) as f:
            block = re.search(r"^binary_sensor:\n((?:[ #].*\n|\n)+)", f.read(), re.M)[1]
        sensors = re.split(r"(?m)^  - platform: ", block)[1:]
        self.assertEqual(len(sensors), 6)
        for x in sensors:
            self.assertEqual("trigger_on_initial_state: true" in x, "internal: true" not in x, x)


class Logic(unittest.TestCase):
    def at(self, name, t, what, boot=0):
        """Last known value of 'valve' / 'lockout' / 'led_fault' at time t."""
        seen = [m.split("=")[1] for ts, m in LOGS[name][boot] if ts <= t and m.startswith(what + "=")]
        self.assertTrue(seen, f"no '{what}' event before {t}s: {LOGS[name][boot]}")
        return seen[-1]

    def opened(self, name, boot=0, after=0.0):
        return [ts for ts, m in LOGS[name][boot] if m == "valve=OPEN" and ts >= after]

    # --- Normal operation
    def test_dry_tank_fills_after_boot(self):
        self.assertEqual(self.at("dry_boot", 5, "valve"), "OPEN")

    def test_full_tank_does_not_fill(self):
        self.assertEqual(self.opened("full_boot"), [])

    def test_low_wet_stops_fill_without_fault(self):
        self.assertEqual(self.at("normal_fill", 9, "valve"), "closed")
        self.assertEqual(self.at("normal_fill", 9, "lockout"), "off")

    def test_cooldown_blocks_refill(self):
        self.assertEqual(self.opened("normal_fill", after=8), [])

    def test_cooldown_zero_refills(self):
        self.assertTrue(self.opened("no_cooldown", after=10))

    def test_boot_with_full_tank_does_not_start_cooldown(self):
        self.assertTrue(self.opened("full_then_dry", after=6))

    # --- The valve stays closed for the first 30 s after a boot
    def test_valve_waits_30s_after_boot(self):
        first = self.opened("wait_dry")
        self.assertTrue(first and 30 <= first[0] < 35, f"opened at {first}, expected about 32s")

    def test_restart_loop_never_fills(self):
        for boot in range(3):
            self.assertEqual(self.opened("wait_restart_loop", boot=boot), [])

    def test_leak_latches_during_the_wait_and_reset_does_not_skip_it(self):
        self.assertEqual(self.at("wait_leak", 10, "lockout"), "ON")
        self.assertEqual(self.at("wait_leak", 16, "lockout"), "off")
        first = self.opened("wait_leak")
        self.assertTrue(first and 30 <= first[0] < 35, f"opened at {first}, expected about 32s")

    # --- Faults close the valve and stay latched
    def test_high_water_latches_after_water_drops(self):
        self.assertEqual(self.at("high_fault", 7, "valve"), "closed")
        self.assertEqual(self.opened("high_fault", after=6), [])
        self.assertEqual(self.at("high_fault", 14, "lockout"), "ON")

    def test_leak_closes_valve_and_latches(self):
        self.assertEqual(self.at("leak_midfill", 9, "valve"), "closed")
        self.assertEqual(self.opened("leak_midfill", after=8), [])
        self.assertEqual(self.at("leak_midfill", 14, "lockout"), "ON")

    def test_timeout_latches(self):
        self.assertEqual(len(self.opened("timeout")), 1, "valve reopened after the timeout")
        self.assertEqual(self.at("timeout", 45, "lockout"), "ON")

    # --- A reboot must not clear a fault
    def test_high_fault_survives_reboot(self):
        self.assertEqual(self.opened("high_reboot", boot=1), [])
        self.assertEqual(self.at("high_reboot", 12, "lockout", 1), "ON")

    def test_leak_fault_survives_reboot(self):
        self.assertEqual(self.opened("leak_reboot", boot=1), [])

    def test_timeout_survives_reboot_and_blinks(self):
        self.assertEqual(self.opened("timeout", boot=1), [])
        self.assertGreater(sum(m.startswith("led_fault=") for _, m in LOGS["timeout"][1]), 6)

    # --- Reset
    def test_reset_resumes_and_stays_cleared(self):
        self.assertGreaterEqual(self.opened("reset_clears", boot=1)[0], 4, "filled before Reset")
        self.assertLess(self.opened("reset_clears", boot=1, after=4)[0], 5, "Reset should act at once")
        self.assertTrue(self.opened("reset_clears", boot=2))

    def test_reset_with_leak_present_locks_again(self):
        self.assertEqual(self.opened("reset_still_wet"), [])
        self.assertEqual(self.at("reset_still_wet", 16, "lockout"), "ON")

    # --- BOOT button (hold 5 s)
    def test_button_hold_clears_fault_for_good(self):
        self.assertEqual(self.at("button_hold", 9.5, "lockout"), "ON", "cleared too early")
        first = self.opened("button_hold")
        self.assertTrue(first and 10 <= first[0] < 11, f"opened at {first}, expected about 10s")
        self.assertTrue(self.opened("button_hold", boot=1))

    def test_button_short_press_ignored(self):
        self.assertEqual(self.opened("button_short"), [])
        self.assertEqual(self.at("button_short", 14, "lockout"), "ON")

    def test_button_with_leak_present_locks_again(self):
        self.assertEqual(self.opened("button_still_wet"), [])
        self.assertEqual(self.at("button_still_wet", 14, "lockout"), "ON")

    def test_button_without_fault_does_not_skip_cooldown(self):
        self.assertEqual(self.opened("button_no_fault", after=8), [])

    # --- Optional external reset button
    def test_external_button_hold_clears_fault(self):
        self.assertEqual(self.at("ext_hold", 9.5, "lockout"), "ON", "cleared too early")
        first = self.opened("ext_hold")
        self.assertTrue(first and 10 <= first[0] < 11, f"opened at {first}, expected about 10s")

    def test_external_button_short_press_ignored(self):
        self.assertEqual(self.opened("ext_short"), [])
        self.assertEqual(self.at("ext_short", 14, "lockout"), "ON")

    def test_shorted_external_button_does_not_clear_fault_at_boot(self):
        self.assertEqual(self.opened("ext_stuck", boot=1), [])
        self.assertEqual(self.at("ext_stuck", 14, "lockout", 1), "ON")

    # --- Manual valve and emergency stop
    def test_manual_valve_blocked_until_boot_check(self):
        self.assertEqual(self.opened("manual_at_boot"), [])

    def test_manual_valve_blocked_in_fault(self):
        self.assertEqual(self.opened("manual_in_fault"), [])

    def test_emergency_stop_survives_reboot(self):
        self.assertEqual(self.at("emergency_stop", 14, "valve"), "closed")
        self.assertEqual(self.opened("emergency_stop", after=5), [])
        first = self.opened("emergency_stop", boot=1)
        self.assertTrue(first and 8 <= first[0] < 9, f"opened at {first}, enabled at 8s")

    # --- Maintenance Mode (auto-off is 15 s here, 15 min in the firmware)
    def test_maintenance_closes_valve_and_blocks_it(self):
        self.assertEqual(self.at("maint_midfill", 4.9, "valve"), "OPEN")
        self.assertEqual(self.at("maint_midfill", 5.5, "valve"), "closed")
        self.assertEqual(self.at("maint_midfill", 5.5, "wifi"), "on")
        first = self.opened("maint_midfill", after=5.5)
        self.assertTrue(first and 12 <= first[0] < 13, f"opened at {first}, maintenance ended at 12s")
        self.assertEqual(self.at("maint_midfill", 13, "wifi"), "off")

    def test_maintenance_turns_itself_off(self):
        first = self.opened("maint_timeout", after=5.5)
        self.assertTrue(first and 19.5 <= first[0] < 21.5, f"opened at {first}, expected about 20s")
        self.assertEqual(self.at("maint_timeout", 26, "wifi"), "off")

    def test_maintenance_on_again_restarts_the_timer(self):
        self.assertEqual(self.opened("maint_restart", after=4.5), [])
        self.assertEqual(self.at("maint_restart", 27, "wifi"), "on")

    def test_auto_refill_does_not_even_try_in_maintenance(self):
        tries = [m for _, m in LOGS["maint_timeout"][0] if "Blocked valve open" in m]
        self.assertEqual(tries, [], "each blocked try makes the real relay click")

    def test_leak_still_latches_in_maintenance(self):
        self.assertEqual(self.at("maint_leak", 10, "lockout"), "ON")
        self.assertEqual(self.opened("maint_leak", after=4.5), [])

    def test_reset_does_not_open_valve_in_maintenance(self):
        self.assertEqual(self.at("maint_reset", 12, "lockout"), "off")
        self.assertEqual(self.opened("maint_reset"), [])

    def test_reboot_ends_maintenance(self):
        self.assertEqual([m for _, m in LOGS["maint_reboot"][1] if m.startswith("wifi=")], [])
        self.assertTrue(self.opened("maint_reboot", boot=1))

    # --- Diagnostic sensors
    def test_fault_code_sensor_follows_fault(self):
        self.assertEqual(self.at("dry_boot", 5, "fault"), "0.0")
        self.assertEqual(self.at("high_fault", 14, "fault"), "1.0")
        self.assertEqual(self.at("leak_midfill", 14, "fault"), "2.0")
        self.assertEqual(self.at("timeout", 45, "fault"), "3.0")
        self.assertEqual(self.at("timeout", 10, "fault", 1), "3.0")
        self.assertEqual(self.at("reset_clears", 12, "fault", 1), "0.0")

    def test_boot_count_and_reset_reason(self):
        self.assertEqual([self.at("reset_clears", 5, "boots", b) for b in range(3)], ["1.0", "2.0", "3.0"])
        self.assertEqual(self.at("reset_clears", 5, "reset_reason"), "4.0")

    def test_last_fill_duration(self):
        start = self.opened("normal_fill")[0]
        closed = next(ts for ts, m in LOGS["normal_fill"][0] if m == "valve=closed" and ts > start)
        self.assertAlmostEqual(float(self.at("normal_fill", 24, "filled")), closed - start, delta=0.5)
        self.assertAlmostEqual(float(self.at("timeout", 45, "filled")), 30, delta=0.5)
        blocked = [m for _, m in LOGS["manual_in_fault"][0] if m.startswith("filled=")]
        self.assertEqual(blocked, [], "a blocked open is not a fill")

    # --- Sync with Home Assistant
    def test_sync_never_hides_high_water(self):
        self.assertEqual(self.at("high_before_boot_sync", 16, "valve"), "closed")
        self.assertEqual(self.at("high_before_60s_sync", 70, "valve"), "closed")

    def test_reports_only_when_joined(self):
        reports = lambda n: [m for _, m in LOGS[n][0] if "zigbee.report" in m]
        self.assertTrue(reports("joined"))
        self.assertEqual(reports("not_joined"), [])
