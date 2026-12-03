"""Copy one original Tomb Raider PC installation to the Android collection."""

import argparse
import os
from pathlib import Path
import shutil

from prepare_tester_assets import DESTINATION, install_files

FIRST_LEVEL = {"tr1": "level1.phd", "tr2": "wall.tr2", "tr3": "jungle.tr2", "tr4": "angkor1.tr4"}
PERSONAL_FILES = "/sdcard/Android/data/dev.lostartefacts.trx.debug/files"


def collect(root, game):
    if not root.is_dir():
        raise ValueError(f"Game directory does not exist: {root}")
    folders = {p.name.lower(): p for p in root.iterdir() if p.is_dir()}
    level_folder = "levels" if "levels" in folders else "data"
    extension = Path(FIRST_LEVEL[game]).suffix
    files = {}

    def add(folder, target, *, extensions=(), names=()):
        if folder is None:
            return
        for source in folder.iterdir():
            name = source.name.lower()
            if source.is_file() and (source.suffix.lower() in extensions or name in names):
                path = f"games/{game}/" + (f"{target}/" if target else "") + name
                if path in files and source != files[path]:
                    raise ValueError(f"Two files map to {path}: {source} and {files[path]}")
                files[path] = source

    levels = folders.get(level_folder)
    add(levels, "levels", extensions=(extension,))
    required = ["levels/title" + extension, "levels/" + FIRST_LEVEL[game]]
    if game in ("tr2", "tr3"):
        add(levels if level_folder == "data" else root, "", names=("main.sfx",))
        add(folders.get("cuts"), "cuts", extensions=(".tr2",))
        required += ["main.sfx"]
    if game == "tr3":
        add(folders.get("audio"), "audio", names=("cdaudio.wad",))
    if game == "tr4":
        add(levels, "levels", names=("cutseq.pak",))
        add(folders.get("audio"), "audio", extensions=(".wav",))
        required += ["levels/cutseq.pak"]
    add(folders.get("music"), "music", extensions=(".ogg", ".flac", ".mp3", ".wav"))
    add(folders.get("fmv"), "fmv", extensions=(".rpl", ".mp4", ".bik", ".avi"))

    for name in required:
        path = files.get(f"games/{game}/{name}")
        if path is None or not path.stat().st_size:
            raise ValueError(f"Missing {name} for {game}. Select the extracted PC installation "
                             f"containing its DATA folder, or an installed TRX games/{game} folder.")
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("game", choices=FIRST_LEVEL)
    parser.add_argument("directory", type=Path, help="extracted PC game directory")
    parser.add_argument("--adb", default=shutil.which("adb") or "adb")
    parser.add_argument("--serial", default=os.environ.get("ANDROID_SERIAL"))
    parser.add_argument("--personal", action="store_true", help="target the locally built debug app")
    args = parser.parse_args()
    try:
        sources = collect(args.directory, args.game)
    except ValueError as err:
        parser.exit(1, str(err) + "\n")
    target = PERSONAL_FILES if args.personal else DESTINATION
    print(f"Copying missing files from {args.directory} to {target}/games/{args.game}...", flush=True)
    install_files(args.adb, args.serial, sources, target)
    print(f"Checked {len(sources)} files. Open the game from the TRX selector.")


if __name__ == "__main__":
    main()
