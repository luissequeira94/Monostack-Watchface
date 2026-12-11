# Monostack

Monostack watch face for Wear OS, built with Watch Face Format.

<p align="center"><img src="docs/screenshot.png" width="320" alt="Monostack watch face"></p>

A minimal digital instrument watch face for Wear OS, built with the
[Watch Face Format](https://developer.android.com/training/wearables/wff). No code, no
companion app: just resources. Needs Wear OS 5 or later (Watch Face Format v2).

## Features

- Stacked hours over minutes in Shure Tech Mono
- 14 color schemes in the watch face editor (all 13 dark themes use pure `#000000` OLED
  black backgrounds with no background sheen; Daylight remains the light theme): Dusk,
  Moonlight, Daylight, OLED Black, Nord, Gruvbox, Tokyo Night, Dracula, Monochrome,
  Catppuccin, Solarized, Everforest, Kanagawa, Cyberpunk
- Four customizable corner complication slots (`RANGED_VALUE`, `GOAL_PROGRESS`,
  `SHORT_TEXT`, `MONOCHROMATIC_IMAGE`, `SMALL_IMAGE`, `EMPTY`), each paired with a matching
  bezel progress arc and track only when given ranged or goal data (defaults: battery, steps,
  heart rate, sunrise/sunset)
- Calendar tap targets on date and weekday, plus native tap actions on each complication
- 60-dot minute track with an optional native ticking seconds dot (**Seconds dot**, off by
  default to avoid 1 Hz wakeups) and 6 o'clock clearance for the status pill
- OLED-friendly always-on mode drops the background, gauges, and icons to black, dims the
  digits and complication values, and hides date/weekday by default (**Minimal always-on**)

## Install & Deploy

### Requirements

- Android SDK (`build-tools` 34+, `platform` 34+, `platform-tools`/`adb`) — auto-detected via
  `ANDROID_HOME`, `ANDROID_SDK_ROOT`, or `%LOCALAPPDATA%\Android\Sdk`
- [uv](https://docs.astral.sh/uv/)
- `keytool` (to auto-create `~/.android/debug.keystore` on first build if missing)

### From source (Windows PowerShell)

```powershell
.\deploy.ps1                       # build, install on connected watch, and activate
.\deploy.ps1 192.168.1.50:5555     # build, connect over wireless adb, install, and activate
.\deploy.ps1 192.168.1.50:5555 -Clean  # uninstall first, then reinstall (clears cached schemas)
.\deploy.ps1 -NoActivate           # build and install without switching the active face
.\deploy.ps1 -BuildOnly            # build and sign build\monostack-watchface.apk only
```

## Usage & Customization

Set **Monostack** as the active face from your watch's face picker, or manually over adb:

```sh
adb shell am broadcast -a com.google.android.wearable.app.DEBUG_SURFACE \
    --es operation set-watchface --es watchFaceId us.lastra.monostack.watchface
```

Long-press the watch face → **Customize** (or open **Edit** in your phone's Wear OS
companion app) to pick one of the 14 **Color scheme** presets, toggle **Seconds dot** or
**Minimal always-on**, or customize any of the four corner complication slots (**Top left**,
**Top right**, **Bottom left**, **Bottom right**).

## Development

`res/raw/watchface.xml` is generated from `extras/gen_face.py` using pure stdlib Python;
`deploy.ps1` runs it on every build. The generator holds the theme palettes, bezel gauge
geometry, four complication slot layouts, and vertical positioning (`TIME_Y` shifts the
dial vertically).

`extras/prep_fonts.py` subsets the font in `res/font` (`dial_mono.ttf`) to ASCII, the
degree sign, and the icon glyphs, and normalizes icon glyph bearings. `extras/wallpaper.py`
renders a matching phone wallpaper (`extras/wallpaper.png`, `extras/lockscreen.png`,
1080x2400); a `quadrants` style places the four corner accent colors in their corners.

## License

MIT © 2026 Shaun Lastra. See [LICENSE](LICENSE).

The bundled font subset is Shure Tech Mono Nerd Font, derived from Share
Tech Mono by Carrois Type Design, under the SIL Open Font License (`LICENSE-fonts.txt`).
