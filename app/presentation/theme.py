"""Central design tokens for the 'premium_consulting' theme. Change colours/fonts here only."""

from __future__ import annotations

from dataclasses import dataclass

from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt


def rgb(hex_str: str) -> RGBColor:
    return RGBColor.from_string(hex_str.lstrip("#"))


@dataclass(frozen=True)
class Palette:
    ink: RGBColor = rgb("#12263A")          # titles and key text
    navy: RGBColor = rgb("#12304A")         # cover, section accents
    blue: RGBColor = rgb("#2463A6")         # primary data series
    blue_light: RGBColor = rgb("#A9C3E0")   # de-emphasised primary series (non-selected periods)
    blue_pale: RGBColor = rgb("#DCE7F3")    # incomplete-period bars
    teal: RGBColor = rgb("#168A8A")         # secondary data series
    background: RGBColor = rgb("#F5F7FA")   # pale cards / zones
    white: RGBColor = rgb("#FFFFFF")
    grey: RGBColor = rgb("#667085")         # supporting labels
    grey_dark: RGBColor = rgb("#344054")    # body text
    border: RGBColor = rgb("#D9E0E8")       # dividers and card borders
    amber: RGBColor = rgb("#D99020")        # caution / caveat only
    amber_pale: RGBColor = rgb("#FBF3E4")   # caveat box fill
    red: RGBColor = rgb("#B54745")          # verified operational issue only
    green: RGBColor = rgb("#2E7D5B")        # upload green only
    yellow: RGBColor = rgb("#D9B020")       # upload yellow only
    cover_accent: RGBColor = rgb("#1C4466")  # geometric accents on navy


@dataclass(frozen=True)
class Typography:
    font: str = "Calibri"     # widely installed Office font; swap to "Aptos" where available
    title: Pt = Pt(26)
    subtitle: Pt = Pt(13)
    body: Pt = Pt(12)
    small: Pt = Pt(10.5)
    caption: Pt = Pt(9.5)
    footer: Pt = Pt(9)
    kpi_value: Pt = Pt(36)
    kpi_label: Pt = Pt(10.5)


@dataclass(frozen=True)
class Grid:
    """16:9 canvas (13.333 x 7.5 in) and the shared layout grid."""

    width: int = Inches(13.333)
    height: int = Inches(7.5)
    margin_x: int = Inches(0.6)
    title_top: int = Inches(0.42)
    title_height: int = Inches(0.62)
    subtitle_top: int = Inches(1.02)
    subtitle_height: int = Inches(0.36)
    content_top: int = Inches(1.6)
    content_bottom: int = Inches(6.72)   # caveats sit above this line
    footer_rule: int = Inches(6.95)
    footer_top: int = Inches(7.0)
    footer_height: int = Inches(0.3)
    gutter: int = Inches(0.25)

    @property
    def content_width(self) -> int:
        return self.width - 2 * self.margin_x

    @property
    def right(self) -> int:
        return self.width - self.margin_x


@dataclass(frozen=True)
class Theme:
    name: str = "premium_consulting"
    palette: Palette = Palette()
    type: Typography = Typography()
    grid: Grid = Grid()


THEMES = {"premium_consulting": Theme()}


def get_theme(name: str) -> Theme:
    return THEMES[name]
