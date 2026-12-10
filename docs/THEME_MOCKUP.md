# Glass theme mock-up (branch `theme-mockup`)

A look-and-feel prototype for TekGrab. It does not replace the working app: `tekgrab.gui.main_window` and the download engine are untouched.

Try it (any system with PySide6):

    pip install "PySide6-Essentials>=6.8" "yt-dlp[default]"
    PYTHONPATH=src python -m tekgrab.gui.glass --theme teal      # or charcoal

Screenshots: `QT_QPA_PLATFORM=offscreen python scripts/render_theme_shots.py --scale 1.5 --size 3840x2160 --out shots`

## What is here

- `src/tekgrab/gui/theme/`: colours (`palette.py`), style sheet (`qss.py`), procedural background (`background.py`), line icons (`icons.py`), widgets (`widgets.py`), font choice (`fonts.py`), theme switching (`manager.py`).
- `src/tekgrab/gui/glass/`: the window (`window.py`), screens (`pages.py`), Settings panel (`settings_panel.py`), cards (`cards.py`), sample data (`mockdata.py`).
- Two themes: Charcoal Glass (green accent) and Teal Glass (glowing teal borders).
- Fonts: Segoe UI Variable, then Segoe UI, then Inter / Noto Sans.
- Appearance choices are saved to `appearance.json` in the TekGrab config folder (separate from `settings.json`).

## Mock-only vs real

Real: theme switching, background on/off and dimming, three text sizes, slim title bar vs Windows frame, drag / double-click maximise, window buttons, edge resizing code, sidebar, Settings panel, saving the appearance file, About links.
Mock-only: every download, queue row, history row, monitor figure, the yt-dlp update toast and the other Settings pages. Nothing here talks to the engine yet.

## Harder in the real build

1. Windows 11 Mica / Acrylic: the frosted look here is painted by Qt from a generated picture. True blur of whatever is behind the window needs `DwmSetWindowAttribute` (backdrop type, dark mode flag) through `ctypes`, a transparent window, and a fallback for Windows 10 (plain dark tint, or the older `SetWindowCompositionAttribute` acrylic, which lags when dragging). It must be tested on the real PC.
2. Frameless edge resizing: `startSystemResize` / `startSystemMove` are used, which is the simplest route, but Windows snap layouts (hover over maximise), the drop shadow and rounded corners on Windows 11 are only fully right if the window handles `WM_NCHITTEST` natively. Needs checking on Windows.
3. Real thumbnails, live progress and queue wiring replace the sample data.
4. Keyboard focus rings, screen-reader names and high-contrast mode still need a pass.
