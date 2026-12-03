# TRX on Android

Open **TRX** to choose Tomb Raider I, II, III or IV. Each selection opens that game's native title menu. The target is an ARM64 phone with OpenGL ES 3.2 and Android API 24 or newer.

## Build on Windows

Install Git, Python 3.12+, a JDK (tested with 21), and the following Android SDK components. The build uses `ANDROID_HOME` or the SDK under `%LOCALAPPDATA%\Android\Sdk`.

- Android platform 36 and build-tools 36.0.0
- Platform-tools for ADB
- NDK 27.0.12077973 and SDK CMake 3.22.1

Run this command from the repository root in PowerShell. It builds and verifies the native libraries, then packages and signs the APK. The first build downloads pinned native dependencies and official TRX support packs for all four games. Downloaded files, native objects, and the APK live under `build/android/`.

```powershell
python android/build_apk.py
```

For an APK-only change or to package libraries already staged from this checkout, skip the native build explicitly. Use `--output` to keep a diagnostic APK alongside the main build.

```powershell
python android/build_apk.py --jni-libs build/android/jniLibs --output build/android/TRX-Android-diagnostic.apk
```

## Install the collection

These commands use a USB-debugging device selected by ADB. Set `ANDROID_SERIAL` if more than one is attached. The first launch creates the game's storage directory and shows where to put the original files.

```powershell
$adb = "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe"
& $adb install -r build/android/TRX-Android-debug.apk
& $adb shell am start -n dev.lostartefacts.trx.debug/dev.lostartefacts.trx.LauncherActivity
```

If the phone already holds the previous OpenLara collection, run the following. The helper copies levels, cutscenes, movies, sound banks and available music for each installed game. Source directories and saves are separate from TRX. TRX validates every level named by the gameflow at startup.

```powershell
& $adb push android/provision-openlara.sh /data/local/tmp/trx-provision-openlara.sh
& $adb shell sh /data/local/tmp/trx-provision-openlara.sh
& $adb shell am start -S -n dev.lostartefacts.trx.debug/dev.lostartefacts.trx.LauncherActivity
```

