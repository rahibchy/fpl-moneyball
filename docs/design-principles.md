# FPL Moneyball: design principles for the redesign

> This is the working brief from the December 2026 redesign, kept as a record. The dated revision notes in section 2 replace the rules they mention, and the page layout has moved on since. For the app as it is now, see [features.md](features.md); the current colours are in [`fpl/theme.py`](../fpl/theme.py).

Brief for redesigning `app.py`, 4 December 2026. Each rule names the element it governs and its source (numbers in brackets refer to the list at the end). All contrast and colour-blind figures were computed by script; the FPL palette was read from the live site's CSS that day.

**The user's moment.** A manager on a phone, hours before the deadline, asking: *who do I bring in for my budget? Is my captain fit, with a soft fixture? Is the player I'm eyeing actually good value?* The first screen answers the first question; the other two are one tap away.

## 1. Perception and hierarchy

- **R1. One thing dominates per view.** Colour, size and motion are seen before reading starts [10, 13]. On a card, the value score wins by size (32 px against 13 px fixture chips); green is reserved for "in your favour", so it also tints easy fixtures but nothing decorative. Today the blue `#1 · FWD` eyebrows, blue markers and blue slider all compete equally.
- **R2. Show the decision number as position on a common scale.** Position is judged most accurately; area and shape worst [11, 12, 14]. Plot the value score against a shared zero line (R21). Drop marker size (xGI/90) and shape (position) from the chart.
- **R3. Group by proximity and enclosure, not decoration.** Close or boxed items read as one unit [19]: one card = one player; one strip = his next five fixtures. Remove the 48 px background grid: it draws meaningless regions and carries no data [24].
- **R4. Headings state the finding.** Readers scan headings and skip between them [15]; labels are how they judge what is worth reading [18]. "Market map / Price vs expected goal involvement" becomes a generated sentence: "Barry: 5.3 more xGI than a £5.7m forward usually produces". "Top value picks" becomes "Best xGI for the money · MID, FWD · £5.0–12.0m".
- **R5. Good defaults, not fewer choices.** A meta-analysis of 50 experiments found an average choice-overload effect of about zero [21], so keep the filters but make the first-open state useful: MID+FWD, full price range, ≥450 minutes.
- **R6. Thumb-sized targets.** WCAG 2.2 minimum is 24×24 CSS px [7]; Apple says 44 pt, Material 48 dp [9]. The position control, filter button and each card (one tap target) get ≥44 px. Fixture chips are not interactive.
- **R7. At most four numbers per card.** Working memory holds about four chunks [22]: value score, price, xGI/90, ownership.
- **R8. Detail one tap away.** Progressive disclosure keeps the first screen simple [16]: injury news, xG/xA split, penalty order and the full table sit in the card detail or an `st.expander`, never repeated on the first screen.
- **R9. Recognition over recall.** [17] Faces, club badges, FPL's three-letter team codes and FDR digits printed in chips: no legend needed to read a card.
- **R10. Follow FPL's conventions** (consistency and standards [17]): FDR 1 = easy, 5 = hard [34], "75%" chance of playing, amber doubt flag [1].

## 2. Colour

> **Revision, 4 December 2026 (review fixes): fewer false verdicts.** A fresh review found colour saying more than the numbers do. (1) **Value below the price line is no longer red.** A straight line always puts the best premium players below it (Haaland showed −3.5 in red), and they are often the right buy; green now marks only a clear lead (≥ +0.5), and anything below the line is caption grey. (2) **Compare colours a row only when the gap matters:** each row has a smallest real difference (180 minutes, 1 expected point over five gameweeks, 0.3 for one gameweek, £0.3m, 5 season points, 0.05 xG or xA per 90), so 1,048 against 1,080 minutes stays plain. (3) **One fixture chip language:** difficulty 3 gets a hairline box in the border colour, so it no longer looks like unstyled text next to the tinted 2s and 4s. (4) **Club badges** come from the Premier League's standard set: the dark-theme set drew Spurs, Liverpool and Forest white on white. (5) On phones the tabs wrap to two rows instead of hiding off the right edge, and My team puts the captain and line-up advice above the pitch.

