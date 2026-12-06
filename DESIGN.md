# KICC Romford welcome site design

> A cinematic, editorial welcome in navy, white and gold: the hall photo fills the opening screen, practical facts sit in modular cards, and every action is a gold button. The theme, verse, Sunday word and next service date still change by themselves.

Version 8 · 6 December 2026 · Direction: editorial (Zuby's editorial frontend design skill, tested as a React build on 6 December 2026 and chosen by Zuby, then rebuilt here with no scripts) · Owner: KICC Romford Technical Team

## Brief
- **Who and what kind:** first time and returning guests of KICC Romford, in person and online. Community or cause (church).
- **Feel:** premium, warm, modern.
- **Main action:** plan your visit, then tell us you visited (Microsoft Form in KICC's Microsoft 365; also at kiccromford.github.io/welcome).

## Direction
- **For:** "I'm thinking of visiting KICC Romford. What happens, where is it, and how do I let them know I came?"
- **Feel:** warm, steady, welcoming.
- **World:** the main hall in Romford on a Sunday morning: stage lights, rows of chairs, an open Bible, the navy and gold of the KICC emblem.
- **Moments:** the welcome at the top; the visit details and questions; the form at the end.
- **Signature:** the theme of the month on its dark stage, which changes every month.

## Voice
- The church speaks as "we", directly to the visitor as "you". Short sentences, everyday words.
- The church's own phrases: "free parking and disabled parking onsite", "step free entry into the auditorium", "children's services for ages 3 to 17 run at the same time as the main service", "take 496 towards Harold Wood station and get off at Albert Road", "KICC Royals ... organise programmes for young adults".
- Never: pressure to give, unexplained church words, invented quotes, numbers or events, exclamation marks. Times are written "11am to 1.30pm".

## Screen plan
1. Header (Task): KICC emblem left (content/photos/logo.png, transparent), a pill of section links in the middle, a gold "Tell us you visited" button right. It sits over the dark opening; on phones the links fold into a menu (a details element).
2. Opening (Persuade): the hall photo fills a rounded frame under a side shade. Eyebrow, headline, lead, Sunday time and two gold buttons low on the left; a "Next service" card on the right with the coming Sunday's date, rebuilt every night.
3. Fact strip: a slow moving line of facts already on the page. Pause button (a checkbox, no script), stops on hover and focus, still for reduced motion.
4. Where would you like to start? (Task): only once a pathway is published.
5. Join us on Sunday (Read): four cards in two rows. In person (wide, stage photo) and Online (the livestream picture, content/photos/online.jpg, fading into the card with the words below the devices), then Children (link to section 6) and the verse of the day (wide, Bible picture; the verse when there is one, otherwise a Bible App button).
6. Something for every age (Read): preteen classes (two), teenage class (one), KICC Royals (over 18s).
7. This month's theme (Read): the church's graphic shown whole on a dark stage beside the title, passage and encouragement. Hidden when there is no theme.
8. Plan your Sunday visit (Task): the facts on a white card with Get directions, beside "Questions guests often ask" (details elements; the online question has the YouTube button).
9. Pastor's word corner (Read): circle photo with a gold ring, the message in large type, "Thank you for worshipping with us.", his name, then who leads the church. Newest Sunday word first, then the approved monthly word, then content/pastor.txt.
10. Tell us you visited (Persuade): deep navy stage with a soft glow, the gold form button and the privacy line.
11. Footer: address, Sunday time, email, KICC link, Instagram and Facebook, "© year KICC Romford". No phone number.
Pathway and 404 pages: a dark rounded band with the title, then reading text.

## Why this direction
Zuby compared a test build of his editorial skill (React, GSAP, Lenis) with version 7 on 6 December 2026 and chose it. Everything here is rebuilt in the existing generator with no JavaScript, so the site editor, verse of the day, approval gate, /welcome link and security checks keep working. Lost on purpose: smooth scrolling, and "happening now" on the next service card.

Generated looks and wording used on purpose (from the rejection list):
- G04, cards that share one style: the Join us, children and pathway cards are one family of choices.
- G02, dark surfaces with one accent: navy and gold are the church's own colours.
- G10, motion: sections rise gently into view and the hall photo drifts as you scroll (CSS scroll animation), plus the fact strip. All of it stops with reduced motion, and nothing is hidden when the browser cannot animate.
- W09, the full stop in "Welcome to church.": the church's own headline, set in content/settings.txt.

## Layout choices that the design check flags on purpose
- D15: headings start at several edges because the visit, pastor, theme and closing sections are split layouts or inset panels.
- D13 on pathway and 404 pages: they are reading pages, so the dark band is short and the text starts on the first screen.

## Colour
Balance: white and canvas for reading, navy for the opening, online card, theme stage, closing card and footer, gold for every button and small accents.

| Name | Value | Use |
| --- | --- | --- |
| Anchor | #0B1630 | Hero, stages, footer |
| Brand navy | #13285A | Headings, links, text on gold |
| Mid blue | #4F6FA0 | Glows only |
| Tint | #DFE7F3 | Pale card gradients, menu hover |
| Gold | #D6B04C | Every button, small diamonds, quote rule |
| Gold soft | #EBCB82 | Button hover, gold text on navy |
| Canvas | #F5F6F9 | Page |
| Surface | #FFFFFF | Cards, pastor section |
| Ink | #142235 | Body text |
| Muted | #4A5568 | Secondary text on light |
| Label | #7A5A00 | Small labels on light |
| On dark | #FFFFFF / #C9D2E3 | Text on navy |
| Online | #141F3B | Online card, matches the picture |
| Line | #D9DFEA | Card borders |

Gradients keep one fixed recipe each (hero scrim, ambient dark, ambient light, feature glow, edge fade) in site.css; only the colours carry the brand.

### Contrast (scripts/contrast.py, 6 December 2026)
| Text | On | Ratio |
| --- | --- | --- |
| Brand navy | Gold | 6.88:1 |
| Brand navy | Gold soft | 9.06:1 |
| Ink | Canvas | 14.83:1 |
| Muted | White / Canvas / Tint | 7.53 / 6.96 / 6.04:1 |
| Label | White / Canvas / Tint | 6.38 / 5.91 / 5.13:1 |
| Brand navy | Canvas | 13.14:1 |
| White | Anchor | 17.92:1 |
| On dark muted | Anchor / Brand navy / Online | 11.79 / 9.34 / 10.72:1 |
| Gold soft | Anchor / Online / Brand navy | 11.43 / 10.39 / 9.06:1 |
| White | Online | 16.29:1 |

## Type
Montserrat 700 for headings and buttons, Inter 400 and 600 for everything else, self hosted with their SIL Open Font Licence files. Heavy weight is no longer used (G22).

| Role | Size |
| --- | --- |
| Display (opening and page titles) | clamp(2.75rem, 6.4vw, 6rem), line height 0.99 |
| h2 | clamp(2rem, 3.6vw, 3.25rem), 1.04 |
| h3 | clamp(1.25rem, 1.6vw, 1.5rem), 1.2 |
| Lead | clamp(1.0625rem, 1.3vw, 1.25rem) |
| Body | 17px, 1.6 |
| Buttons | Montserrat 700, 15px (14px small) |
| Labels and small print | 14 to 15px |

Nine sizes or fewer on any screen (design check D12).

## Space and shape
- Every spacing step is a multiple of 4 (G21). Gutter clamp(16px, 3vw, 48px); section clamp(48px, 7vw, 112px); card gap clamp(12px, 2vw, 24px).
- Corners 24px (16px for small cards and the menu); buttons fully round, 48px tall (44px small).
- One soft shadow, on hover only: 0 12px 32px rgba(11, 22, 48, .14).
- Content width up to 1360px.

## Motion
- Sections rise 32px into view as they scroll in; the hall photo drifts up to 8% as the page scrolls. CSS scroll animations only, where supported.
- Cards lift 4px on hover; photos in split cards zoom to 1.04; button arrows move 4px.
- The fact strip moves slowly, pauses on hover, focus or its pause button.
- Reduced motion: none of it, and the strip becomes a still, wrapped list.

## Imagery
Real KICC Romford photographs, with consent from anyone clearly shown, and the church's own graphics. Photo slots: church (hall), visit (stage), pastor, verse (open Bible), online (the livestream picture of a laptop and phone, supplied by Zuby). The build strips location and camera data and resizes everything. Theme graphics are 16:9 and shown whole.

## Do
- Every action is a gold button with navy text.
- Keep practical facts on white.
- Use the church's exact wording.

## Don't
- No JavaScript on public pages. Everything that changes is built into the page each night.
- No invented content.
- No gold text on light backgrounds.

## CSS custom properties
See the :root block at the top of assets/css/site.css: colour roles, gradient recipes, type sizes, space and shape.
