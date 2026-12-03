"""Build and stage the arm64-v8a Android libraries. Requires Python 3.12+ and the Android SDK."""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build/android"
DEPS = BUILD / "deps"
NATIVE = BUILD / "native"
LIBS = BUILD / "jniLibs/arm64-v8a"
FFMPEG_LIBS = ("avutil", "swresample", "avcodec", "avformat", "swscale", "avfilter")
ARCHIVES = [
    ("sdl.tar.gz", "https://codeload.github.com/libsdl-org/SDL/tar.gz/refs/tags/release-2.32.10", "03f9d7c191a837525c9cda6406af2f2e48be02b5e7eb03d949cc9f1e9ca41c8b"),
    ("pcre.tar.gz", "https://codeload.github.com/PCRE2Project/pcre2/tar.gz/refs/tags/pcre2-10.45", "35ce7d21f511c4a81d7079164077d25fbc41af00f19e1b547801df905c5f0fab"),
    ("uthash.tar.gz", "https://codeload.github.com/troydhanson/uthash/tar.gz/refs/tags/v2.3.0", "e10382ab75518bad8319eb922ad04f907cb20cccb451a3aa980c9d005e661acc"),
    ("lua.tar.gz", "https://www.lua.org/ftp/lua-5.4.8.tar.gz", "4f18ddae154e793e46eeab727c59ef1c0c0c2b744e7b94219710d76f530629ae"),
    ("ffmpeg812.tar.xz", "https://ffmpeg.org/releases/ffmpeg-8.1.2.tar.xz", "464beb5e7bf0c311e68b45ae2f04e9cc2af88851abb4082231742a74d97b524c"),
    ("ffmpeg812.jar", "https://repo.maven.apache.org/maven2/org/bytedeco/ffmpeg/8.1.2-1.5.14/ffmpeg-8.1.2-1.5.14-android-arm64.jar", "763bb56cd8a72140053312e73c1b30edc952d1d884a580fcc8f6eca18e838667"),
]


def run(*args):
    subprocess.run(args, check=True, cwd=ROOT)


def prepare_deps():
    DEPS.mkdir(parents=True, exist_ok=True)
    for filename, url, digest in ARCHIVES:
        path = DEPS / filename
        stamp = DEPS / (filename + ".ready")
        if stamp.exists() and stamp.read_text() == digest:
            continue
        if not path.exists():
            download = path.with_suffix(".download")
            urllib.request.urlretrieve(url, download)
            download.replace(path)
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != digest:
                raise RuntimeError(f"Checksum mismatch for {path}. Remove the file and rerun.")
        if filename.endswith(".jar"):
            with zipfile.ZipFile(path) as jar:
                for lib in FFMPEG_LIBS:
                    jar.extract(f"lib/arm64-v8a/lib{lib}.so", DEPS)
        else:
            with tarfile.open(path) as archive:
                # Sources and headers are ordinary files. Some archives also ship
                # optional documentation symlinks which Windows cannot create.
                archive.extractall(DEPS, members=(m for m in archive if m.isfile()), filter="data")
        stamp.write_text(digest)


def write_changed(path, content):
    if not path.exists() or path.read_text(encoding="utf-8") != content:
        path.write_text(content, encoding="utf-8")


def meson_files(manifest, name):
    # Upstream lists these as literal arrays or files(...) calls. Fail on a new
    # expression so a changed upstream manifest cannot silently omit sources.
    match = re.search(
        rf"^{name}\s*=\s*(?:\[|files\()(?P<body>.*?)^\s*[\])][ \t]*$",
        manifest, re.MULTILINE | re.DOTALL,
    )
    if match:
        body = re.sub(r"#[^\n]*", "", match["body"])
        if re.fullmatch(r"(?:\s*'[^'\n]+'\s*,?)+\s*", body):
            return [ROOT / "src" / s for s in re.findall(r"'([^'\n]+)'", body)]
    raise ValueError(f"Review the upstream {name} list in src/meson.build for the Android build.")


