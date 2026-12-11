"""Generate res/raw/watchface.xml (run by build.sh / deploy.ps1; edit this, not the XML).

Layout: a minimal digital instrument dial. Four customizable corner complication
slots, each paired with a bezel progress arc when supplied with ranged or goal data,
surrounded by a 60-dot minute track with an accent seconds dot, stacked hours over
minutes, date at the top, and weekday at the bottom.
"""
import math
import struct
import sys
import zlib
from pathlib import Path

C = 225  # canvas center (450x450)
ROOT = Path(__file__).resolve().parent.parent
FONT_FAMILY = "dial_mono"

# Theme color tokens resolved at runtime from <ColorConfiguration id="themeColor">
ACCENT  = "[CONFIGURATION.themeColor.0]"
BASE    = "[CONFIGURATION.themeColor.1]"
TEXT    = "[CONFIGURATION.themeColor.2]"
OVERLAY = "[CONFIGURATION.themeColor.3]"
SUBTLE  = "[CONFIGURATION.themeColor.4]"
MUTED   = "[CONFIGURATION.themeColor.5]"
HL_HIGH = "[CONFIGURATION.themeColor.6]"
HL_MED  = "[CONFIGURATION.themeColor.7]"
SLOT1   = "[CONFIGURATION.themeColor.8]"
SLOT2   = "[CONFIGURATION.themeColor.9]"
SLOT3   = "[CONFIGURATION.themeColor.10]"
SLOT4   = "[CONFIGURATION.themeColor.11]"

# Full 12-slot color schemes:
# (id, string_res_name, "accent base text overlay subtle muted hl_high hl_med slot1 slot2 slot3 slot4")
THEMES = [
    ("0",  "theme_dusk",        "#ffc4a7e7 #ff000000 #ffe0def4 #ff26233a #ff908caa #ff6e6a86 #ff524f67 #ff403d52 #ffebbcba #ff9ccfd8 #ffeb6f92 #fff6c177"),
    ("1",  "theme_moonlight",   "#ffc4a7e7 #ff000000 #ffe0def4 #ff393552 #ff908caa #ff6e6a86 #ff56526e #ff44415a #ffea9a97 #ff9ccfd8 #ffeb6f92 #fff6c177"),
    ("2",  "theme_daylight",    "#ff907aa9 #fffaf4ed #ff575279 #ffdfdad9 #ff797593 #ff9893a5 #ffcecacd #ffdfdad9 #ffd7827e #ff56949f #ffb4637a #ffea9d34"),
    ("3",  "theme_oled_black",  "#ffc4a7e7 #ff000000 #ffffffff #ff1f1f29 #ff9a96b0 #ff6b6780 #ff4c495e #ff333140 #ffebbcba #ff9ccfd8 #ffeb6f92 #fff6c177"),
    ("4",  "theme_nord",        "#ff88c0d0 #ff000000 #ffeceff4 #ff3b4252 #ffd8dee9 #ff616e88 #ff4c566a #ff434c5e #ffa3be8c #ff81a1c1 #ffbf616a #ffebcb8b"),
    ("5",  "theme_gruvbox",     "#fffe8019 #ff000000 #ffebdbb2 #ff3c3836 #ffbdae93 #ff928374 #ff665c54 #ff504945 #ffb8bb26 #ff83a598 #fffb4934 #fffabd2f"),
    ("6",  "theme_tokyo_night", "#ff7aa2f7 #ff000000 #ffc0caf5 #ff292e42 #ff9aa5ce #ff565f89 #ff414868 #ff32374f #ff9ece6a #ff7dcfff #fff7768e #ffe0af68"),
    ("7",  "theme_dracula",     "#ffbd93f9 #ff000000 #fff8f8f2 #ff44475a #ffbfc7e0 #ff6272a4 #ff52566e #ff3e4154 #ff50fa7b #ff8be9fd #ffff5555 #ffffb86c"),
    ("8",  "theme_monochrome",  "#ffa1a1aa #ff000000 #fffafafa #ff27272a #ffa1a1aa #ff71717a #ff52525b #ff3f3f46 #ffe4e4e7 #ffd4d4d8 #ffd4d4d8 #fff4f4f5"),
    ("9",  "theme_catppuccin",  "#ffcba6f7 #ff000000 #ffcdd6f4 #ff313244 #ffa6adc8 #ff6c7086 #ff585b70 #ff45475a #fffab387 #ff89dceb #fff38ba8 #fff9e2af"),
    ("10", "theme_solarized",   "#ff2aa198 #ff000000 #ffeee8d5 #ff073642 #ff93a1a1 #ff657b83 #ff586e75 #ff0d424f #ff859900 #ff268bd2 #ffd33682 #ffb58900"),
    ("11", "theme_everforest",  "#ffa7c080 #ff000000 #ffd3c6aa #ff374145 #ff9da9a0 #ff7a8478 #ff56635f #ff414b50 #ffe69875 #ff83c092 #ffe67e80 #ffdbbc7f"),
    ("12", "theme_kanagawa",    "#ff7e9cd8 #ff000000 #ffdcd7ba #ff363646 #ff9cabca #ff727169 #ff54546d #ff3c3c4f #ff98bb6c #ff7fb4ca #ffe46876 #ffe6c384"),
    ("13", "theme_cyberpunk",   "#ffff2a85 #ff000000 #fff0f4ff #ff1d2038 #ff8b94c7 #ff586194 #ff3d4470 #ff282d4d #ff39ff14 #ff00f0ff #ffff2a85 #fffcee09"),
]

