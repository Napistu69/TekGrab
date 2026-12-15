# Glass kit (how another TekTribe tool reuses TekGrab's look)

TekGrab's look lives in one folder, `src/tekgrab/gui/theme/`. Nothing in it knows about TekGrab, so Text Viewer,
Ledger, Oracle Viewer and the audio converter can use the same files. It is not a separate package yet: for now,
copy the folder into the other tool (for example `text_viewer/gui/theme/`) and keep the copies in step.

## What is in it

| File | What it does |
|---|---|
| `palette.py` | The 8 themes (Ember is the default, then Jungle; Charcoal Glass is marked `*` as outside the Colour Doctrine) and `Appearance`, the saved look choices (theme, picture, dimming, font, size, UI scale, window frame, Mica, 4 custom colours). No Qt. |
| `colour.py`, `custom.py` | Colour maths, the contrast guard and doctrine warnings, and building a theme from custom colours. No Qt. |
| `manager.py` | `install(settings_dir)` loads `<settings_dir>/appearance.json` and applies the look. `manager()` gives the current theme and fonts. |
| `qss.py`, `fonts.py`, `icons.py` | Style sheet, Segoe UI / mono font choice, line icons drawn in code. |
| `background.py` | The gradient picture behind the glass and its frosted copy (rendered at full screen resolution, so 4K stays sharp). |
| `widgets.py` | Glass panels, buttons, segmented controls, switches, nav buttons, title bar, logo mark, picture tile. |
| `layout.py` | Scrolling centred page, page header, divider, `px()` for sizes that follow the font size. |
| `settings_kit.py` | The settings overlay, setting rows, and the built-in **Appearance** page (themes, fonts, colours with picker and live preview). |
| `shell.py` | `GlassShell`, the main window: slim title bar or normal Windows frame, sidebar, pages, settings overlay, toast, in-window message box, edge resizing. |
| `brand.py` | `SplitTitle` (two-colour title, TekDex style) and `AppLogo` (shows the app's own icon image). |
| `mica.py` | Optional Windows 11 Mica. Off by default, Windows 11 only; anything else keeps the painted glass. |

## Using it in a tool

```python
from PySide6.QtWidgets import QApplication
from mytool.gui.theme.manager import install
from mytool.gui.theme.shell import GlassShell, NavItem, SETTINGS
from mytool.gui.theme.settings_kit import APPEARANCE, Section, SettingRow, section
from mytool.gui.theme.widgets import ToggleSwitch, label

class MyWindow(GlassShell):
    def __init__(self, settings):
        super().__init__("Text Viewer", "1.2.0", glyph="grid", start_page="home", defer_build=True)
        self.settings = settings            # app state lives here, never only in widgets
        self.build()

    def nav_items(self):                    # sidebar entries; each page is built by a function
        return [NavItem("home", "grid", "Home", lambda: HomePage(self)),
                NavItem(SETTINGS, "settings", "Settings", None, bottom=True),
                NavItem("about", "info", "About", lambda: AboutPage(self), bottom=True)]

    def settings_sections(self):            # your sections; build=None for Appearance = the shared page
        return [Section("general", "General", "sliders", self.general_section),
                Section(APPEARANCE, "Appearance", "palette")]

    def general_section(self):
        return section("General", [SettingRow("Wrap long lines", "", ToggleSwitch(self.settings.wrap))])

app = QApplication([])
install(my_settings_folder)                 # each tool keeps its own appearance.json
win = MyWindow(settings); win.show(); app.exec()
```

Rules that keep it working:

* **Rebuilds.** Changing the theme, font size or UI scale rebuilds every widget. Keep state in the window object
  and redraw pages from it (`on_built()` runs after each rebuild).
* **Optional hooks:** `sidebar_groups()` (quick actions such as presets), `sidebar_footer()`, `badge(key)` (count
  next to a nav entry), `preview_text()` (words on the Appearance live preview).
* **Messages and toasts:** `show_message(title, body, [(text, variant, callback)])` instead of QMessageBox, and
  `show_toast(...)` for small corner notes. Show a toast only for something the user asked about.
* **Colours:** use the theme tokens (`manager().theme.accent`, `.text`, ...), never fixed hex values, so custom
  colours and the doctrine checks apply.
* **No app imports inside `theme/`.** A test (`test_glass_kit_has_no_app_imports`) enforces it in TekGrab.

## Two-colour title and app logo (`brand.py`)

TekDex draws its wordmark with a hard colour break: **Tek** in cyan `#00d4ff`, **Dex** in emerald `#00ff88`, one word,
no extra gap (its brand export script). The glass kit copies that idea with theme colours instead of fixed ones:
the first part uses the theme's **accent** colour and the second part its **button (action)** colour, so the title
follows the chosen theme and any custom colours.

```python
from mytool.gui.theme.brand import SplitTitle, AppLogo

title = SplitTitle.from_name("TekGrab")          # "Tek" accent + "Grab" action
title = SplitTitle("Tek", "Dex", first_role="text", second_role="accent")   # pick other roles

class MyWindow(GlassShell):
    def __init__(self):
        super().__init__("TekGrab", "0.1.0", defer_build=True,
                         logo_path=my_icon_path,      # the app's .ico/.png, shown in the slim title bar
                         split_prefix="Tek")          # title bar text in two colours after "Tek"
```

`GlassShell(..., logo_path=..., split_prefix=...)` passes both to the slim title bar and sets the window / taskbar icon.
Without `logo_path` the drawn placeholder mark is used. On Windows, call
`SetCurrentProcessExplicitAppUserModelID("TekTribe.<Tool>")` before creating the window so the taskbar uses the
tool's own icon (TekGrab does this in `gui/app.py`).
