#!/usr/bin/env python3
"""Build and sign the TRX debug APK for arm64 Android."""

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from urllib.request import urlopen
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo


ANDROID = Path(__file__).resolve().parent
ROOT = ANDROID.parent
BUILD = ROOT / "build" / "android"
SHIP = Path("data/trx/ship")
SDL_JAVA = (
    BUILD / "deps/SDL-release-2.32.10/android-project/app/src/main/java"
)
GAME_PACKS = {
    "tr1": "12b24e43affe2d0bf0b22d4af8012f6221cadc800ad778977bc3d886c109cc00",
    "tr2": "b2218b185459ccba8d64a09588ed406000441ad2745435750bbff4a4f7bb19d0",
    "tr3": "f004bc1aad160ef7893c7a71e33f7f82a007195351411d94b129de4a6ef63f0c",
    "tr4": "3710606ec686a2992816ffcb91ffe1fda193ef4d002495939577ef25de457578",
}
MIN_SDK = "24"
TARGET_SDK = "34"


def parse_args():
    default_sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if not default_sdk and os.environ.get("LOCALAPPDATA"):
        default_sdk = Path(os.environ["LOCALAPPDATA"]) / "Android" / "Sdk"

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sdk", type=Path, default=default_sdk)
    parser.add_argument("--sdl-java", type=Path, default=SDL_JAVA)
    parser.add_argument(
        "--jni-libs", type=Path,
        help="package prebuilt libraries from this directory and skip the native build",
    )
    parser.add_argument("--output", type=Path, default=BUILD / "TRX-Android-debug.apk")
    parser.add_argument("--keystore", type=Path, default=Path.home() / ".android/debug.keystore")
    return parser.parse_args()


def run(*args):
    subprocess.run(args, check=True)


def require_files(*paths):
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise SystemExit("Missing APK build inputs:\n" + "\n".join(missing))


def file_sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def get_game_archive(workspace, game, expected_hash):
    cache = BUILD / "tmp" / f"{game}.zip"
    if not cache.is_file():
        download = workspace / f"{game}.zip"
        url = f"https://lostartefacts.dev/aux/trx/{game}.zip"
        print(f"Downloading {game} assets from {url}", flush=True)
        with urlopen(url, timeout=60) as response, download.open("wb") as output:
            shutil.copyfileobj(response, output)
        if file_sha256(download) != expected_hash:
            raise SystemExit(f"The {game} download did not match its expected SHA-256.")
        cache.parent.mkdir(parents=True, exist_ok=True)
        download.replace(cache)
    if file_sha256(cache) != expected_hash:
        raise SystemExit(f"The {game} archive has an unexpected SHA-256: {cache}")
    return cache


def create_asset_bundle(workspace):
    bundle = workspace / "trx-assets.zip"
    scopes = ["cfg", "modules", "scripts", *(f"games/{game}" for game in GAME_PACKS)]
    files = subprocess.check_output(
        ["git", "-C", ROOT, "ls-files", "-z", "--", *[(SHIP / scope).as_posix() for scope in scopes]]
    )
    tracked = [Path(name) for name in files.decode("utf-8").split("\0") if name]
    assets = {source.relative_to(SHIP).as_posix(): (ROOT / source).read_bytes() for source in tracked}
    for game, expected_hash in GAME_PACKS.items():
        image_dir = PurePosixPath("games", game, "images")
        image_dirs = [image_dir, image_dir / "og"] if game == "tr4" else [image_dir]
        with ZipFile(get_game_archive(workspace, game, expected_hash)) as pack:
            for name in pack.namelist():
                path = PurePosixPath(name)
                is_picture = path.parent in image_dirs and path.suffix == ".webp"
                is_tr2_bonus_track = game == "tr2" and name == "games/tr2/music/57.mp3"
                if name not in assets and (is_picture or is_tr2_bonus_track):
                    assets[name] = pack.read(name)

    overlay = ANDROID / "assets"
    for source in sorted(overlay.rglob("*")):
        if source.is_file():
            name = source.relative_to(overlay).as_posix()
            if name in assets:
                raise ValueError(f"Android asset would shadow upstream: {name}")
            assets[name] = source.read_bytes()

    manifest = workspace / "trx-assets.manifest"
    with ZipFile(bundle, "w") as finished, manifest.open("w", encoding="utf-8", newline="\n") as index:
        for name, content in sorted(assets.items()):
            finished.writestr(ZipInfo(name), content, compress_type=ZIP_DEFLATED)
            index.write(f"{hashlib.sha256(content).hexdigest()} {name}\n")
    return bundle, manifest