# Gauges: 58 degree arcs; 40 degree gaps at 12 and 6 (6 clears the status pill), 24 at 3 and 9
# (0 = 12 o'clock, clockwise)
RING_D, RING_W, SPAN = 426, 7, 58
DOT_R = 194  # minute track radius

SUPPORTED_TYPES = "RANGED_VALUE GOAL_PROGRESS SHORT_TEXT MONOCHROMATIC_IMAGE SMALL_IMAGE EMPTY"

# (slot_id, name, display_name, sx, sy, sw, sh, col_x, icon_on_top, anchor, grow_cw, color, default_provider, default_type)
SLOTS = [
    (1, "top_left",     "comp_top_left",     8,   18,  152, 174, 32, True,  340, False, SLOT1, "WATCH_BATTERY",  "RANGED_VALUE"),
    (2, "top_right",    "comp_top_right",    290, 18,  152, 174, 0,  True,  20,  True,  SLOT2, "STEP_COUNT",     "GOAL_PROGRESS"),
    (3, "bottom_left",  "comp_bottom_left",  8,   244, 152, 188, 32, False, 200, True,  SLOT3, "HEART_RATE",     "SHORT_TEXT"),
    (4, "bottom_right", "comp_bottom_right", 290, 244, 152, 188, 0,  False, 160, False, SLOT4, "SUNRISE_SUNSET", "SHORT_TEXT"),
]

out = []
w = out.append


def write_second_dot_png(path):
    """Write a 12x200 RGBA PNG for the native SecondHand dot (radius 4.5 at top center)."""
    w_img, h_img = 12, 200
    rows = []
    for y in range(h_img):
        row = bytearray([0])  # filter type 0
        for x in range(w_img):
            d = math.hypot(x + 0.5 - 6.0, y + 0.5 - 6.0)
            alpha = round(max(0.0, min(1.0, 4.5 + 0.5 - d)) * 255)
            row.extend((255, 255, 255, alpha) if alpha else (0, 0, 0, 0))
        rows.append(bytes(row))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w_img, h_img, 8, 6, 0, 0, 0)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(b"".join(rows), 9))
        + chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_bytes() != png:
        path.write_bytes(png)


def interactive_only(indent_n):
    return f'{" " * indent_n}<Variant mode="AMBIENT" target="alpha" value="0" />'