For a fresh device, the root is `/sdcard/Android/data/dev.lostartefacts.trx.debug/files/`. Follow the [upstream PC file mapping](../docs/trx/INSTALLING.md#manually-copying-original-game-files) under `games/tr1`, `games/tr2` and `games/tr3`. TR1 uses `.PHD` levels. TR2 and TR3 use `.TR2` levels and `main.sfx`. Copy each game's original movies into its own `fmv/` directory. TR3 uses its own `cuts/` and `audio/cdaudio.wad`. TR1 numbered music uses names such as `track57.ogg`. For TR2 PC data without CD audio, the upstream installer offers a [TR2 music pack](https://lostartefacts.dev/aux/trx/tr2-music.zip) that extracts under the same root.

The selector uses the packaged title artwork or, when present, `tr1.jpg` through `tr4.jpg` from the previous launcher. To use its artwork and bitmap font, copy those four images, `classic-font.png` and `classic-font.json` from `launcher-art/` to the collection's `files/launcher/` directory. The music switch controls the selector's TR1 title theme.

In TR1–III, open inventory and select the passport to save or load. Each game stores its slots in its own directory under `saves/`. Use the same APK signature and `adb install -r` to keep these slots across builds.

| Action | PlayStation | Xbox |
| --- | --- | --- |
| Move and turn | D-pad or left stick | D-pad or left stick |
| Action / confirm | Cross | A |
| Jump | Square | X |
| Roll / back | Circle | B |
| Draw weapons | Triangle | Y |
| Walk | R1 | RB |
| Look | L1 | LB |
| Inventory | Share / Create | View |
| Pause / resume | Options | Menu |
| Crouch / sprint when available | L2 / R2 | LT / RT |
| Toggle frame-rate counter | L3 + R3 | Left stick click + right stick click |
| Save screenshot | L3 + Options | Left stick click + Menu |
| Return to game selector | Hold L1 + R1 and press Options | Hold LB + RB and press Menu |

In the selector, press Triangle or Y to toggle the title music. The touchscreen also works for selection and play.

## Tomb Raider IV — The Last Revelation

Choose **Tomb Raider IV** in the collection to launch The Last Revelation. To add just the fourth game's original data to an existing installation, run the helper with `tr4`.

```powershell
& $adb push android/provision-openlara.sh /data/local/tmp/provision-openlara.sh
& $adb shell sh /data/local/tmp/provision-openlara.sh tr4
```

For manual installation, copy the original PC game's `.tr4` levels and `cutseq.pak` into `games/tr4/levels/`, the numbered WAV files into `games/tr4/audio/`, and the FMVs into `games/tr4/fmv/`. These paths are relative to the collection's `/sdcard/Android/data/dev.lostartefacts.trx.debug/files/`. Use lowercase filenames for Android. TR4 writes native saves under `saves/tr4/`.

TR4 is experimental upstream. On a Pixel 9 Pro, the Android build launched Angkor Wat from New Game, accepted virtual gamepad input and restored Lara's saved position from Load Game after restarting the game. The engine's `endlevel` command also advanced from Angkor Wat into Race for the Iris. Campaign coverage beyond that transition is unverified.

## Graphics

Each game applies the Android enhanced graphics preset on first launch to settings that still have their default values. It targets 60 FPS with VSync and renders at the phone's selected display resolution (2142 × 960 in landscape on the test Pixel 9 Pro). It uses 4× MSAA, up to 16× anisotropic filtering and 30% surface relief. Game logic advances at 30 ticks per second. The profile also enables TRX's lighting, water effects, reflections and sprite shadows.

Use the in-game graphics settings to change frame rate, multisampling, filtering or surface relief. A relief setting of 0% restores the original flat shading on textured surfaces. The Android preset is available in the presets menu to reapply later.

## Carry over OpenLara saves

The Android app uses TRX's native passport format. The optional [host-side importer](import_openlara_saves.py) reads OpenLara OLS2 saves from the retail PC data layout and writes individual TRX v24 slots. Its supported locations are the first five TR1 level starts and the tested standing checkpoints in St. Francis' Folly, The Great Wall and Jungle. The original files and personal slots are separate from the APK and source tree.

To reproduce the conversion, use a disposable copy of a desktop TRX build matching the Android core, with the same retail level data, catalogs and injections. Give it an empty `saves/` directory. For every target level, use the native engine to save its initial state into the slot with the same number as the level. For example, the following replay creates the St. Francis' Folly template in TR1 slot 5.

```text
startup engine 1
startup mod "tr1"
startup level-num 5
@+1: lua assert(trx.savegame.save(5))
@+1: quit
```

Run `TRX.exe --headless --test-replay <replay-file>` with `TRX_DIR` set to the disposable installation and `TRX_SAVES_DIR` set to its `saves` directory. Repeat for TR1 levels 1–5 and level 1 of TR2 and TR3. On a host with Python and PyMongo installed, the following command converts the TR1 file. The importer's JSON output gives each slot's number, level and SHA-256 hash.

```powershell
python android/import_openlara_saves.py --game 1 --source build/android/import-source/tr1/savegame.dat --engine-dir build/android/import-host --output build/android/migrated-saves --first-slot 10
```

Copy each converted `trN/save_trN_XX.dat` into an empty slot under the Android app's `files/saves/trN/`. File suffixes start at zero, so `save_tr1_14.dat` appears as slot 15. Open the chosen game's passport and select **Load Game**. The checkpoint conversion carries Lara's room, position, facing, health and supported inventory. Internal enemy decisions, camera and audio state can differ between engines. Subsequent saves made through TRX's passport are ordinary TRX saves.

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

The native build reads the C and Lua lists in `src/meson.build` and runs the upstream generators. If upstream restructures that manifest, changes dependencies, or changes the desktop GL API or shaders, review the Android adapter during the merge. The APK packager reads the checkout's tracked TR1–IV and shared runtime assets, then adds Android-specific assets from `android/assets/`. Its Android version name comes from `git describe --tags --match 'trx-*' --always`. Keep the generated debug keystore for subsequent test builds.

After installing an update, launch Caves, check that Lara and the room render, move and jump, open inventory, pause and resume. Background the app and return to the same scene. Inspect `adb logcat -s TRX:V` for renderer or startup errors. With TRX in the foreground and Caves running, this repeatable check registers an Android virtual gamepad and captures the screen after each input for visual comparison.

```powershell
python android/check-controller.py --adb $adb
```

Once satisfied with the device check, fast-forward the playable branch to the tested integration commit. Future updates can use a new integration branch name.
