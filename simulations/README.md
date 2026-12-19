# Control-logic simulations

Runs the real scripts, guards and timers from `main.yaml` on a computer, using ESPHome's
`host` platform. Only the pins and the Zigbee radio are faked, so this does **not** test
wiring, the relay, or the Zigbee stack (and cannot reproduce a crash inside it).

    export ESPHOME=/path/to/esphome
    ./run.sh           # pass/fail tests on the current main.yaml (run after every change)
    ./run.sh old       # same tests on the old logic: the known bugs must fail
    ./run.sh replay    # print the old/new event logs for the scenarios below

"old" is `main.yaml` from the first commit, "new" is the current `main.yaml`.

| | Scenario | Old | New |
|---|---|---|---|
| A | Bench, floating leak pin, not joined | Lockout wiped and re-triggered at 8 s | Latches once, nothing sent |
| B | High water, reboot, level drops below High | **Valve reopens** | Stays locked out |
| C | Water reaches High 0.5 s before a sync | **Alarm lost, valve stays open** | Valve closes |
| D | Saved leak fault, reboot, Reset, reboot | not run | Locked until Reset, then fills |
| E | Normal fill | Fills, then cooldown | Same |
| F | Manual valve during boot check | not run | Blocked |
| G | Fill timeout | **Closes, but never locks out** | Locks out, also after a reboot |
| H | Emergency stop | not run | Valve closes |

Tests are in `test_logic.py`. `./run.sh replay` also saves its output to `results/latest.txt` (ignored by git).

The 30 s wait after boot is skipped, except in the `wait_*` scenarios in `test_logic.py`. The filter that stops
failed Zigbee joins from restarting the chip is left out: check it on the device.

Maintenance Mode is tested with a fake Wi-Fi and a 15 s auto-off (15 min in the firmware). Real Wi-Fi,
wireless updates and rollback are **not** tested here: check those on the device.
