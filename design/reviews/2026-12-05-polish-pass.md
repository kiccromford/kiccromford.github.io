# Polish pass: KICC Romford welcome site

Date: 5 December 2026. Reviewed: the built home page (`design/site-preview`), measured in Chrome at 1440 and 375 pixels wide, plus `check_defaults.py` from securxpert-design 0.6. Method: the polish pass in securxpert-design (ideas credited to unslop by Damir Sokolovsky, CC BY 4.0). Nothing has been changed yet.

## Direction in five lines

1. **For:** help someone thinking about visiting KICC Romford feel ready to come on Sunday, then tell the church they came
2. **Feel:** warm, steady, welcoming
3. **World:** the main hall in Romford on a Sunday morning: stage lights, rows of chairs, an open Bible, the navy and gold of the KICC emblem
4. **Moments:** the welcome at the top; the visit details; the form at the end
5. **Signature:** the theme of the month panel, which changes every month

## Keep list

Navy, white and gold balance. The logo and wordmark. The 28px rounded panels and pill buttons. The section order. The theme panel with the graphic shown whole. The verse with its picture. The pastor's circle photo and word. The plain copy. The motion as it is (one entrance on the headline, small hover moves, all named properties, stopped with reduce motion on).

## Findings

| # | Pass | What was measured | Fix | Label |
| --- | --- | --- | --- | --- |
| 1 | Type (G22) | Montserrat 800 on h1, every h2, every h3 and the wordmark, so every heading shouts equally | Keep 800 on the main headline only. h2 to 700, h3 and the wordmark to 700 or 600 | P2 |
| 2 | Space (G21) | Six spacing values off a 4 based scale: 6, 10, 14, 15, 18 and 26px (button padding, wordmark gap, h3 margin, link gap, visit facts gap, phone frame, footer lines, skip link) | Snap to the scale: 6 to 8, 10 to 12 (or 8), 14 to 16, 15 to 16, 18 to 16, 26 to 24 | P3 |
| 3 | Copy (W09) | The main headline ends in a full stop: "Welcome to church." | Drop the full stop, or keep it as a deliberate statement and declare W09 in DESIGN.md | P3 |
| 4 | Shapes and edges | The theme graphic's right edge is a lighter navy (#13254C) than the panel (#0F1D3A), leaving a faint vertical seam where they meet. Its left edge (#030D35) sits inside the panel's rounded corner and looks fine | Fade the last few percent of the picture's right edge into the panel colour with a CSS mask, so the graphic melts into the panel | P3 |
| 5 | Type (F12, edge) | Headings and wordmark carry minus 0.02em letter spacing down to 20 and 21px. Just inside the limit | Keep the tight spacing on the main headline and h2; set 0 at 21px and under | P3 |

## Checked and fine

- No capital letter labels, no italics, no exclamation marks, no long dashes
- One corner radius (28px) for panels and pictures, full round for buttons; the theme graphic sits flush in its panel so the corners match
- Motion: named properties, 150ms ease out, the entrance on the headline only, everything off with reduce motion
- The hero is centred and stacked. That is the default AI layout, but right here: it is a short welcome with one message and two buttons
- The theme graphic has words in it and a glowing doorway (close to G23), but it is the church's own artwork, so the brief wins. Its alt text carries the words in full

## Declared on purpose (for DESIGN.md)

- The monthly theme graphic: the church's own artwork, kept as supplied
- W09, only if the full stop on "Welcome to church." is kept

No P0 or P1 findings. Fixes 1 to 5 are small CSS changes plus one headline character, and none touch the content or the editor.