def slot_progress_arc(sx, sy, sw, sh, color, fraction, anchor, grow_cw):
    """Bezel track + progress arc inside a slot-bounded PartDraw."""
    start, end = (anchor, anchor + SPAN) if grow_cw else (anchor - SPAN, anchor)
    if grow_cw:
        transform = f'<Transform target="endAngle" value="{anchor} + {SPAN} * {fraction}" />'
    else:
        transform = f'<Transform target="startAngle" value="{anchor} - {SPAN} * {fraction}" />'
    cx, cy = C - sx, C - sy
    return f"""                <PartDraw x="0" y="0" width="{sw}" height="{sh}">
                    <Variant mode="AMBIENT" target="alpha" value="0" />
                    <Arc centerX="{cx}" centerY="{cy}" width="{RING_D}" height="{RING_D}" startAngle="{start}" endAngle="{end}">
                        <Stroke color="{OVERLAY}" thickness="{RING_W}" cap="ROUND" />
                    </Arc>
                    <Arc centerX="{cx}" centerY="{cy}" width="{RING_D}" height="{RING_D}" startAngle="{anchor}" endAngle="{anchor}">
                        {transform}
                        <Stroke color="{color}" thickness="{RING_W}" cap="ROUND" />
                    </Arc>
                </PartDraw>
"""


def text(x, y, width, height, size, color, body, ambient_alpha=None, ellipsis=False, launch=None, indent_n=8):
    pad = " " * indent_n
    variant = f'\n{pad}    <Variant mode="AMBIENT" target="alpha" value="{ambient_alpha}" />' if ambient_alpha is not None else ""
    ell = ' ellipsis="true"' if ellipsis else ""
    launch_tag = f'\n{pad}    <Launch target="{launch}" />' if launch else ""
    return f"""{pad}<PartText x="{x}" y="{y}" width="{width}" height="{height}">{variant}
{pad}    <Text align="CENTER"{ell}>
{pad}        <Font family="{FONT_FAMILY}" size="{size}" color="{color}">{body}</Font>
{pad}    </Text>{launch_tag}
{pad}</PartText>
"""


def tmpl(fmt, expr):
    return f'<Template>{fmt}<Parameter expression="{expr}" /></Template>'


def slot_icon_and_value(col_x, icon_on_top, color, slot_id):
    """Icon (or title fallback) plus value text inside a ComplicationSlot."""
    if icon_on_top:
        icon_y, title_y, val_y = 96, 95, 125
    else:
        val_y, icon_y, title_y = 3, 50, 49
    has_img = f"hasImg{slot_id}"
    return f"""                <Condition>
                    <Expressions>
                        <Expression name="{has_img}"><![CDATA[[COMPLICATION.MONOCHROMATIC_IMAGE] != null && [COMPLICATION.MONOCHROMATIC_IMAGE] != ""]]></Expression>
                    </Expressions>
                    <Compare expression="{has_img}">
                        <PartImage x="{col_x + 46}" y="{icon_y}" width="28" height="28" tintColor="{color}">
                            <Variant mode="AMBIENT" target="alpha" value="0" />
                            <Image resource="[COMPLICATION.MONOCHROMATIC_IMAGE]" />
                        </PartImage>
                    </Compare>
                    <Default>
{text(col_x, title_y, 120, 30, 20, color, tmpl("%s", "[COMPLICATION.TITLE]"), ambient_alpha=0, ellipsis=True, indent_n=24).rstrip()}
                    </Default>
                </Condition>
{text(col_x, val_y, 120, 46, 32, color, tmpl("%s", "[COMPLICATION.TEXT]"), ambient_alpha=90, ellipsis=True, indent_n=16).rstrip()}
"""