> **Revision, 4 December 2026 (later): light Premier League theme.** The all-dark purple read as gloomy, so the page is now light, the way premierleague.com and FPL are: a near-white page `#f5f2f6`, white cards, PL purple `#37003c` for text and anything you can tap, and one purple header band with FPL's cyan-to-green rule under it (decoration only). All tokens now live in `fpl/theme.py`, by role. Meanings are unchanged, but each colour comes in strengths, because the bright FPL green that works as a fill is far too pale on white (1.3:1): green fill `#00ff87` with purple text (12.8:1), green marks `#009b55` (3.6:1), green text `#007a3d` (5.5:1 on white, 4.9:1 on the page); red fill and marks `#e0202f` (4.8:1), red text `#c8102e` (5.9:1); amber fill `#ffab1b`, amber text `#8a5200`. Neutral ink `#523b56` (9.9:1) and captions `#6d5a70` (6.3:1). Pale tints behind coloured text (`#dcfbe9`, `#fde4e6`) keep it at 4.9:1. Under deuteranopia green and red fills are ΔE00 25.3 apart, green and red text 9.0 (always with a sign, arrow or digit). Table difficulty cells: `#00ff87` / `#b8f5d2` / none / `#ff9aa4` / `#e0202f`, weakest pair 2 vs 4 under deuteranopia ΔE00 10.2 (was 9.6), digit printed. Compare player colours are re-validated for white: blue `#1f6fd6`, gold `#b8860b`, plum `#7a2e8e` (validator, light mode, all pairs: worst colour-blind ΔE 12.2, normal 20.0, all ≥3:1). The reference line is teal `#0b7fa6` (4.6:1), since cyan vanishes on white. **The finishing chart no longer uses green and red**: scoring above your xG can be skill or luck, so it isn't a verdict. Its bars are purple (more goals than chances) and grey-purple `#9a879d` (fewer), with the two sides labelled in words. Method text moved behind ? icons (Streamlit's own `help=`, which works on tap as well as hover); what changes a decision (private moves, selling prices, injury news) stays on the page. The dark values in the tables below are kept for the record.

> **Revision, 4 December 2026: "against you" is now red, not magenta.** Users read the magenta `#ff2882` as a brand colour rather than as "bad", so the green/magenta pairing wasn't intuitive. The unfavourable colour is now red `#ff3b3b` (fills, borders) with `#ff6b6b` for small text. Red against the bright green still separates for colour-blind users because the two differ in lightness as well as hue: ΔE00 18.3 under deuteranopia (magenta was 20.9) and 20.5 on the dataviz validator's OKLab scale. Red text is also further from neutral text (27.6, was 6.9). Shape and printed digits (R13) still carry every fixture chip. The tables below have been updated. The paragraph under this note keeps the original magenta reasoning for the record.

Live FPL tokens [1]: purple `#37003c`, green `#00ff87`, cyan `#05f0ff`, lilac `#953bff`, and a purple neutral ramp `#faf9fa`…`#1e0021`. The often-cited `#00ff85`/`#04f5ff` are near-identical older values. **FPL has no magenta token**: `#ff2882` appears only in gradients, and the older `#e90052` measures **4.26:1** on the background (fails text contrast), so use `#ff2882` (5.46:1). FPL's dark theme uses **white for interactive controls and lilac for focus**; this brief follows it.

- **R11. One colour, one meaning,** stated once in the method note: green = in your favour, red = against you, amber = doubt, cyan = the price line, lilac = focus, white fill = interactive/selected (white *text* is just content). No team colours (20 clubs = 20 extra hues). Value scores are green when clearly above the price line and caption grey below it (see the review-fixes note above), and always signed. The Compare table follows the FIFA convention: on each row the best value is green with ▲ and the worst red with ▼; the arrow means the colour is never the only cue. Player identity colours in Compare (blue `#2f7de1`, gold `#d6a300`, violet `#c89cff`) avoid green and red so they never read as better or worse (validator: worst colour-blind ΔE 13.3, normal vision 21.7).
- **R12. Theme `primaryColor` is white, not green.** It tints every slider, chip, toggle and primary button [31]; green would make "selected filter" look like "good value". Check slider thumbs, segmented-control selection and primary-button text with white as primary, and override with CSS where they fail.
- **R13. Never colour alone** [5]: signed values (+5.3, −0.4), digits in FDR chips, "75%" or "Out" on flags.
- **R14. Luminance for text, hue for categories** [13]; grey for context, brightness for the highlight [25, 33]. `#87668a` is for borders and context dots, never text. Any continuous scale (e.g. an xGI/90 column) uses cividis, which reads the same with red–green CVD [28]; diverging scales keep a neutral middle and two hues [25, 29].
- **R15. Visible focus.** A global `:focus-visible` rule (custom cards and Streamlit widgets alike, so lilac is the only focus colour): 2 px `#b47aff` outline with 2 px offset, so the ring sits on the background (≥5.84:1), meeting 2.4.7 and the AAA 2.4.13 test [6]. Nothing sticky may cover it (2.4.11).

### Token set (contrast per WCAG 1.4.3 / 1.4.11 [3, 4])

| Token | Hex | Role (one meaning) | vs bg `#1e0021` | vs raised `#37003c` |
|---|---|---|---|---|
| bg | `#1e0021` | Page (FPL mono-p120) | – | 1.14 |
| surface | `#28002b` | Chart panel, table (p110) | 1.04 | – |
| raised | `#37003c` | Cards, popover (p100) | 1.14 | – |
| border | `#541e5d` | Hairlines and gridlines only (decorative) | 1.60 | 1.40 |
| outline | `#87668a` | Control borders, context dots (not text) | 3.99 | 3.50 |
| text-1 | `#ffffff` | Names, primary numbers | 19.50 | 17.11 |
| text-2 | `#d7ccd8` | Meta text, labels | 12.55 | 11.01 |
| text-3 | `#af99b1` | Axis ticks, footnotes | 7.44 | 6.53 |
| interactive | `#ffffff` fill, `#37003c` text | Selected control, primary button | 19.50 | text on fill 17.11 |
| focus | `#b47aff` | Keyboard focus ring | 6.65 | 5.84 |
| favourable | `#00ff87` | Positive value score, easy fixture | 14.53 | 12.75 |
| unfavourable | `#ff3b3b` | Hard fixture, player out, worse in Compare (fills, borders, ≥18.5 px bold text) | 5.52 | 4.84 |
| unfavourable-text | `#ff6b6b` | The same meaning in small text | 7.03 | 6.16 |
| doubt | `#ffab1b` | Chance of playing 25–75% (FPL's 50% colour) | 10.30 | 9.04 |
| reference | `#05f0ff` | Zero line of the value chart ("what the price predicts") | 13.85 | 12.15 |

Text on coloured fills is `#1e0021`: 14.53 on green, 5.52 on red, 10.30 on amber. Surfaces are near-identical in luminance to the background (as on FPL), so cards get a 1 px `border` hairline plus spacing.

### Fixture difficulty (FDR) scale

*(Original reasoning, kept for the record: the scale now uses red, see the revision note at the top of this section.)* FPL's live scale [1] (`#375523`, `#01fc7a`, `#e7e7e7`, `#ff1b54`, `#80072d`) fails colour-blind users: under simulated deuteranopia [27] **FDR 1 and 5 become indistinguishable (ΔE00 3.2)**, and FDR 4's text drops to 3.05:1 under protanopia. The proposal uses green–magenta, the pair colour-universal-design guidance recommends instead of red–green [26]: hue gives direction, form gives strength (solid = extreme, outlined = mild, plain text = neutral), and the digit is always printed.

| FDR | Treatment | Fill (on raised) | Border | Text | Text contrast | Boundary vs raised | Ratings this season [2] |
|---|---|---|---|---|---|---|---|
| 1 | Solid green | `#00ff87` | – | `#1e0021` | 14.53 | 12.75 | 0 of 760 |
| 2 | Outlined green | `#2e2948` (16% green tint) | 2 px `#00ff87` | `#00ff87` | 10.25 | 12.75 | 209 |
| 3 | Plain text, no box | – | – | `#d7ccd8` | 11.01 | n/a | 323 |
| 4 | Outlined red | `#560f28` (25% tint) | 2 px `#ff3b3b` | `#ff6b6b` | 5.06 | 4.84 | 190 |
| 5 | Solid red | `#ff3b3b` | – | `#1e0021` | 5.52 | 4.84 | 38 |

On bg, surface and raised alike, chip text is ≥5.46:1 (solid FDR 5) and ≥6.51:1 on tinted chips; chip boundaries are ≥4.79:1. **Colour-blind check** (Machado 2009, severity 1.0; ΔE00 between the colours that identify each chip):

| Vision | Green vs red | Green vs neutral text | Neutral text vs FDR 4 text |
|---|---|---|---|
| Typical | 84.6 | 36.9 | 29.2 |
| Deuteranopia | 18.3 | 26.3 | 27.6 |
| Protanopia | 36.9 | 32.5 | 27.7 |
| Tritanopia | 78.9 | 44.1 | 30.8 |
| Greyscale | 23.8 | 3.5 | 14.2 |

Weak pairs: 3 vs 4 (deuteranopia, greyscale) and 2 vs 3 (greyscale). Both are carried by form (2 and 4 have a box, 3 has none) and the digit. 1 vs 2 differ by solid vs outline (10.25:1 fill-to-tint); FDR 1 has not been used once this season. **`st.dataframe` cannot draw borders** [31], so table cells use a fill-only fallback `#00ff87` / `#8fe8b6` / none / `#ff8a8a` / `#ff3b3b` with dark text (≥5.52:1), and print the digit in the cell ("BRE A·4") as the chips do. Weakest pair: 2 vs 4 under deuteranopia (ΔE00 9.6), carried by the digit.

## 3. Player cards

- **R16. Lead with the face.** Eyes reach faces in about 100 ms [23], and users attend to photos of real, relevant people while ignoring decorative ones [20]. FPL's cut-outs are transparent 220×280 PNGs [1]: show them at **56×72 CSS px** (sharp at 2×), bottom-aligned on a flat `raised` plate, no team colour (R11).
- **R17. Missing photos, decided in Python.** `st.html` strips JS [31], so FPL's `onError` fallback cannot run, and stacked CSS backgrounds would show the placeholder through the transparent cut-out. Do what FPL's own code does: use `…/110x140/placeholder.png` when `code` is missing or `has_temporary_code` is true (optionally a cached HEAD check for 404s). Photo: `…/premierleague25/photos/players/110x140/{code}.png`; badge: `…/premierleague25/badges-alt/{team_code}.svg`, the variant FPL uses on its dark theme. `app.py` currently drops `code` and `team_code`.
- **R18. Same number, same place, every card,** right-aligned in tabular figures, so values line up down the ranked list and compare by position [11].
- **R19. Cut repeats.** The `#1` rank (list order is the rank; use `<ol>`), "xGI above price trend" on every card (the heading says it once), the "NEXT" line (the strip shows it), the full team name (badge + code).
- **R20. Availability, FPL-style.** Status `d`: amber ⚑ + percentage. `i`, `s`, `n`: "Out" in `unfavourable-text` `#ff6b6b`. `u` (left the club): hidden by default. News text in the detail view.

```
 343 px phone (full width − 2×16) … 560 px max
┌───────────────────────────────────────────────────────────┐
│ ┌────────┐ Barry                              +5.3 xGI   │ P1 name Barlow Cond 600 22/26 · P1 score 32/36 green
│ │ photo  │ [badge 16] EVE · FWD · £5.7m                   │ S  meta 14/20 text-2, price tabular
│ │ 56×72  │                                               │
│ └────────┘ 0.62 xGI/90 · 18.4% owned        ⚑ 75%       │ S  14/20 · flag amber, only when status = d
│ ┌─────┐┌─────┐       ┌─────┐┌─────┐                      │ S  FDR strip: 5 × 56×40 chips, gap 6
│ │ LIV ││ COV │  FUL  │ TOT ││ BHA │                      │    line 1 opponent 13 px 600
│ │ H·4 ││ A·2 │  H·3  │ A·4 ││ H·2 │                      │    line 2 venue·FDR 12 px tabular
│ └─────┘└─────┘       └─────┘└─────┘                      │
└───────────────────────────────────────────────────────────┘
 padding 16 · radius 12 · 1 px border hairline · whole card = one tap target (≥44 px)
 T (on tap, detail view): news · xG / xA split · penalty order · price change this GW
```

## 4. Charts

- **R21. Primary: a ranked residual dot plot, not the price × xGI scatter.** In the scatter, "undervalued" is the vertical gap between a dot and a sloped line, and vertical distances to curves are misjudged [11] (lecture notes describe a pull toward the perpendicular gap, secondary [11b]). Plot the value score itself: one row per player, cyan zero line labelled "what the price predicts", green dots above, `outline` grey below. Facet by position and fit the line within each, as FBref, Opta and StatsBomb compare players with positional peers [30].
- **R22. Direct labels, no legend** [25]: names at row starts, the reference line labelled on the line. This removes the five-item legend and the caption.
- **R23. Secondary (optional, in a tab): price × xGI/90 for one position,** for browsing the market. Fit line labelled in place; only the shortlist labelled.
- **R24. Plotly on dark and on phones:** `paper_bgcolor` = surface, gridlines = `border`, ticks = `text-3`, no modebar, `fixedrange=True` so a finger drag scrolls instead of zooming; height ≈ rows × 28 + 60 px.

## 5. Typography and numbers

- **R25. Barlow Condensed (names, numbers, headings) + Barlow (body).** OFL Google Fonts with a sporty, signage feel. A fontTools check of the google/fonts files confirms `tnum` in both, but default digits are proportional, so set `font-variant-numeric: tabular-nums` on every number. Rejected (no `tnum`): Oswald, Rajdhani, Saira Condensed, Big Shoulders. Fallback: Inter [32].
- **R26. Type scale (px):** 12 chip venue/footnotes · 14 meta/table · 16 body · 20 section titles (phone) · 24 section titles (desktop) · 32 card score · 40 page title (desktop only).
- **R27. Number formats:** `£7.5m`; value score signed, one decimal (`+5.3`, true minus `−0.4`; two decimals overstate precision); per-90 two decimals (`0.62`); ownership `18.4%`. Number + unit in `white-space:nowrap`.

## 6. Mobile and Streamlit (pinned 1.67.0)

- **R28. Filters leave the sidebar.** It defaults to `auto`, hidden on phones [31], so deadline users never see it. Position becomes an `st.segmented_control` in the main area; price and minutes go in an `st.popover` whose label shows the state: "£5.0–12.0m · 450+ min".
- **R29. Streamlit realities.** `st.columns` stack at ≤640 px [31] (shortlist beside chart on desktop, stacked on phones). Cards render with `st.html`: sanitised, in the main DOM, no JS; global CSS needs specific selectors. `components.v1.html` is deprecated. `st.dataframe` shows badges via `ImageColumn`. Everything reflows at 320 px [8].
- **R30. `config.toml`:** `primaryColor="#ffffff"`, `backgroundColor="#1e0021"`, `secondaryBackgroundColor="#28002b"`, `textColor="#ffffff"`, `borderColor="#541e5d"`, `font` = Barlow.

## 7. Page structure (in order)

1. **Deadline bar**, one line: "GW13 deadline · Tue 1 Dec 18:30 · in 2 d 4 h · data 07:14". *Moment: how long do I have; is this fresh?* The 56 px hero and paragraph go; the name appears once, small; the method moves to the footer.
2. **Controls**: position, filter popover, "Rank by: Value for money | Output (captaincy)" (the latter re-sorts the same cards by xGI/90 among available players). *Moment: set my budget slot, or pick a captain.*
3. **Shortlist**: five cards in rank order. *Moment: who do I bring in?*
4. **Evidence**: the residual dot plot (R21) under a finding headline. *Moment: is #1 clearly ahead, or a coin toss with #6?*
5. **Check any player**: searchable `st.dataframe` with badges, availability and FDR fills; in an expander on phones. *Moment: is my guy worth keeping?*
6. **Footer**: how the value score works, data source and time, "Not affiliated with the Premier League or Fantasy Premier League."

## Sources

1. Fantasy Premier League live site CSS and JS bundle (`--ism-*` tokens, FDR and chance-of-playing colours, photo/badge endpoints), fetched 4 Dec 2026. https://fantasy.premierleague.com
2. FPL API `bootstrap-static` and `fixtures`, fetched 4 Dec 2026.
3. W3C, WCAG 2.2 Understanding 1.4.3 Contrast (Minimum). https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html
4. W3C, 1.4.11 Non-text Contrast. https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html
5. W3C, 1.4.1 Use of Color. https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html
6. W3C, 2.4.7 Focus Visible, 2.4.11 Focus Not Obscured, 2.4.13 Focus Appearance. https://www.w3.org/WAI/WCAG22/Understanding/focus-appearance.html
7. W3C, 2.5.8 Target Size (Minimum). https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html
8. W3C, 1.4.10 Reflow. https://www.w3.org/WAI/WCAG22/Understanding/reflow.html
9. Apple, design tips (44×44 pt), https://developer.apple.com/design/tips/; Google, touch target size (48×48 dp), https://support.google.com/accessibility/android/answer/7101858
10. Healey & Enns (2012), Attention and Visual Memory in Visualization and Computer Graphics, *IEEE TVCG* 18(7).
11. Cleveland & McGill (1984), Graphical Perception, *JASA* 79(387). [11b] M. Friendly, lecture slides on graphical perception (secondary). https://friendly.github.io/6135/lectures/GraphPerception.pdf
12. Munzner (2014), *Visualization Analysis and Design*, ch. 5 (channel effectiveness).
13. Ware, *Information Visualization: Perception for Design*, 4th ed. (luminance for detail, pop-out).
14. NN/g, Dashboards: Making Charts and Graphs Easier to Understand. https://www.nngroup.com/articles/dashboards-preattentive/
15. NN/g, Text Scanning Patterns: Eyetracking Evidence. https://www.nngroup.com/articles/text-scanning-patterns-eyetracking/
16. NN/g, Progressive Disclosure. https://www.nngroup.com/articles/progressive-disclosure/
17. NN/g, 10 Usability Heuristics (no. 4 consistency, no. 6 recognition). https://www.nngroup.com/articles/ten-usability-heuristics/
18. NN/g, Information Scent. https://www.nngroup.com/articles/information-scent/
19. NN/g, Proximity Principle; Common Region. https://www.nngroup.com/articles/gestalt-proximity/ and https://www.nngroup.com/articles/common-region/
20. NN/g, Photos as Web Content. https://www.nngroup.com/articles/photos-as-web-content/
21. Scheibehenne, Greifeneder & Todd (2010), *J. Consumer Research* 37(3); Iyengar & Lepper (2000), *JPSP* 79(6); Hick's law summary, https://lawsofux.com/hicks-law/ (secondary).
22. Cowan (2001), The magical number 4, *Behavioral and Brain Sciences* 24(1).
23. Crouzet, Kirchner & Thorpe (2010), Fast saccades toward faces, *Journal of Vision* 10(4):16.
24. Tufte, *The Visual Display of Quantitative Information*, 2nd ed. (data-ink).
25. Muth, Datawrapper: "How to pick more beautiful colors" (2018), https://www.datawrapper.de/blog/colors; "Which color scale to use" (2021), https://www.datawrapper.de/blog/which-color-scale-to-use-in-data-vis
26. Okabe & Ito, Color Universal Design. https://jfly.uni-koeln.de/color/
27. Machado, Oliveira & Fernandes (2009), physiologically based CVD simulation, *IEEE TVCG* 15(6).
28. Nuñez, Anderton & Renslow (2018), cividis, *PLOS ONE* 13(7). https://doi.org/10.1371/journal.pone.0199239
29. Brewer & Harrower, ColorBrewer. https://colorbrewer2.org
30. FBref, Scouting reports explained, https://fbref.com/en/about/scouting-reports-explained; The Analyst, Opta radars, https://theanalyst.com/articles/introducing-opta-radars-compare-players; StatsBomb, radars, https://blogarchive.statsbomb.com/articles/soccer/new-radars-better-rigor-plus-the-average-player/
31. Streamlit 1.67 docs: `st.columns`, `st.set_page_config`, `st.html`, `st.dataframe`, `ImageColumn`, `st.segmented_control`, `st.popover`, `config.toml`. https://docs.streamlit.io/develop/api-reference
32. Google Fonts: Barlow, Barlow Condensed (OFL). https://fonts.google.com/specimen/Barlow; feature check on https://github.com/google/fonts/tree/main/ofl
33. Few (2008), Practical Rules for Using Color in Charts, Perceptual Edge (hosted copy; secondary).
34. Premier League, FPL Fixture Difficulty Ratings. https://www.premierleague.com/en/news/4675493
