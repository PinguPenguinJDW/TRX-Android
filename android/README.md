# TRX on Android

This fork starts Tomb Raider I directly in Caves using the upstream `tr1` gameflow, its original gamepad bindings, and your PC game data. The test target is an ARM64 phone with OpenGL ES 3.2 and Android API 24 or newer.

## Build on Windows

Install Git, Python 3.12+, a JDK (tested with 21), and the following Android SDK components. The build uses `ANDROID_HOME` or the SDK under `%LOCALAPPDATA%\Android\Sdk`.

- Android platform 36 and build-tools 36.0.0
- Platform-tools for ADB
- NDK 27.0.12077973 and SDK CMake 3.22.1

Run this command from the repository root in PowerShell. It builds and verifies the native libraries, then packages and signs the APK. The first build downloads pinned native dependencies and the official TR1 image pack. Downloaded files, native objects, and the APK live under `build/android/`.

```powershell
python android/build_apk.py
```

For an APK-only change or to package libraries already staged from this checkout, skip the native build explicitly. Use `--output` to keep a diagnostic APK alongside the main build.

```powershell
python android/build_apk.py --jni-libs build/android/jniLibs --output build/android/TRX-Android-diagnostic.apk
```

## Install and start Caves

These commands use a USB-debugging device selected by ADB. Set `ANDROID_SERIAL` if more than one is attached. The first launch creates the game's storage directory and shows where to put the original files.

```powershell
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
& $adb install -r build/android/TRX-Android-debug.apk
& $adb shell am start -n dev.lostartefacts.trx.debug/dev.lostartefacts.trx.TrxActivity
```

If the phone already holds the OpenLara PC data layout from our earlier port, run the following. The helper copies the original level files and available numbered music tracks into TRX's own directory. The upstream gameflow validates all levels on startup, including the gym and cutscenes.

```powershell
& $adb push android/provision-openlara.sh /data/local/tmp/trx-provision-openlara.sh
& $adb shell sh /data/local/tmp/trx-provision-openlara.sh
& $adb shell am start -S -n dev.lostartefacts.trx.debug/dev.lostartefacts.trx.TrxActivity
```

For a fresh device, copy every `.PHD` from your original PC `DATA` directory into `/sdcard/Android/data/dev.lostartefacts.trx.debug/files/games/tr1/levels/`. Use the lowercase filenames from the gameflow where possible. Optional numbered music files go in the sibling `music/` directory using names such as `track57.ogg`. This test setup goes straight to gameplay and skips missing intro movies. Open **TRX Debug** to play.

| Action | PlayStation | Xbox |
| --- | --- | --- |
| Move and turn | D-pad | D-pad |
| Action / confirm | Cross | A |
| Jump | Square | X |
| Roll / back | Circle | B |
| Draw weapons | Triangle | Y |
| Walk | R1 | RB |
| Inventory | Share / Create | View |
| Pause / resume | Options | Menu |

## Take an upstream update

The local branch `android/first-playable` carries the port. The `upstream` remote points to LostArtefacts/TRX. Its shared engine, gameplay, Lua modules, level scripts and render assets stay in their upstream directories. The Android wrapper builds that checkout into `libmain.so`. Its Java activity provides storage, orientation and launch arguments through SDL. The GLES backend and shared shader compatibility changes are the main engine integration points.

To try an update while keeping a known playable branch, start with a clean checkout of the playable branch and create an integration branch. Replace `upstream/develop` with a specific upstream tag if targeting a release.

```powershell
git switch android/first-playable
git switch -c android/update-core
git fetch upstream --tags
git merge upstream/develop
python android/build_apk.py
```

The native build reads the C and Lua lists in `src/meson.build` and runs the upstream generators. If upstream restructures that manifest, changes dependencies, or changes the desktop GL API or shaders, review the Android adapter during the merge. The APK packager reads the checkout's tracked TR1 and shared runtime assets. Its Android version name comes from `git describe --tags --match 'trx-*' --always`. Updates use the same Android package and signing key, so `adb install -r` upgrades the existing installation and retains imported levels, settings and saves. Keep the generated debug keystore for subsequent test builds.

After installing an update, launch Caves, check that Lara and the room render, move and jump, open inventory, pause and resume. Background the app and return to the same scene. Inspect `adb logcat -s TRX:V` for renderer or startup errors. With TRX in the foreground and Caves running, this repeatable check registers an Android virtual gamepad and captures the screen after each input for visual comparison.

```powershell
python android/check-controller.py --adb $adb
```

Once satisfied with the device check, fast-forward the playable branch to the tested integration commit. Future updates can use a new integration branch name.