def complication_slot(spec):
    slot_id, name, display_name, sx, sy, sw, sh, col_x, icon_on_top, anchor, grow_cw, color, default_provider, default_type = spec
    ranged_frac = "clamp(([COMPLICATION.RANGED_VALUE_VALUE] - [COMPLICATION.RANGED_VALUE_MIN]) * 1.0 / (([COMPLICATION.RANGED_VALUE_MAX] - [COMPLICATION.RANGED_VALUE_MIN]) > 0 ? ([COMPLICATION.RANGED_VALUE_MAX] - [COMPLICATION.RANGED_VALUE_MIN]) : 1.0), 0, 1)"
    goal_frac = "clamp(([COMPLICATION.GOAL_PROGRESS_VALUE] * 1.0) / ([COMPLICATION.GOAL_PROGRESS_TARGET_VALUE] > 0 ? [COMPLICATION.GOAL_PROGRESS_TARGET_VALUE] : 1.0), 0, 1)"
    body = slot_icon_and_value(col_x, icon_on_top, color, slot_id)
    img_y = 116 if icon_on_top else 24

    return f"""        <ComplicationSlot slotId="{slot_id}" name="{name}" displayName="{display_name}" x="{sx}" y="{sy}" width="{sw}" height="{sh}" supportedTypes="{SUPPORTED_TYPES}" isCustomizable="TRUE">
            <BoundingBox x="0" y="0" width="{sw}" height="{sh}" />
            <DefaultProviderPolicy defaultSystemProvider="{default_provider}" defaultSystemProviderType="{default_type}" />
            <Complication type="RANGED_VALUE">
{slot_progress_arc(sx, sy, sw, sh, color, ranged_frac, anchor, grow_cw).rstrip()}
{body.rstrip()}
            </Complication>
            <Complication type="GOAL_PROGRESS">
{slot_progress_arc(sx, sy, sw, sh, color, goal_frac, anchor, grow_cw).rstrip()}
{body.rstrip()}
            </Complication>
            <Complication type="SHORT_TEXT">
{body.rstrip()}
            </Complication>
            <Complication type="MONOCHROMATIC_IMAGE">
                <PartImage x="{col_x + 39}" y="{img_y}" width="42" height="42" tintColor="{color}">
                    <Variant mode="AMBIENT" target="alpha" value="90" />
                    <Image resource="[COMPLICATION.MONOCHROMATIC_IMAGE]" />
                </PartImage>
            </Complication>
            <Complication type="SMALL_IMAGE">
                <PartImage x="{col_x + 39}" y="{img_y}" width="42" height="42">
                    <Variant mode="AMBIENT" target="alpha" value="0" />
                    <Image resource="[COMPLICATION.SMALL_IMAGE]" />
                </PartImage>
            </Complication>
            <Complication type="EMPTY" />
        </ComplicationSlot>
"""


# TIME_Y places the digits a few px above the dial center, where the eye reads center.
TIME_Y = 15

color_options = "\n".join(
    f'            <ColorOption id="{opt_id}" displayName="{res_name}" colors="{colors}" />'
    for opt_id, res_name, colors in THEMES
)

w(f"""<?xml version="1.0" encoding="utf-8"?>
<!-- Generated by extras/gen_face.py; edit that, not this. -->
<WatchFace width="450" height="450">
    <Metadata key="CLOCK_TYPE" value="DIGITAL" />
    <Metadata key="PREVIEW_TIME" value="10:08:32" />

    <UserConfigurations>
        <ColorConfiguration id="themeColor" displayName="theme_color_title" defaultValue="0">
{color_options}
        </ColorConfiguration>
        <BooleanConfiguration id="showSeconds" displayName="config_show_seconds" defaultValue="FALSE" />
        <BooleanConfiguration id="minimalAod" displayName="config_minimal_aod" defaultValue="TRUE" />
    </UserConfigurations>

    <Scene backgroundColor="#ff000000">
        <!-- Configurable base fill (pure #ff000000 for dark themes, dropped in ambient so AOD stays black) -->
        <PartDraw x="0" y="0" width="450" height="450">
{interactive_only(12)}
            <Rectangle x="0" y="0" width="450" height="450">
                <Fill color="{BASE}" />
            </Rectangle>
        </PartDraw>
""")

