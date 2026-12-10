"""TekGrab glass theme: colours, style sheet, procedural backdrop, icons and the widgets that use them."""
from .manager import ThemeManager, css_color, manager, set_manager
from .palette import CHARCOAL_GLASS, FONT_SIZES, TEAL_GLASS, THEMES, Appearance, Theme

__all__ = ["Appearance", "CHARCOAL_GLASS", "FONT_SIZES", "TEAL_GLASS", "THEMES", "Theme", "ThemeManager", "css_color",
           "manager", "set_manager"]
