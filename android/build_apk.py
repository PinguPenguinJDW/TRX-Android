#!/usr/bin/env python3
"""Build and sign TRX APKs for arm64 Android."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
from urllib.request import urlopen
from xml.etree import ElementTree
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
TESTER_PACKAGE = "io.github.pingupenguinjdw.trx"
TESTER_LABEL = "TRX Android"
TESTER_STORE_PASSWORD = "TRX_TESTER_STORE_PASSWORD"
TESTER_KEY_PASSWORD = "TRX_TESTER_KEY_PASSWORD"
TESTER_ASSET_EXTENSIONS = {".csv", ".glsl", ".json5", ".lua"}
ANDROID_XML = "http://schemas.android.com/apk/res/android"
TESTER_LIBS = {f"lib{name}.so" for name in (
    "main", "SDL2", "avfilter", "avformat", "avcodec", "swscale", "swresample", "avutil",
)}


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
    parser.add_argument("--output", type=Path)
    parser.add_argument("--keystore", type=Path)
    parser.add_argument("--tester", action="store_true", help="build a nondebuggable public tester APK")
    parser.add_argument("--version-code", type=int)
    parser.add_argument("--source-url", help="HTTPS download for this build's corresponding source")
    parser.add_argument("--notices-file", type=Path, help="UTF-8 notices for the staged libraries")
    parser.add_argument("--key-alias")
    args = parser.parse_args()
    if args.tester:
        if not all([args.jni_libs, args.version_code, args.source_url, args.notices_file,
                    args.keystore, args.key_alias]):
            parser.error("--tester requires --jni-libs, --version-code, --source-url, "
                         "--notices-file, --keystore and --key-alias")
        if not 1 <= args.version_code < 2**31:
            parser.error("--version-code must be a positive Android integer")
        source_url = urlsplit(args.source_url)
        if source_url.scheme != "https" or not source_url.netloc:
            parser.error("--source-url must be an HTTPS download URL")
        if not args.keystore.is_file() or args.keystore.resolve().is_relative_to(ROOT):
            parser.error("--tester requires an existing private keystore outside the checkout")
        if args.keystore.resolve() == (Path.home() / ".android/debug.keystore").resolve():
            parser.error("--tester requires a separate signing key")
        if not args.notices_file.is_file() or not args.notices_file.read_text(encoding="utf-8").strip():
            parser.error("--notices-file must contain the third-party notices")
        if not os.environ.get(TESTER_STORE_PASSWORD):
            parser.error(f"set {TESTER_STORE_PASSWORD} for the signing process")
    else:
        args.version_code = args.version_code or 1
        args.keystore = args.keystore or Path.home() / ".android/debug.keystore"
    if args.output is None:
        args.output = BUILD / ("TRX-Android-tester.apk" if args.tester else "TRX-Android-debug.apk")
    return args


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


def tracked_assets():
    scopes = ["cfg", "modules", "scripts", *(f"games/{game}" for game in GAME_PACKS)]
    files = subprocess.check_output(
        ["git", "-C", ROOT, "ls-files", "-z", "--", *[(SHIP / scope).as_posix() for scope in scopes]]
    )
    tracked = [Path(name) for name in files.decode("utf-8").split("\0") if name]
    return {source.relative_to(SHIP).as_posix(): (ROOT / source).read_bytes() for source in tracked}


def supplementary_assets(workspace, installed=()):
    assets = {}
    for game, expected_hash in GAME_PACKS.items():
        image_dir = PurePosixPath("games", game, "images")
        image_dirs = [image_dir, image_dir / "og"] if game == "tr4" else [image_dir]
        with ZipFile(get_game_archive(workspace, game, expected_hash)) as pack:
            for name in pack.namelist():
                path = PurePosixPath(name)
                is_picture = path.parent in image_dirs and path.suffix == ".webp"
                is_tr2_bonus_track = game == "tr2" and name == "games/tr2/music/57.mp3"
                if name not in installed and (is_picture or is_tr2_bonus_track):
                    assets[name] = pack.read(name)
    return assets


def create_asset_bundle(workspace, tester):
    bundle = workspace / "trx-assets.zip"
    assets = tracked_assets()
    if tester:
        assets = {name: content for name, content in assets.items()
                  if PurePosixPath(name).suffix in TESTER_ASSET_EXTENSIONS}
    else:
        assets.update(supplementary_assets(workspace, assets))

    overlay = ANDROID / "assets"
    for source in sorted(overlay.rglob("*")):
        if source.is_file():
            name = source.relative_to(overlay).as_posix()
            if tester and source.suffix not in TESTER_ASSET_EXTENSIONS:
                continue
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


def sign_apk(build_tools, unsigned, args):
    if not args.tester and not args.keystore.is_file():
        args.keystore.parent.mkdir(parents=True, exist_ok=True)
        run(
            "keytool", "-genkeypair", "-keystore", args.keystore,
            "-storepass", "android", "-keypass", "android", "-alias", "androiddebugkey",
            "-dname", "CN=Android Debug,O=Android,C=US", "-keyalg", "RSA", "-keysize", "2048",
            "-validity", "10950",
        )
    signer = build_tools / "lib/apksigner.jar"
    signed = unsigned.with_name("signed.apk")
    store_pass = f"env:{TESTER_STORE_PASSWORD}" if args.tester else "pass:android"
    key_pass = store_pass
    if args.tester and TESTER_KEY_PASSWORD in os.environ:
        key_pass = f"env:{TESTER_KEY_PASSWORD}"
    run(
        "java", "-jar", signer, "sign", "--ks", args.keystore,
        "--ks-key-alias", args.key_alias if args.tester else "androiddebugkey",
        "--ks-pass", store_pass, "--key-pass", key_pass, "--out", signed, unsigned,
    )
    run("java", "-jar", signer, "verify", "--verbose", signed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="signed-", dir=args.output.parent) as directory:
        staged = Path(directory) / args.output.name
        shutil.copyfile(signed, staged)
        staged.replace(args.output)


def tester_manifest(workspace, source):
    ElementTree.register_namespace("android", ANDROID_XML)
    tree = ElementTree.parse(source)
    tree.getroot().set("package", TESTER_PACKAGE)
    application = tree.find("application")
    application.set(f"{{{ANDROID_XML}}}label", TESTER_LABEL)
    application.set(f"{{{ANDROID_XML}}}debuggable", "false")
    application.set(f"{{{ANDROID_XML}}}icon", "@android:drawable/ic_menu_compass")
    destination = workspace / "AndroidManifest.xml"
    tree.write(destination, encoding="utf-8", xml_declaration=True)
    return destination


def verify_tester_libraries(libraries):
    if set(library.name for library in libraries) != TESTER_LIBS:
        raise SystemExit("The isolated tester stage must contain the eight TRX libraries.")
    avutil = next(library for library in libraries if library.name == "libavutil.so")
    required = (b"--disable-autodetect", b"--enable-gpl", b"--disable-nonfree", b"--enable-version3")
    configuration = avutil.read_bytes()
    if not all(flag in configuration for flag in required):
        raise SystemExit("The tester APK requires the minimal source-built FFmpeg stage.")
    receipt = avutil.parents[2] / "ffmpeg-build.json"
    require_files(receipt)
    provenance = json.loads(receipt.read_text(encoding="utf-8"))
    hashes = {library.name: file_sha256(library) for library in libraries}
    if provenance.get("libraries") != hashes:
        raise SystemExit("The tester library hashes do not match the public native build receipt.")


def build_apk(args, workspace, build_tools, android_jar, native_libraries, version):
    suffix = ".exe" if os.name == "nt" else ""
    aapt2 = build_tools / f"aapt2{suffix}"
    zipalign = build_tools / f"zipalign{suffix}"
    dex = compile_dex(workspace, args.sdl_java, build_tools, android_jar)
    assets, manifest = create_asset_bundle(workspace, args.tester)
    android_manifest = ANDROID / "AndroidManifest.xml"
    resources = []
    if args.tester:
        android_manifest = tester_manifest(workspace, android_manifest)
    else:
        icon = workspace / "drawable" / "trx_icon.png"
        icon.parent.mkdir()
        shutil.copyfile(ROOT / "data/trx/icon.png", icon)
        run(aapt2, "compile", "-o", workspace, icon)
        resources.append(workspace / "drawable_trx_icon.png.flat")
    raw_apk = workspace / "unaligned.apk"
    run(
        aapt2, "link", "-o", raw_apk, "-I", android_jar,
        "--manifest", android_manifest, "--min-sdk-version", MIN_SDK,
        "--target-sdk-version", TARGET_SDK, "--version-code", str(args.version_code),
        "--version-name", version, *resources,
    )
    with ZipFile(raw_apk, "a", compression=ZIP_DEFLATED) as apk:
        apk.write(dex, "classes.dex")
        apk.write(assets, "assets/trx-assets.zip", compress_type=ZIP_STORED)
        apk.write(manifest, "assets/trx-assets.manifest")
        if args.tester:
            notices = args.notices_file.read_text(encoding="utf-8").strip()
            apk.writestr("assets/trx-tester-notices.txt", f"Corresponding source\n"
                         f"{args.source_url}\n\n{notices}\n")
        for library in native_libraries:
            apk.write(library, f"lib/arm64-v8a/{library.name}", compress_type=ZIP_STORED)
    aligned = workspace / "aligned.apk"
    run(zipalign, "-P", "16", "-f", "4", raw_apk, aligned)
    run(zipalign, "-c", "-P", "16", "4", aligned)
    sign_apk(build_tools, aligned, args)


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

    libraries = sorted(abi_dir.glob("*.so"))
    if args.tester:
        verify_tester_libraries(libraries)
    BUILD.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="apk-", dir=BUILD) as temp:
        build_apk(args, Path(temp), build_tools, android_jar, libraries, version)
    print(f"Created {args.output.resolve()}")


if __name__ == "__main__":
    main()
