"""Prepare notices and matching source archives for an Android preview release."""

import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_android_native import ARCHIVES


def notices(deps):
    def read(path):
        return (deps / path).read_text(encoding="utf-8")

    lua = read("lua-5.4.8/src/lua.h")
    lua_notice = lua[lua.index("* Copyright (C) 1994-2025 Lua.org, PUC-Rio."):]
    lua_notice = lua_notice[:lua_notice.index("********")]
    parts = [
        ("TRX for Android", "An unofficial port of the Lost Artefacts TRX engine. "
         "TRX is distributed under the GNU General Public License, version 3. "
         "Core Design created the original Tomb Raider games. Players supply their own game data."),
        ("TRX license", (ROOT / "COPYING.md").read_text(encoding="utf-8")),
        ("SDL 2.32.10", read("SDL-release-2.32.10/LICENSE.txt")),
        ("SDL HIDAPI", read("SDL-release-2.32.10/src/hidapi/LICENSE-bsd.txt")),
        ("SDL YUV conversion", read("SDL-release-2.32.10/src/video/yuv2rgb/LICENSE")),
        ("PCRE2 10.45", read("pcre2-pcre2-10.45/LICENCE.md")),
        ("Lua 5.4.8", "\n".join(line.removeprefix("*").lstrip(" ") for line in lua_notice.splitlines())),
        ("uthash 2.3.0", read("uthash-2.3.0/LICENSE")),
        ("FFmpeg 8.1.2", "The preview uses shared FFmpeg libraries configured with --enable-gpl "
         "and --enable-version3 for the original TR3 Escape ADPCM audio decoder. "
         "These libraries are distributed under the GNU General Public License, version 3 or later. "
         "This software is based in part on the work of the Independent JPEG Group. "
         "This fork uses the IJG files as supplied by FFmpeg."),
        ("FFmpeg licensing", read("ffmpeg-8.1.2/LICENSE.md")),
        ("FFmpeg GPL text", read("ffmpeg-8.1.2/COPYING.GPLv3")),
    ]
    return "\n\n".join(f"{title}\n\n{body.strip()}" for title, body in parts) + "\n"


def source_archive(output, deps, notice):
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    version = subprocess.check_output(
        ["git", "describe", "--tags", "--match", "trx-*", "--always"], cwd=ROOT, text=True,
    ).strip()
    with tempfile.TemporaryDirectory(dir=output.parent) as work:
        work = Path(work)
        tree = work / "TRX-Android.tar.gz"
        subprocess.run(["git", "archive", "--format=tar.gz", "--prefix=TRX-Android/",
                        "-o", tree, revision], cwd=ROOT, check=True)
        archive = work / "sources.zip"
        with zipfile.ZipFile(archive, "w") as bundle:
            bundle.write(tree, tree.name)
            hashes = []
            for filename, url, expected in ARCHIVES:
                if filename.endswith(".jar"):
                    continue  # The public preview builds FFmpeg from source.
                source = deps / filename
                with source.open("rb") as stream:
                    if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                        raise ValueError(f"Source archive digest mismatch for {filename}")
                bundle.write(source, "dependencies/" + filename)
                hashes.append(f"{expected}  {filename}  {url}")
            bundle.write(deps.parent / "ffmpeg-build.json", "build/ffmpeg-build.json")
            bundle.writestr("DEPENDENCIES.txt", "\n".join(hashes) + "\n")
            bundle.writestr("NOTICES.txt", notice)
            bundle.writestr("BUILDING.txt",
                f"TRX Android source commit {revision}\nEngine build version {version}\n\n"
                "TRX-Android.tar.gz contains the tracked fork sources and build scripts. "
                "dependencies/ contains the original source archives used to build the native libraries. "
                "Their hashes and download URLs appear in DEPENDENCIES.txt.\n\n"
                "The build reads Git's tracked-file index. For normal use clone "
                "https://github.com/PinguPenguinJDW/TRX-Android and check out the commit above. "
                "To recreate the index from the enclosed archive, extract it, enter TRX-Android, and run:\n"
                "git init\ngit add -f .\ngit -c user.name=Builder -c user.email=builder@localhost "
                f"commit -qm Source\ngit tag {version}\n\n"
                "See android/README.md for the Android build and setup instructions. "
                "The private release signing key is held by the publisher. Builders can use their own key.\n")
        archive.replace(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--deps", type=Path, default=ROOT / "build/android/public-native/deps")
    parser.add_argument("--notices", type=Path, required=True)
    parser.add_argument("--sources", type=Path, help="also archive the currently committed source tree")
    args = parser.parse_args()
    notice = notices(args.deps)
    args.notices.parent.mkdir(parents=True, exist_ok=True)
    args.notices.write_text(notice, encoding="utf-8")
    if args.sources:
        args.sources.parent.mkdir(parents=True, exist_ok=True)
        source_archive(args.sources, args.deps, notice)


if __name__ == "__main__":
    main()
