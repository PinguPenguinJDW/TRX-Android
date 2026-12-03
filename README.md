# TRX for Android

Play the classic PC versions of Tomb Raider I, II, III and IV on an ARM64 Android phone. This unofficial fork brings the Lost Artefacts TRX engine to Android with a controller-friendly game selector. Pick an adventure to open its own title screen, inventory and save menu. Tomb Raider IV: The Last Revelation is experimental.

**Get started** · [Install the preview and add your game files](android/README.md#install-the-downloadable-preview) · [Download the Android preview](https://github.com/PinguPenguinJDW/TRX-Android/releases/tag/android-preview-1)

Bring the original PC data for each game you want to play. The guide walks through installing the signed APK and copying the levels, sound and movies from your own installation. It also covers building from source. The phone needs Android 7.0 or later and OpenGL ES 3.2.

![Android game selector with Tomb Raider IV selected](android/screenshots/game-selector.png)

*Pixel 9 Pro. This selector uses optional custom title artwork and lettering.*

## What the Android fork adds

- A four-game launcher with touch and controller navigation, title music, and a shortcut to return to the selector.
- An OpenGL ES renderer with a native-resolution, 60 FPS default. The Android graphics preset adds 4× multisample anti-aliasing where supported, bilinear and anisotropic filtering, adjustable texture relief, and the engine’s lighting, fog, water and shadow effects.
- Interpolated 30, 60, 90 or 120 FPS rendering with a display refresh request. Gameplay simulation runs at the original 30 ticks per second. The frame counter and in-game screenshot shortcuts work from a controller.
- Separate native saves for each game and an optional importer for a limited set of OpenLara checkpoints. The launcher asks for confirmation before returning to the selector.

## Tested on a Pixel 9 Pro

| Tomb Raider I · Caves | Tomb Raider IV · Angkor Wat |
| --- | --- |
| ![Lara in the snow at the entrance to Caves](android/screenshots/caves.png) | ![Young Lara in Angkor Wat, with daylight entering through the temple wall](android/screenshots/angkor-wat.png) |

- **TR1–III.** Device checks covered the three native title menus and loading saved positions in St. Francis’ Folly, The Great Wall and Jungle. In Caves, the controller check exercised movement, jump, inventory, pause, the FPS counter and screenshots.
- **TR4.** New Game reached Angkor Wat. Movement, jumping, saving and loading after an app restart were exercised. The engine’s level-complete command advanced to Race for the Iris. Full campaign progression remains unverified.
- **Performance.** The default targets 60 FPS, and a short Angkor Wat sample measured 60 FPS. With 120 FPS selected on the Pixel, two short Caves samples averaged 116 and 120 presented frames per second at 2142 × 960. Sustained performance, other levels and other phones can differ.

The device controller checks used Android virtual gamepad events. Reports from other phones and physical controllers are welcome. Include the phone, Android version, game, level, graphics settings and reproduction steps in an [Android fork issue](https://github.com/PinguPenguinJDW/TRX-Android/issues).

## Upstream and credits

Lost Artefacts and the TRX contributors maintain the original game engine, gameplay, Lua modules, UI and desktop releases. Core Design created the original Tomb Raider games. Upstream artwork credits include Kidd Bowyer for the TR1 title screen, goblan and posix for HD assets, and Arsunt for TR2 HD images.

[Upstream TRX](https://github.com/LostArtefacts/TRX) · [Lost Artefacts](https://lostartefacts.dev/) · [Desktop installation](docs/trx/INSTALLING.md) · [Upstream changelog](docs/CHANGELOG.md) · [GNU GPL v3](COPYING.md)
