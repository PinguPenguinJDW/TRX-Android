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
IMAGE_URL = "https://lostartefacts.dev/aux/trx/tr1.zip"
IMAGE_SHA256 = "12b24e43affe2d0bf0b22d4af8012f6221cadc800ad778977bc3d886c109cc00"
IMAGE_CACHE = BUILD / "tmp" / "tr1.zip"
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


def get_image_archive(workspace):
    if not IMAGE_CACHE.is_file():
        download = workspace / "tr1.zip"
        print(f"Downloading TR1 images from {IMAGE_URL}", flush=True)
        with urlopen(IMAGE_URL, timeout=60) as response, download.open("wb") as output:
            shutil.copyfileobj(response, output)
        if file_sha256(download) != IMAGE_SHA256:
            raise SystemExit("The TR1 image download did not match its expected SHA-256.")
        IMAGE_CACHE.parent.mkdir(parents=True, exist_ok=True)
        download.replace(IMAGE_CACHE)
    if file_sha256(IMAGE_CACHE) != IMAGE_SHA256:
        raise SystemExit(f"The TR1 image archive has an unexpected SHA-256: {IMAGE_CACHE}")
    return IMAGE_CACHE


def create_asset_bundle(workspace):
    bundle = workspace / "trx-assets.zip"
    image_archive = get_image_archive(workspace)
    scopes = ["cfg", "games/tr1", "modules", "scripts"]
    files = subprocess.check_output(
        ["git", "-C", ROOT, "ls-files", "-z", "--", *[(SHIP / scope).as_posix() for scope in scopes]]
    )
    tracked = [Path(name) for name in files.decode("utf-8").split("\0") if name]
    assets = {source.relative_to(SHIP).as_posix(): (ROOT / source).read_bytes() for source in tracked}
    with ZipFile(image_archive) as images:
        for name in images.namelist():
            path = PurePosixPath(name)
            if path.parent == PurePosixPath("games/tr1/images") and path.suffix == ".webp":
                if name not in assets:
                    assets[name] = images.read(name)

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
