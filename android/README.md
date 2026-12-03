# TRX on Android

This source preview runs Tomb Raider I–IV on an ARM64 Android device with OpenGL ES 3.2 and Android 7.0 (API 24) or newer. To try it from scratch, build the APK, open the launcher once, then copy the original PC data for a game you own. You can start with a single game. [Android preview release](https://github.com/PinguPenguinJDW/TRX-Android/releases/tag/android-preview-1)

## Build on Windows

Install Git, Python 3.12+, a JDK (tested with 21), and the following Android SDK components. The build uses `ANDROID_HOME` or the SDK under `%LOCALAPPDATA%\Android\Sdk`.

- Android platform 36 and build-tools 36.0.0
- Platform-tools for ADB
- NDK 27.0.12077973 and SDK CMake 3.22.1

Clone the source preview with Git, then build it in PowerShell. It builds and verifies the native libraries, then packages and signs the APK. The first build downloads pinned native dependencies and official TRX support packs for all four games. Downloaded files, native objects, and the APK live under `build/android/`.

```powershell
git clone --branch android-preview-1 https://github.com/PinguPenguinJDW/TRX-Android.git
cd TRX-Android
python android/build_apk.py
```

If you already have a Git checkout, run just the last command at its root. The build reads tracked runtime assets from Git. For the latest Android development sources, clone the `android/first-playable` branch instead.

For an APK-only change or to package libraries already staged from this checkout, skip the native build explicitly. Use `--output` to keep a diagnostic APK alongside the main build.

```powershell
python android/build_apk.py --jni-libs build/android/jniLibs --output build/android/TRX-Android-diagnostic.apk
```

## Install your local build

Enable USB debugging on your phone, connect it, and accept its USB debugging prompt. Run `adb devices` and check that the phone is listed as `device`. Set `ANDROID_SERIAL` if more than one is attached. The first launch creates the game's storage directory and shows where to put the original files.

```powershell
$sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { "$env:LOCALAPPDATA\Android\Sdk" }
$adb = Join-Path $sdk "platform-tools\adb.exe"
$package = "dev.lostartefacts.trx.debug"
$files = "/sdcard/Android/data/$package/files"
& $adb devices
& $adb install -r build/android/TRX-Android-debug.apk
& $adb shell am start -n "$package/dev.lostartefacts.trx.LauncherActivity"
```

### Tester APK setup

If the release lists a tester APK, use its matching source and support helper. This build uses the package ID `io.github.pingupenguinjdw.trx` and has its own data directory. Its game support files are prepared on your computer. The personal build above already packages those files.

After setting `$adb` as above, run these commands from the matching checkout. Set `$apk` to the tester APK you downloaded. Open the selector once before pushing the support files.

```powershell
$apk = "D:\Downloads\TRX-tester.apk"
$package = "io.github.pingupenguinjdw.trx"
$files = "/sdcard/Android/data/$package/files"
& $adb install -r $apk
& $adb shell am start -n "$package/dev.lostartefacts.trx.LauncherActivity"
python android/prepare_tester_assets.py
& $adb push "build/android/tester-support/." "$files/"
```

Then use the same retail data instructions below. The package ID in `$package` determines which installation receives the files. [Preview release](https://github.com/PinguPenguinJDW/TRX-Android/releases/tag/android-preview-1)

## Copy original PC game data

The table shows paths **relative to `$files`**. For the personal build this is `/sdcard/Android/data/dev.lostartefacts.trx.debug/files/`. For the tester build it is `/sdcard/Android/data/io.github.pingupenguinjdw.trx/files/`. Begin with an installed or extracted classic PC copy. If your Steam, GOG or disc release contains a disc image, extract it first. [Upstream disc extraction guide](../docs/trx/INSTALLING.md#extracting-gog--steam-disk-images)

| Game | Files in your PC copy | Destination on the phone |
| --- | --- | --- |
| TR1 | `DATA/*.PHD` including `TITLE.PHD` | `games/tr1/levels/` |
| | Original movies in `FMV/` and numbered soundtrack files in `music/` | `games/tr1/fmv/` and `games/tr1/music/` |
| TR2 | `DATA/*.TR2` including `TITLE.TR2`, and `DATA/MAIN.SFX` | `games/tr2/levels/` and `games/tr2/main.sfx` |
| | Movies in `FMV/` and numbered soundtrack files in `music/` | `games/tr2/fmv/` and `games/tr2/music/` |
| TR3 | `DATA/*.TR2` including `TITLE.TR2`, and `DATA/MAIN.SFX` | `games/tr3/levels/` and `games/tr3/main.sfx` |
| | `CUTS/*.TR2`, `AUDIO/CDAUDIO.WAD`, movies in `FMV/` | `games/tr3/cuts/`, `games/tr3/audio/cdaudio.wad`, `games/tr3/fmv/` |
| TR4 | `DATA/*.TR4` including `TITLE.TR4`, and `DATA/CUTSEQ.PAK` | `games/tr4/levels/` for both |
| | Named WAV files in `AUDIO/` and movies in `FMV/` | `games/tr4/audio/` and `games/tr4/fmv/` |

Copy the full level set, including gym and cutscene files in the listed directories. The selector uses the title file to show **Ready to Play**. The engine checks the levels named in that game's gameflow when it starts. TR1 music uses names such as `track57.ogg`. TR2 also supports the upstream installer's [music pack](https://lostartefacts.dev/aux/trx/tr2-music.zip).

**PowerShell example.** Use the same PowerShell window as the install step. Set `$pc` to the extracted directory containing the game's `DATA` folder and choose `tr1`, `tr2`, `tr3` or `tr4`. The example copies files with lowercase names for Android. It skips optional folders or file types that your edition lacks.

```powershell
$game = "tr4"
$pc = "D:\Games\Tomb Raider IV"
$target = "$files/games/$game"

function Send-GameFiles($source, $pattern, $destination) {
    $folder = Join-Path $pc $source
    if (!(Test-Path -LiteralPath $folder -PathType Container)) { return }
    foreach ($file in Get-ChildItem -LiteralPath $folder -File -Filter $pattern) {
        & $adb shell mkdir -p $destination
        if ($LASTEXITCODE) { throw "Could not create $destination" }
        $name = $file.Name.ToLowerInvariant()
        & $adb push $file.FullName "$destination/$name"
        if ($LASTEXITCODE) { throw "Could not copy $($file.FullName)" }
    }
}

$levelFiles = @{ tr1 = "*.phd"; tr2 = "*.tr2"; tr3 = "*.tr2"; tr4 = "*.tr4" }
if (!$levelFiles.ContainsKey($game)) { throw "Choose tr1, tr2, tr3 or tr4" }
if (!(Get-ChildItem -LiteralPath (Join-Path $pc "DATA") -File -Filter $levelFiles[$game] -ErrorAction Stop)) {
    throw "Expected $($levelFiles[$game]) levels under $pc\DATA"
}
Send-GameFiles "DATA" $levelFiles[$game] "$target/levels"
foreach ($ext in "*.rpl", "*.bik", "*.avi", "*.mp4") { Send-GameFiles "FMV" $ext "$target/fmv" }
if ($game -in "tr1", "tr2") {
    foreach ($ext in "*.ogg", "*.mp3", "*.flac", "*.wav") { Send-GameFiles "music" $ext "$target/music" }
}
if ($game -in "tr2", "tr3") { Send-GameFiles "DATA" "MAIN.SFX" $target }
if ($game -eq "tr3") {
    Send-GameFiles "CUTS" "*.tr2" "$target/cuts"
    Send-GameFiles "AUDIO" "cdaudio.wad" "$target/audio"
}
if ($game -eq "tr4") {
    Send-GameFiles "DATA" "CUTSEQ.PAK" "$target/levels"
    Send-GameFiles "AUDIO" "*.wav" "$target/audio"
}

& $adb shell ls "$target/levels"
& $adb shell am start -S -n "$package/dev.lostartefacts.trx.LauncherActivity"
```

For example, the TR4 listing should include `title.tr4`, `angkor1.tr4` and `cutseq.pak`. Choose **Tomb Raider IV → Play Game → New Game** to start Angkor Wat. If a game fails to start, run `& $adb logcat -d -s TRX:V` and check the reported file name against the table.

### Existing OpenLara collection on the same phone

For the personal build, the optional helper reads retail files from `/sdcard/Android/data/com.xproger.openlara/files/` and fills missing files in TRX's own game directories. To copy just the fourth game, add `tr4` after the script name in the second command.

```powershell
& $adb push android/provision-openlara.sh /data/local/tmp/trx-provision-openlara.sh
& $adb shell sh /data/local/tmp/trx-provision-openlara.sh
& $adb shell am start -S -n dev.lostartefacts.trx.debug/dev.lostartefacts.trx.LauncherActivity
```

## Controller and saves

The selector displays the installed title artwork. To use custom artwork, place `tr1.jpg` through `tr4.jpg` in `$files/launcher/`. The same directory accepts `classic-font.png` and `classic-font.json` from an existing launcher. The music switch controls the selector's TR1 title theme when its track is installed.

In TR1–III, use the inventory passport to save or load. TR4 has its own Save Game and Load Game menus. Save before returning to the selector. Slots live under `files/saves/tr1/` through `files/saves/tr4/`. The screenshot shortcut writes a JPEG under `files/screenshots/<game>/`. To back up all native saves to your computer, run the following with the original data path from above.

```powershell
& $adb pull "$files/saves" ".\trx-save-backup"
```

Keep the signing key used for your first install and use `adb install -r` for subsequent builds. Uninstalling the package can remove its app-specific storage.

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

TR4 is experimental upstream. On a Pixel 9 Pro, the Android build launched Angkor Wat from New Game, accepted virtual gamepad input and restored Lara's saved position from Load Game after restarting the game. The engine's `endlevel` command also advanced from Angkor Wat into Race for the Iris. Campaign coverage beyond that transition is unverified.

## Graphics

Each game applies the Android enhanced graphics preset on first launch to settings that still have their default values. It targets 60 FPS with VSync and renders at the phone's selected display resolution (2142 × 960 in landscape on the test Pixel 9 Pro). It uses 4× MSAA, up to 16× anisotropic filtering and 30% surface relief. Game logic advances at 30 ticks per second. The profile also enables TRX's lighting, water effects, reflections and sprite shadows.

Use the in-game graphics settings to change frame rate, multisampling, filtering or surface relief. A relief setting of 0% removes the shading derived from texture brightness. The frame-rate options are 30, 60, 90 and 120 FPS. Android and the display choose the available refresh rate. The Android preset is available in the presets menu to reapply later.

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

The branch `android/first-playable` carries the port. In a fresh fork clone, add the upstream remote once.

```powershell
git remote add upstream https://github.com/LostArtefacts/TRX.git
```
The shared engine, gameplay, Lua modules, level scripts and render assets stay in their upstream directories. The Android wrapper builds that checkout into `libmain.so`. Its Java activity provides storage, orientation and launch arguments through SDL. The GLES backend and shared shader compatibility changes are the main engine integration points.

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
