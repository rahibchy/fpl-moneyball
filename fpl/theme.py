"""Colour tokens for the whole app, by role (docs/design-principles.md, section 2). One colour, one meaning.

Light Premier League theme: a near-white page, white cards, PL purple ink and a purple header band.
Green means in your favour and red against you. Each comes in three strengths, because the bright
FPL green that works as a fill is far too pale for text or thin marks on white:
  *_FILL  solid fills (chips, badges) with ON_FILL or ON_BRAND text on top
  *_MARK  dots and bars in charts (at least 3:1 against white)
  *_TEXT  small text (at least 4.5:1 against the page and cards)
  *_TINT  pale backgrounds behind *_TEXT
Contrast ratios and colour-blind checks are in the design doc.
"""

# Surfaces
PAGE = "#f5f2f6"      # page background: FPL's lightest purple-grey
SURFACE = "#ffffff"   # cards, charts, tables
RAISED = "#f3eef4"    # hover, subtle panels, photo wells
BORDER = "#e4dce6"    # hairlines and card edges
OUTLINE = "#9a879d"   # stronger edges, context marks in charts (3.3:1 on white)

# Ink
TEXT1 = "#37003c"     # PL purple: names, numbers, headings (17.1:1 on white)
TEXT2 = "#523b56"     # body text (9.9:1)
TEXT3 = "#6d5a70"     # captions, axis labels (6.3:1 on white, 5.7:1 on the page)

# Brand
BRAND = "#37003c"     # header band, primary buttons, captain armband
BRAND_DEEP = "#28002b"
ON_BRAND = "#ffffff"
ON_BRAND_MUTED = "#e6d9e8"  # secondary text on the band (12.6:1)
ACCENT = ("#05f0ff", "#00ff87")  # FPL's cyan-to-green rule, decoration only (never data)
FOCUS = "#963cff"     # keyboard focus ring (FPL lilac)
ON_FILL = "#37003c"   # text on bright fills (green, amber)

# Meaning
GOOD_FILL, GOOD_MARK, GOOD_TEXT, GOOD_TINT = "#00ff87", "#009b55", "#007a3d", "#dcfbe9"
BAD_FILL, BAD_MARK, BAD_TEXT, BAD_TINT = "#e0202f", "#e0202f", "#c8102e", "#fde4e6"
DOUBT_FILL, DOUBT_TEXT = "#ffab1b", "#8a5200"
REFERENCE = "#0b7fa6"  # "what the price predicts" and league averages (4.6:1 on white)

# Table cells can't have borders, so difficulty in the All players table is a fill, with the digit printed too.
# Weakest pair: 2 vs 4 under deuteranopia, ΔE00 10.2
DIFFICULTY_CELL = {1: (GOOD_FILL, ON_FILL), 2: ("#b8f5d2", ON_FILL), 4: ("#ff9aa4", ON_FILL), 5: (BAD_FILL, ON_BRAND)}

# Three player colours for Compare: blue, gold, plum. They avoid green and red (better and worse).
# Validated all-pairs on white (dataviz validate_palette.js, light mode): worst colour-blind ΔE 12.2
# (deutan), normal vision 20.0, all above 3:1 against white
COMPARE = ("#1f6fd6", "#b8860b", "#7a2e8e")

# Finishing chart: two neutral tones, because scoring above or below xG is neither good nor bad
ABOVE, BELOW = "#37003c", "#9a879d"

FONT = "Barlow, Inter, system-ui, sans-serif"
SHADOW = "rgba(55, 0, 60, 0.16)"