def compile_dex(workspace, sdl_java, build_tools, android_jar):
    classes = workspace / "classes"
    classes.mkdir()
    sources = sorted(sdl_java.rglob("*.java")) + sorted((ANDROID / "src").rglob("*.java"))
    run("javac", "--release", "8", "-Xlint:-options", "-cp", android_jar, "-d", classes, *sources)
    classes_jar = workspace / "classes.jar"
    run("jar", "cf", classes_jar, "-C", classes, ".")
    run(
        "java", "-cp", build_tools / "lib/d8.jar", "com.android.tools.r8.D8", "--min-api", MIN_SDK,
        "--lib", android_jar, "--output", workspace, classes_jar,
    )
    return workspace / "classes.dex"


def sign_apk(build_tools, unsigned, output, keystore):
    if not keystore.is_file():
        keystore.parent.mkdir(parents=True, exist_ok=True)
        run(
            "keytool", "-genkeypair", "-keystore", keystore,
            "-storepass", "android", "-keypass", "android", "-alias", "androiddebugkey",
            "-dname", "CN=Android Debug,O=Android,C=US", "-keyalg", "RSA", "-keysize", "2048",
            "-validity", "10950",
        )
    signer = build_tools / "lib/apksigner.jar"
    signed = unsigned.with_name("signed.apk")
    run(
        "java", "-jar", signer, "sign", "--ks", keystore, "--ks-key-alias", "androiddebugkey",
        "--ks-pass", "pass:android", "--key-pass", "pass:android", "--out", signed, unsigned,
    )
    run("java", "-jar", signer, "verify", "--verbose", signed)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="signed-", dir=output.parent) as directory:
        staged = Path(directory) / output.name
        shutil.copyfile(signed, staged)
        staged.replace(output)


def build_apk(args, workspace, build_tools, android_jar, native_libraries, version):
    suffix = ".exe" if os.name == "nt" else ""
    aapt2 = build_tools / f"aapt2{suffix}"
    zipalign = build_tools / f"zipalign{suffix}"
    dex = compile_dex(workspace, args.sdl_java, build_tools, android_jar)
    assets, manifest = create_asset_bundle(workspace)

    icon = workspace / "drawable" / "trx_icon.png"
    icon.parent.mkdir()
    shutil.copyfile(ROOT / "data/trx/icon.png", icon)
    run(aapt2, "compile", "-o", workspace, icon)
    raw_apk = workspace / "unaligned.apk"
    run(
        aapt2, "link", "-o", raw_apk, "-I", android_jar,
        "--manifest", ANDROID / "AndroidManifest.xml", "--min-sdk-version", MIN_SDK,
        "--target-sdk-version", TARGET_SDK, "--version-code", "1", "--version-name", version,
        workspace / "drawable_trx_icon.png.flat",
    )
    with ZipFile(raw_apk, "a", compression=ZIP_DEFLATED) as apk:
        apk.write(dex, "classes.dex")
        apk.write(assets, "assets/trx-assets.zip", compress_type=ZIP_STORED)
        apk.write(manifest, "assets/trx-assets.manifest")
        for library in native_libraries:
            apk.write(library, f"lib/arm64-v8a/{library.name}", compress_type=ZIP_STORED)
    aligned = workspace / "aligned.apk"
    run(zipalign, "-P", "16", "-f", "4", raw_apk, aligned)
    run(zipalign, "-c", "-P", "16", "4", aligned)
    sign_apk(build_tools, aligned, args.output, args.keystore)


def main():
    args = parse_args()
    if not args.sdk:
        raise SystemExit("Set ANDROID_HOME or supply --sdk.")
    build_tools = args.sdk / "build-tools/36.0.0"
    android_jar = args.sdk / "platforms/android-36/android.jar"
    require_files(build_tools / "lib/d8.jar", android_jar)
    version = subprocess.check_output(
        ["git", "-C", ROOT, "describe", "--tags", "--match", "trx-*", "--always"],
        text=True,
    ).strip()

    jni_libs = args.jni_libs
    if jni_libs is None:
        subprocess.run(
            [sys.executable, ROOT / "tools/build_android_native.py"], check=True,
            env={**os.environ, "ANDROID_HOME": str(args.sdk.resolve())},
        )
        jni_libs = BUILD / "jniLibs"
    abi_dir = jni_libs / "arm64-v8a"
    require_files(
        args.sdl_java / "org/libsdl/app/SDLActivity.java",
        abi_dir / "libSDL2.so", abi_dir / "libmain.so",
    )

    BUILD.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="apk-", dir=BUILD) as temp:
        build_apk(args, Path(temp), build_tools, android_jar, sorted(abi_dir.glob("*.so")), version)
    print(f"Created {args.output.resolve()}")


if __name__ == "__main__":
    main()
