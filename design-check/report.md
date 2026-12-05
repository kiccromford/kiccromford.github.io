# Design check

**PASS**: 0 failure(s), 2 warning(s), 0 note(s).
Site: `/home/claude/kicc-preview-new` · pages: 3 · widths: 390, 768, 1024, 1440 px, plus a 'reduce motion' pass.

Machine checks only. They catch broken, unreadable, slow and leaky pages. They cannot judge taste: look at the screenshots in `screens/` against the securxpert-design review checklist and rejection list.

## Warnings

| Check | Page | Width | What was found |
| --- | --- | --- | --- |
| D15 Uneven edges | index.html | 1440 | section headings start at 5 different left edges: 172px, 236px, 652px, 752px, 876px |
| D15 Uneven edges | index.html | 1024 | section headings start at 5 different left edges: 32px, 96px, 460px, 544px, 632px |

## Why these matter

- **D15 Uneven edges:** Sections that start at different left edges look assembled rather than designed.

## Styles in use

- font sizes: 11 (14, 15, 16, 18, 22, 24, 26, 32, 40, 48, 96)
- font families: 3 (Inter, Montserrat, system-ui)
- text colours: 9 (rgb(0, 0, 0), rgb(122, 90, 0), rgb(15, 29, 58), rgb(19, 40, 90), rgb(195, 202, 216), rgb(214, 176, 76), rgb(243, 241, 234), rgb(26, 36, 51), rgb(74, 85, 104))
