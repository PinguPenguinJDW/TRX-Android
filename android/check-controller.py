"""Exercise Android's gamepad input path with Caves running in the foreground."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import time


PACKAGE = "dev.lostartefacts.trx.debug"
NAME = "TRX controller check"


def register():
    sticks = [0, 1, 3, 4]
    triggers = [2, 5]
    hat = [16, 17]
    axes = []
    for codes, minimum, maximum in (
        (sticks, -32767, 32767), (triggers, 0, 255), (hat, -1, 1)
    ):
        for code in codes:
            axes.append({"code": code, "info": {"minimum": minimum, "maximum": maximum}})
    return {
        "id": 1, "command": "register", "name": NAME, "bus": "usb",
        "vid": 0x045E, "pid": 0x028E,
        "configuration": [
            {"type": 100, "data": [1, 3]},  # EV_KEY, EV_ABS
            {"type": 101, "data": [304, 305, 307, 308, 310, 311, 314, 315, 317, 318]},
            {"type": 103, "data": sticks + triggers + hat},
        ],
        "abs_info": axes,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adb", default=shutil.which("adb") or "adb")
    parser.add_argument("--serial", default=os.environ.get("ANDROID_SERIAL"))
    parser.add_argument("--output", type=Path, default=Path("build/android/controller-check"))
    args = parser.parse_args()
    adb = [args.adb] + (["-s", args.serial] if args.serial else [])

    def shell(*command):
        return subprocess.check_output([*adb, "shell", *command], text=True)

    def capture(name):
        windows = shell("dumpsys", "window")
        if not any("mCurrentFocus=" in line and PACKAGE in line and "TrxActivity" in line
                   for line in windows.splitlines()):
            raise SystemExit("Bring TRX to the foreground and launch Caves before running this check.")
        with (args.output / (name + ".png")).open("wb") as fp:
            subprocess.run([*adb, "exec-out", "screencap", "-p"], stdout=fp, check=True)

    args.output.mkdir(parents=True, exist_ok=True)
    capture("01-start")
    with subprocess.Popen([*adb, "shell", "-T", "uinput", "-"], stdin=subprocess.PIPE,
                          text=True, encoding="ascii") as device:
        def send(command):
            device.stdin.write(json.dumps(command) + "\n")
            device.stdin.flush()

        def event(kind, code, value):
            send({"id": 1, "command": "inject", "events": [kind, code, value, 0, 0, 0]})

        def press(code):
            event(1, code, 1)
            time.sleep(0.15)
            event(1, code, 0)

        def stick_chord(code):
            event(1, 317, 1)
            time.sleep(0.12)
            press(code)
            time.sleep(0.12)
            event(1, 317, 0)

        try:
            send(register())
            for _ in range(20):
                if NAME in shell("dumpsys", "input"):
                    break
                time.sleep(0.25)
            else:
                raise SystemExit("Android did not register the virtual controller.")
            time.sleep(1)
            event(3, 17, -1)  # D-pad up
            time.sleep(0.65)
            event(3, 17, 0)
            time.sleep(0.4)
            capture("02-moved")
            press(307)  # X / Square
            capture("03-jump")
            time.sleep(1)
            press(315)  # Start / Options
            time.sleep(1)
            capture("04-pause")
            press(315)  # Start / Options resumes the upstream pause screen
            time.sleep(1)
            capture("05-resumed")
            press(314)  # View / Share opens inventory
            time.sleep(1)
            capture("06-inventory")
            press(305)  # B / Circle closes inventory
            time.sleep(1)
            capture("07-back-in-caves")
            stick_chord(318)  # L3 + R3 toggles the FPS display
            time.sleep(1)
            capture("08-fps-toggle")
            stick_chord(318)
            time.sleep(0.3)
            stick_chord(315)  # L3 + Start takes the engine's own screenshot
            time.sleep(1)
            capture("09-after-game-screenshot")
        finally:
            device.stdin.close()
    if device.returncode:
        raise SystemExit(f"Android uinput exited with {device.returncode}.")
    print(f"Inspect {args.output} for movement, jump, pause, inventory and shortcuts.")


if __name__ == "__main__":
    main()
