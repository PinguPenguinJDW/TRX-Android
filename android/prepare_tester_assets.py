#!/usr/bin/env python3
"""Prepare the optional local support files for the TRX Android tester APK."""

import argparse
import os
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path, PurePosixPath
from uuid import uuid4

from build_apk import BUILD, TESTER_ASSET_EXTENSIONS, TESTER_PACKAGE, supplementary_assets, tracked_assets


DESTINATION = f"/sdcard/Android/data/{TESTER_PACKAGE}/files"
COPY_MISSING = """\
set -eu
cd "$1"
find . -type f -exec sh -ec '
    destination=$1
    shift
    for source do
        target="$destination/${source#./}"
        mkdir -p "${target%/*}"
        mv -n "$source" "$target"
    done
' sh "$2" {} +
"""


def prepare(output):
    outputs = tracked_assets()
    outputs = {name: data for name, data in outputs.items()
               if Path(name).suffix not in TESTER_ASSET_EXTENSIONS}
    BUILD.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="tester-support-", dir=BUILD) as workspace:
        outputs.update(supplementary_assets(Path(workspace), outputs))
    for name, content in outputs.items():
        destination = output / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            file = destination.open("xb")
        except FileExistsError:
            continue
        try:
            with file:
                file.write(content)
        except OSError:
            destination.unlink(missing_ok=True)
            raise
    return outputs.keys()


def install_files(adb, serial, sources, destination=DESTINATION):
    command = [adb, "-s", serial] if serial else [adb]
    if subprocess.run([*command, "shell", "test", "-d", shlex.quote(destination)]).returncode:
        raise SystemExit(f"Open the installed TRX app once to create {destination}.")
    BUILD.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="tester-upload-", dir=BUILD) as workspace:
        stage = Path(workspace)
        for name, source in sources.items():
            relative = PurePosixPath(name)
            if (relative.is_absolute() or not relative.parts or ".." in relative.parts
                    or ":" in str(relative) or "\\" in str(relative)):
                raise ValueError(f"Invalid game data destination {name}")
            candidate = stage / relative
            candidate.parent.mkdir(parents=True, exist_ok=True)
            try:
                os.link(source, candidate)
            except OSError:
                shutil.copyfile(source, candidate)
        temporary = f"{destination}/.trx-support-{uuid4().hex}"
        subprocess.run([*command, "shell", "mkdir", shlex.quote(temporary)], check=True)
        try:
            subprocess.run([*command, "push", f"{stage}{os.sep}.", temporary], check=True)
            subprocess.run([*command, "shell", "-T", "sh", "-s", "--",
                            shlex.quote(temporary), shlex.quote(destination)],
                           input=COPY_MISSING, text=True, check=True)
        finally:
            subprocess.run([*command, "shell", "rm", "-r", shlex.quote(temporary)], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=BUILD / "tester-support")
    parser.add_argument("--adb", nargs="?", const=shutil.which("adb") or "adb",
                        help="also copy support files to a connected device, optionally providing the adb path")
    parser.add_argument("--serial", default=os.environ.get("ANDROID_SERIAL"))
    args = parser.parse_args()
    files = prepare(args.output)
    print(f"Local support files are ready in {args.output.resolve()}.")
    if args.adb:
        install_files(args.adb, args.serial, {name: args.output / name for name in files})


if __name__ == "__main__":
    main()
