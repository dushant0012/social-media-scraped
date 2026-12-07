# Reel Studio redesign plan

## The problem with today's UI

- **It's all text.** Most screens are long lists and tables, and the reels themselves are small thumbnails. This is a fashion team's tool, and the dresses should be what you see first.
- **The palette is grey.** It uses grey paper (#f6f5f2), a dark wine accent and grey rules. That reads as an office report, not a "cool, young, sexy" dress brand.
- **There's one type style.** Everything is in Manrope at similar sizes, so pages don't have a clear hierarchy or any character.
- **The top nav is cramped.** Eight tabs share one scrolling row, and there's no sense of place.
- **Every tab looks alike.** The Brief, Creators and Music tabs share one layout, so nothing stands out.

## Direction: "Fitting room"

The dashboard should feel like the backstage of a fashion shoot:
- The reels are big, portrait images on a bright, warm-white floor.
- The text is confident and short.
- A hot-rose accent matches the brand's young, party-dress energy.

The reels carry the boldness. Everything else stays quiet.

### Colour

| Name | Hex | Use |
|---|---|---|
| Floor | `#FFFAFB` | Page background, a barely pink white |
| Ink | `#24142B` | Text and the nav. A deep plum, not black |
| Rose | `#E23E77` | One accent: main buttons, active tab, "breakout" marks |
| Petal | `#FCE4EC` | Selected rows, chips and the player backdrop |
| Champagne | `#F1DEC0` | List A / Iranian creators, the AI brief |
| Mist | `#ECE4EA` | Borders and dividers |
| Up / Down | `#1F8A5B` / `#C2412D` | Numbers going up or down only |

### Type

- **Display: Bricolage Grotesque** (variable, 600–800). Used for page titles, big numbers and creator names. Its slightly quirky shapes feel fashion-forward without being the usual serif.
- **Body: Inter Tight** (400–600). Used for tables, captions and buttons, with tabular figures for numbers.
- **Scale:** 13, 15, 18, 24, 36, 56px. Titles are sentence case, with no all-caps labels.

### Layout

A fixed left sidebar replaces the cramped top nav:

```
┌──────────┬──────────────────────────────────────────┐
│ Reel     │  Page title (56px)          [Main action]│
│ Studio   │  One line on what this page is for       │
│          ├──────────────────────────────────────────┤
│ This week│  ┌────┐┌────┐┌────┐┌────┐┌────┐  ← reels │
│ Brief    │  │9:16││9:16││9:16││9:16││9:16│    big,  │
│ Trends   │  │    ││    ││    ││    ││    │    first │
│ Music    │  └────┘└────┘└────┘└────┘└────┘          │
│ Creators │  Supporting tables and lists below,      │
│ Rivals   │  left aligned, 72ch max for text         │
│ Our reels│                                          │
│ ──────── │                                          │
│ Setup    │                                          │
│ Update ● │                                          │
└──────────┴──────────────────────────────────────────┘
```

- The sidebar is 232px with a plum background and rose for the active item. On phones it becomes a bottom bar.
- Content is left aligned, up to 1320px wide.
- Reel frames are 9:16 with a 14px radius. The views and "× usual" sit on a soft gradient over the bottom of the image, not in a caption below.
- Corner radius follows hierarchy: reels 14px, panels 20px, chips and buttons fully round. No shadows by default. The player gets one soft shadow.

### Principles

1. **Dresses first.** Every tab opens with reels or faces, then the numbers.
2. **One accent.** Rose only marks what you should act on.
3. **Short words.** Every title answers "what do I do here?"
4. **One moment of motion.** The player opens with a scale and fade. Nothing animates on its own.

## Changes by tab

| Tab | Change |
|---|---|
| **This week** | The hero is a large 5-reel "breaking out in dresses" strip, with the week's headline set in 56px display type above it. The "3 things to change" become three wide cards, each with its example reel beside it. Creators to contact show as round photo avatars. The stats row is restyled. |
| **Brief** | A champagne summary panel sits at the top. Each idea becomes a card with 2 reels on the left and the hook, shot list and audio on the right. |
| **Trends** | A masonry-style reel grid replaces the list. Tabs (US / Iran / Hashtags) become a pill switch. A slim filter bar for days and sort. |
| **Music** | Album-style rows: a round play button, title, artist and a small bar showing how many reels use the sound. The playing row turns petal. |
| **Creators** | A card grid view (photo, handle ↗, country flag, followers, ER, 3 dress reels) with a toggle back to the table for exporting. List A gets a champagne tag. Flags become small coloured chips. |
| **Competitors** | One row per brand: logo avatar, handle ↗, followers, then their 4 best recent reels in a row. |
| **Our reels** | A grid of our reels with views and ad results on each frame. Best performers get a rose ring. |
| **Setup** | A plain checklist with green ticks, kept quiet. |

## Shared components to rebuild (`components/ui.tsx`)

- `Sidebar` (new), `PageTitle`, `ReelFrame` (overlay stats), `ReelSheet` (grid and row), `Pill`/`Tabs`, `Chip`, `Avatar`, `StatTile`, `Panel`, and the `Player` restyle.
- Tokens move into `index.css` `@theme`. Fonts load from Google Fonts in `index.html`.

## Steps

1. Set up the tokens, fonts and sidebar shell. Check on desktop and phone.
2. Rebuild the shared components. Every page picks them up.
3. Redo each tab in order: This week, Creators, Trends, Brief, Music, Competitors, Our reels, Setup.
4. Run a polish pass with the `unslop` skill, plus screenshots of every tab at 1440px and 390px.
5. Show the boss the This week and Creators tabs first, before finishing the rest.

No backend changes. This is frontend only, roughly 1–2 days of work.

## Decisions for you

- Is **hot rose** right for the brand, or should we stay closer to the site's wine colour?
- Should the **sidebar** be dark plum or light?