def generate_sources():
    manifest = (ROOT / "src/meson.build").read_text(encoding="utf-8")
    sources = meson_files(manifest, "common_sources")
    write_changed(NATIVE / "sources.cmake", "set(TRX_SOURCES\n" + "".join(
        f'    "{path.as_posix()}"\n' for path in sources) + ")\n")
    lua = ROOT / "src/lua"
    generated = NATIVE / "trx_embedded_lua.c"
    temp = generated.with_suffix(".tmp")
    run(sys.executable, "tools/embed_trx_lua.py", "--output", temp,
        "--module-root", lua / "trx", "--modules", *meson_files(manifest, "trx_lua_api_sources"),
        "--script-root", lua, "--scripts", *meson_files(manifest, "trx_lua_script_sources"))
    if not generated.exists() or generated.read_bytes() != temp.read_bytes():
        temp.replace(generated)
    else:
        temp.unlink()
    version = subprocess.check_output(
        ["git", "describe", "--tags", "--match", "trx-*", "--always"],
        cwd=ROOT, text=True,
    ).strip()
    run(sys.executable, "tools/generate_init", "--version", version.removeprefix("trx-"), "-o", NATIVE / "trx_init.c")

    # FFmpeg's public configure output for little-endian AArch64.
    public_dir = NATIVE / "include/libavutil"
    public_dir.mkdir(parents=True, exist_ok=True)
    write_changed(public_dir / "avconfig.h",
                  "#pragma once\n#define AV_HAVE_BIGENDIAN 0\n#define AV_HAVE_FAST_UNALIGNED 1\n")


def stage_libraries(ndk, exe):
    toolchain, = (ndk / "toolchains/llvm/prebuilt").glob("*")
    readelf = toolchain / "bin" / ("llvm-readelf" + exe)
    strip = toolchain / "bin" / ("llvm-strip" + exe)
    system_libs = toolchain / "sysroot/usr/lib/aarch64-linux-android/24"
    LIBS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=BUILD) as work:
        staged = Path(work)
        for lib in FFMPEG_LIBS:
            shutil.copy2(DEPS / f"lib/arm64-v8a/lib{lib}.so", staged)
        for library in (NATIVE / "libmain.so", NATIVE / "sdl/libSDL2.so"):
            run(strip, "--strip-unneeded", library, "-o", staged / library.name)
        for library in staged.glob("*.so"):
            info = subprocess.check_output([readelf, "-hldW", library], text=True)
            if not re.search(r"Machine:\s+AArch64\b", info):
                raise RuntimeError(f"{library.name} is not an AArch64 ELF")
            segments = re.findall(r"^\s*LOAD\s+.*?\s(0x[0-9a-f]+)$", info, flags=re.M)
            if not segments or min(int(size, 16) for size in segments) < 16384:
                raise RuntimeError(f"{library.name} lacks 16 KB load alignment")
            for name in re.findall(r"\(NEEDED\).*?\[([^\]]+)\]", info):
                if not (staged / name).is_file() and not (system_libs / name).is_file():
                    raise RuntimeError(f"{library.name} depends on missing {name}")
        symbols = subprocess.check_output(
            [readelf, "--dyn-syms", "-W", staged / "libmain.so"], text=True)
        if not re.search(r"FUNC\s+GLOBAL\s+DEFAULT\s+\d+\s+SDL_main$", symbols, re.M):
            raise RuntimeError("libmain.so does not export SDL_main")
        for library in staged.glob("*.so"):
            library.replace(LIBS / library.name)
    print(f"Verified and staged eight arm64-v8a native libraries in {LIBS}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=min(16, os.cpu_count() or 1))
    args = parser.parse_args()
    sdk_path = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    sdk = Path(sdk_path) if sdk_path else Path(os.environ["LOCALAPPDATA"]) / "Android/Sdk"
    ndk = Path(os.environ.get("ANDROID_NDK_HOME", sdk / "ndk/27.0.12077973"))
    exe = ".exe" if os.name == "nt" else ""
    cmake_bin = sdk / "cmake/3.22.1/bin"
    cmake = cmake_bin / ("cmake" + exe)
    ninja = cmake_bin / ("ninja" + exe)
    prepare_deps()
    NATIVE.mkdir(parents=True, exist_ok=True)
    generate_sources()
    run(cmake, "-S", ROOT / "android/native", "-B", NATIVE, "-G", "Ninja",
        f"-DCMAKE_MAKE_PROGRAM={ninja.as_posix()}", f"-DDEPS={DEPS.as_posix()}",
        f"-DCMAKE_TOOLCHAIN_FILE={ndk.as_posix()}/build/cmake/android.toolchain.cmake",
        "-DANDROID_ABI=arm64-v8a", "-DANDROID_PLATFORM=android-24",
        "-DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON", "-DCMAKE_BUILD_TYPE=Release")
    run(cmake, "--build", NATIVE, "--target", "main", "--parallel", str(args.jobs))
    stage_libraries(ndk, exe)


if __name__ == "__main__":
    main()
