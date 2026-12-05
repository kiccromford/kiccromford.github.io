# KICC Romford welcome site design

> A rounded, photo led welcome in navy and gold, inspired by the way Crossing Church opens its site, with clear "where would you like to start?" choices, practical visit details and content that changes every month and every day by itself.

Version 7 · 4 December 2026 · Direction: navy and gold, rounded and photo led (inspired by Crossing Church and Saddleback Church, chosen by Zuby on 4 December 2026) · Owner: KICC Romford Technical Team

## Brief
- **Who and what kind:** first time and returning guests of KICC Romford, in person and online. Community or cause (church).
- **Feel:** premium, warm, modern.
- **Main action:** plan your visit, then tell us you visited (Microsoft Form in KICC's Microsoft 365).

## Voice
- The church speaks as "we", directly to the visitor as "you". Short sentences, everyday words.
- The church's own phrases: "free parking and disabled parking onsite", "step free entry into the auditorium", "children's service runs at the same time as the main service", "take 496 towards Harold Wood station and get off at Albert Road".
- Never: pressure to give, unexplained church words, invented quotes, numbers or events, exclamation marks. Times are written "11am to 1.30pm".

## Screen plan
1. Header (Task): KICC emblem and wordmark left, "Plan your visit" pill right. The emblem is content/photos/logo.png (transparent PNG); the current one was cut from the December theme graphic until the official file arrives.
2. Opening (Persuade): a rounded, inset worship photo under a navy overlay, centred headline, lead, Sunday time, two pill buttons.
3. Where would you like to start? (Task): the card panel. Tall white cards on a stone panel, each with an icon in a navy circle, title, short line and "Find out more". Only shown once at least one pathway is published, because a single card would repeat the "Plan your visit" button.
4. Join us on Sunday (Read): three columns with icons: in person, online, children.
5. This month's theme (Read): the theme panel, a wide navy panel. The graphic (16:9, shown whole, never cropped) fills the left 58% edge to edge; title and passage on the right. Hidden when there is no theme.
6. Verse of the day (Read): picture (content/photos/verse.png: an open Bible on a table by a sunny window; a navy tile with a gold book icon if it is missing) beside the verse and its reference only, on white. The Bible version's copyright notice sits at the foot of the page, as the licence asks. The verse comes from the theme's daily list when there is one, otherwise YouVersion's verse of the day; without the key, a Bible App button.
7. Plan your visit (Task): the info panel, the same size and shape as the theme section but mirrored: facts in two short columns on white, the stage photo (16:9) on the right.
8. Pastor's word corner (Read): the pastor's photo in a circle with a gold ring, beside a short message in his own words. The newest Sunday word saved in the site editor (content/sunday-words, up to 420 characters) comes first, with its date in the label. The month's theme file carries a "Word from the pastor" that shows once marked approved; otherwise content/pastor.txt. The message always ends "Thank you for worshipping with us.", then his name, then a small line on who leads the church.
9. Tell us you visited (Persuade): a rounded navy card that sits over the top edge of the footer, with "Fill in the welcome form" linking to the Microsoft Form.
10. Footer: address, Sunday time, email, KICC link, Instagram and Facebook links, "© year KICC Romford", and the Bible copyright notice when a verse is shown. No phone number.
Pathway pages: navy rounded band with title and intro, body text, next step card.

## Why this direction
Zuby picked Crossing Church (rounded inset photo opening, heavy centred headline, three icon columns, rounded image cards, a "let's connect" card in the footer) and Saddleback Church (an "I want to" list). Version 4 was flat and square, and its components looked too basic once seen in Base44.

Generated looks used on purpose (from the rejection list):
- G04, cards with the same shadow: the cards in the card panel are one family of choices, so they share one style on purpose. The site uses two shadows only (panel and card).
- G02, dark surface with one bright accent: navy and gold are the church's own colours. Navy is used for the opening overlay, the verse card and the connect card only; reading stays on white and stone.

## Layout choices that the design check flags on purpose
- Centred headings for "Join us on Sunday" and the verse card, and headings inset inside the rounded panels, give more than one heading edge (D15). This follows the Crossing layout Zuby chose.
- The hero and footer sit closer to the screen edge than the stone panels, which sit closer than the text. These three edges are fixed tokens (--frame, --panel-edge, the content width), not accidents.
- Pathway pages are reading pages: the navy title band is short so the text starts on the first screen (D13).

## Colour
Balance, agreed with Zuby on 4 December 2026: about **60% white** (page, three columns, verse of the day, visit details, pastor's word), **30% navy** (hero, theme panel, connect card, footer) and **10% gold** (main buttons, icons in navy circles, labels and the quote mark). Navy and white sections alternate down the page.

| Name | Value | Use |
| --- | --- | --- |
| Navy | #0F1D3A | Overlay, verse card, connect card, footer; text on gold buttons |
| Navy raised | #18294D | Lines and panels on navy |
| Ivory | #F3F1EA | Main text on navy |
| Mist | #C3CAD8 | Secondary text on navy |
| Gold | #D6B04C | Main button on navy, icons on navy circles, small labels on navy, the pastor's quote mark |
| Gold hover | #E2C366 | Main button hover |
| White | #FFFFFF | Page background |
| Stone | #F3F5F9 | Card panel, theme picture background |
| Card | #EEF1F7 | Icon chips, quiet panels |
| Ink | #1A2433 | Body text on light backgrounds |
| Slate | #4A5568 | Secondary text on light backgrounds |
| Deep navy | #13285A | Headings, links and main button on light backgrounds |
| Deep navy hover | #1E3A7A | Main button hover on light backgrounds |
| Antique gold | #7A5A00 | Small labels on light backgrounds |
| Rule | #D9DEE8 | Card borders and dividers (decorative) |

### Contrast (scripts/contrast.py)
| Text | On | Ratio |
| --- | --- | --- |
| Ivory | Navy | 14.78:1 |
| Mist | Navy | 10.15:1 |
| Gold | Navy | 8.09:1 |
| Navy | Gold | 8.09:1 |
| Ivory | Navy raised | 12.70:1 |
| Mist | Navy raised | 8.72:1 |
| White | Deep navy | 14.20:1 |
| Navy | White | 16.70:1 |
| Ink | White | 15.62:1 |
| Slate | White | 7.53:1 |
| Deep navy | White | 14.20:1 |
| Antique gold | White | 6.38:1 |
| Slate | Stone | 6.89:1 |
| Antique gold | Stone | 5.85:1 |
| Ink | Card | 13.81:1 |
| Slate | Card | 6.65:1 |
| Deep navy | Card | 12.55:1 |
| Ivory over the photo (navy at 78%, worst case white photo) | | 7.1:1 or better |
| Mist over the photo (same worst case) | | 4.9:1 or better |

Gold is never used as text on white or stone. The quote mark on white is decoration, not text.

## Type
Two families, both self hosted with their SIL Open Font Licence files: **Montserrat** 700 and 800 for headings (from @fontsource/montserrat 5.3.0) and **Inter** 400 and 600 for everything else (from @fontsource/inter 5.3.0).

| Role | Font | Weight | Phone / desktop | Line height |
| --- | --- | --- | --- | --- |
| h1 (opening) | Montserrat | 800 | 44px / 56px / 72px | 1.02 |
| h1 (pathway pages) | Montserrat | 800 | 36px / 56px | 1.05 |
| h2, every section heading | Montserrat | 800 | 28px / 30px / 34px | 1.15 |
| h3 and card titles | Montserrat | 800 | 20px / 21px | 1.25 |
| Bible passages (theme and verse of the day) | Inter | 400 | 19px / 20px | 1.55 |
| Intro lines and the pastor's word | Inter | 400 | 17px / 18px | 1.6 |
| Body | Inter | 400 | 16px | 1.6 |
| Buttons and text links | Montserrat | 700 | 15px | 1.2 |
| Labels, references, small print | Inter | 400 or 600 | 14px | 1.4 to 1.55 |

Sizes are phone / tablet (700px) / desktop (1000px). They live as custom properties (--fs-display, --fs-h2, --fs-h3, --fs-scripture, --fs-lead) at the top of site.css, so every section uses the same scale. Reviewed on 5 December 2026: the headline came down from 96px to 72px and Bible passages from 26px to 20px so no section shouts over the others.

## Space and shape
Measured from the Crossing Church homepage on 4 December 2026 (computed styles at 1440px and 375px wide) and adapted. Ideas and proportions only; no code, colours or copy were taken.

| Token | Phone | Tablet (700px) | Desktop (1000px) | What it controls |
| --- | --- | --- | --- | --- |
| --radius | 28px | 28px | 28px | Every rounded thing: hero, panels, cards, photos, verse and connect cards, footer top |
| --frame | 10px | 20px | 36px | Gap between hero or footer and the screen edge |
| --panel-edge | 16px | 32px | 72px | Gap between a stone panel and the screen edge; also the header's side padding |
| --section | 48px | 48px | 56px | Space above and below each section |
| --header | 72px | 72px | 88px | Header height |

- Content width 1160px; three columns sit in 1080px with 60px gaps on desktop; reading width under 65 characters.
- Buttons are pills (fully rounded), 54px tall, 26px side padding. Icon circles are round.
- Two shadows: panels 0 4px 12px rgba(15,29,58,0.06); cards and the connect card 0 10px 30px rgba(15,29,58,0.08).

## Components
- **Main pill on navy:** gold, navy text, 52px tall, 24px side padding, a small arrow after the text.
- **Main pill on light:** deep navy, ivory text, same size.
- **Outline pill on navy:** 2px ivory border at 60% (mist), ivory text.
- **Card:** white, 28px corners, card shadow, no border; a 56px navy circle with a gold line icon; title (Montserrat 800, 22px), line in slate, "Find out more" with an arrow at the bottom. The whole card is one link. Hover: lifts 3px, arrow moves 4px right. Three across on desktop, four across when there are four, two across when there are two.
- **Navy panel:** the wide panel in navy (band-navy): ivory headings and text, gold labels, gold main button.
- **Pastor's word:** a gold 80px opening quote mark, the message at 20px in ink, the name in Montserrat 800, "Pastor, KICC Romford" below.
- **Section library:** tools/build_library.py writes design/section-library/index.html showing every section by name: Hero, Card panel, Three columns, Theme panel, Verse of the day, Info panel, Pastor's word, Connect card and footer. Plan a page by listing these names in order.
- **Icon column:** a 56px card coloured circle with a deep navy line icon, h3, body, and a text link with an arrow.
- **Fact list:** label in antique gold, value in ink, 24px apart, no boxes.
- **Blockquote:** 3px gold line on the left on navy, deep navy line on light.
- **Focus:** 3px solid outline, 3px offset: deep navy on light, ivory on navy. Always visible.
- **Not allowed:** carousels, pop ups, chat bubbles, cookie banners, emoji, stock photos, embedded maps or videos, gradients, glass effects.

## Motion
- One moment: on load the opening headline rises 16px and fades in (600ms, ease out).
- Hover: cards lift 3px and arrows move 4px (150ms).
- Reduced motion: none of it.

## Imagery
Real KICC Romford photographs only, with consent from anyone clearly shown. The build strips location and camera data from every photo and resizes it. Photo slots: church.jpg (service), visit.jpg (building or entrance), pastor.jpg (Pastor Bimbo Odunsi), verse.jpg (an open Bible on a stool, landscape 16:9; planned to be made in Higgsfield). Monthly theme graphics: 1920 by 1080 (16:9), shown whole. Ask the designer for a web version without the address and phone number, since the site already shows them; the December 2026 graphic had them removed by hand (original kept in design/originals).

## Do
- Keep practical facts on white or stone.
- One main button per screen.
- Use the church's exact wording.

## Don't
- No gold text on light backgrounds.
- No JavaScript on the page. Everything that changes (theme, verse) is built into the page each day.
- No invented content.

## CSS custom properties
:root {
  --navy: #0F1D3A; --navy-raised: #18294D; --ivory: #F3F1EA; --mist: #C3CAD8;
  --gold: #D6B04C; --gold-hover: #E2C366; --white: #FFFFFF; --stone: #F3F5F9; --card: #EEF1F7;
  --ink: #1A2433; --slate: #4A5568; --deep-navy: #13285A; --deep-navy-hover: #1E3A7A;
  --antique-gold: #7A5A00; --rule: #D9DEE8;
  --radius: 28px; --frame: 10px; --panel-edge: 16px; --section: 48px; --header: 72px;
  /* 700px and up: --frame 20px, --panel-edge 32px. 1000px and up: --frame 36px, --panel-edge 72px, --section 56px, --header 88px */
}