# Cardinal ticks in the gauge gaps (6 o'clock left clear for the status pill)
ticks = []
for deg in (0, 90, 270):
    a = math.radians(deg)
    r0, r1 = RING_D / 2 - 8, RING_D / 2 + 8
    x0, y0 = C + r0 * math.sin(a), C - r0 * math.cos(a)
    x1, y1 = C + r1 * math.sin(a), C - r1 * math.cos(a)
    ticks.append(f'            <Line startX="{x0:.1f}" startY="{y0:.1f}" endX="{x1:.1f}" endY="{y1:.1f}">\n'
                 f'                <Stroke color="{MUTED}" thickness="3" cap="ROUND" />\n            </Line>')

# Minute track: 60 dots, hour positions a touch larger and brighter
dots = []
for i in range(60):
    a = math.radians(i * 6)
    r = 2.6 if i % 5 == 0 else 1.6
    color = HL_HIGH if i % 5 == 0 else HL_MED
    x, y = C + DOT_R * math.sin(a), C - DOT_R * math.cos(a)
    dots.append(f'            <Ellipse x="{x - r:.1f}" y="{y - r:.1f}" width="{2 * r:.1f}" height="{2 * r:.1f}"><Fill color="{color}" /></Ellipse>')

w(f"""
        <PartDraw x="0" y="0" width="450" height="450">
{interactive_only(12)}
{chr(10).join(ticks)}
{chr(10).join(dots)}
        </PartDraw>

        <!-- Optional seconds dot: native ticking SecondHand (off by default to prevent 1 Hz wakeups) -->
        <BooleanConfiguration id="showSeconds">
            <BooleanOption id="TRUE">
                <AnalogClock x="0" y="0" width="450" height="450">
                    <Variant mode="AMBIENT" target="alpha" value="0" />
                    <SecondHand resource="second_dot" x="219" y="25" width="12" height="200" pivotX="0.5" pivotY="1.0" tintColor="{ACCENT}">
                        <Tick />
                        <Variant mode="AMBIENT" target="alpha" value="0" />
                    </SecondHand>
                </AnalogClock>
            </BooleanOption>
            <BooleanOption id="FALSE" />
        </BooleanConfiguration>

        <!-- Hours over minutes -->
        <DigitalClock x="0" y="{58 + TIME_Y}" width="450" height="298">
            <Variant mode="AMBIENT" target="alpha" value="115" />
            <TimeText x="0" y="0" width="450" height="160" format="hh" hourFormat="SYNC_TO_DEVICE" align="CENTER">
                <Font family="{FONT_FAMILY}" size="156" color="{TEXT}" />
            </TimeText>
            <TimeText x="0" y="138" width="450" height="160" format="mm" align="CENTER">
                <Font family="{FONT_FAMILY}" size="156" color="{ACCENT}" />
            </TimeText>
        </DigitalClock>

        <!-- Four customizable corner complications -->
""")
for spec in SLOTS:
    w(complication_slot(spec))

w("\n        <!-- Date and weekday, optionally hidden in AOD for minimal OPR -->\n")
w('        <BooleanConfiguration id="minimalAod">\n')
for opt_id, aod_alpha in (("TRUE", 0), ("FALSE", 95)):
    w(f'            <BooleanOption id="{opt_id}">\n')
    w(text(160, 46, 130, 32, 24, SUBTLE,
           '<Template>%s %s<Parameter expression="[MONTH_S]" /><Parameter expression="[DAY]" /></Template>',
           ambient_alpha=aod_alpha, ellipsis=True, launch="CALENDAR", indent_n=16))
    w(text(120, 354, 210, 40, 30, SUBTLE, tmpl("%s", "[DAY_OF_WEEK_F]"),
           ambient_alpha=aod_alpha, ellipsis=True, launch="CALENDAR", indent_n=16))
    w('            </BooleanOption>\n')
w('        </BooleanConfiguration>\n')
w("""    </Scene>
</WatchFace>
""")

write_second_dot_png(ROOT / "res" / "drawable" / "second_dot.png")
out_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "res" / "raw" / "watchface.xml"
with open(out_path, "w", encoding="utf-8", newline="\n") as f:
    f.write("".join(out))
