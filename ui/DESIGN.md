# LeagueIQ design system

The dashboard is always dark. `src/app/layout.tsx` puts `class="dark"` on `<html>`, and every color comes from a token in the `.dark` block of `src/app/globals.css`. Pages use the tokens through Tailwind classes such as `bg-card` and `text-defeat`.

## How to read a token

Each color is written as `oklch(L C H)`.

- `L` is lightness, from 0 for black to 1 for white.
- `C` is chroma, which is how colorful the color is. A chroma of 0 is gray.
- `H` is the hue angle. Red is near 24, amber near 70, green near 165, and blue near 252.

For example, `--background: oklch(0.215 0.028 256)` is a dark gray with a little blue in it. The hex values in the tables below are the same colors in sRGB.

## Surfaces and text

| Token | Class | Hex | Use |
| --- | --- | --- | --- |
| `--background` | `bg-background` | `#111a26` | The page |
| `--card` | `bg-card` | `#192330` | Cards and the chart surface |
| `--popover` | `bg-popover` | `#202b3a` | Popovers and chart tooltips |
| `--muted` | `bg-muted` | `#232d3c` | Table headers and the tab track |
| `--secondary` | `bg-secondary` | `#24303f` | Secondary buttons and the user's chat bubble |
| `--accent` | `bg-accent` | `#2a3647` | Hover fill |
| `--border` | `border-border` | `#323d4c` | Hairlines, card edges, and chart gridlines |
| `--input` | `border-input` | `#657182` | Edges of inputs and outline buttons |
| `--foreground` | `text-foreground` | `#f3eee3` | Main text |
| `--muted-foreground` | `text-muted-foreground` | `#a8b2bf` | Secondary text and chart axis text |
| `--primary` | `bg-primary`, `text-primary` | `#e6ddcc` | Primary buttons, links, the current page, and the focus ring |
| `--primary-foreground` | `text-primary-foreground` | `#0d1623` | Text on `bg-primary` |
| `--destructive` | `text-destructive` | `#f06f6b` | Errors, delete actions, and death markers |

`--card-foreground`, `--popover-foreground`, `--secondary-foreground`, and `--accent-foreground` are the same color as `--foreground`. `--ring` is the same color as `--primary`. The `--sidebar-*` tokens point at the tokens above, and no page has a sidebar.

In shadcn, `accent` is the gray hover fill, not a brand color. The interface itself has no hue. `primary` is a warm parchment white, so anything with a hue on screen is a status or a chart series.

`themeColor` in `layout.tsx` repeats the `--background` hex for the mobile browser bar. Change both together.

## Status colors

Each status has its own token, so code says what it means. Statuses that mean the same thing share one value.

| Token | Hex | Meaning |
| --- | --- | --- |
| `--victory` | `#7ebafd` | You won the game. |
| `--defeat` | `#f06f6b`, same as `--destructive` | You lost the game. |
| `--unknown` | `#9f9b93` | Live-only game with no stored result. |
| `--good` | `#49d3a1` | Rule severity 1 or 2. |
| `--watch` | `#fcaf4a` | Rule severity 3. |
| `--problem` | `#f06f6b`, same as `--destructive` | Rule severity 4 or 5. |
| `--open` | `#e6ddcc`, same as `--primary` | The drill is set and not graded yet. |
| `--accomplished` | `#49d3a1`, same as `--good` | The drill passed. |
| `--not-accomplished` | `#f06f6b`, same as `--destructive` | The drill failed. |
| `--drill-unknown` | `#9f9b93`, same as `--unknown` | The drill could not be graded. |

Every name works with any color utility, for example `text-victory`, `bg-defeat/6`, and `border-l-watch`.

Blue and red follow the League of Legends team colors. Blue marks a win. Red marks a loss, a problem, a failed drill, and a death.

Status colors that appear on the same page are at least 15 apart in normal vision. The distance is in OKLab units times 100, and 15 is the dataviz skill's floor. Under simulated red-green color blindness, two pairs drop below 8. Defeat and unknown measure 6.7, and open and accomplished measure 8.0. So a status color never appears without its word, and both unknown badges also have a dashed border. To measure a pair, give the dataviz validator the two hex values, for example `validate_palette.js "#f06f6b,#9f9b93" --mode dark --surface "#192330"`.

## Chart colors

| Token | Hex | Use |
| --- | --- | --- |
| `--chart-1` | `#338ced` | Your own stat line. A chart with one series uses this slot. |
| `--chart-2` | `#00a888` | A second series, such as your lane opponent. |
| `--chart-3` | `#e76624` | A third series. |
| `--chart-4` | `#9887ef` | A fourth series. |
| `--chart-5` | `#e24d8b` | A fifth series. |
| `--destructive` | `#f06f6b` | Death markers. |

The five slots are the dataviz skill's validated dark colors. Their order keeps slot 1 and slot 2 apart from the red death marker. Assign slots in order and never skip one.

The dataviz skill's validator checked these colors against the card surface with `node <dataviz skill>/scripts/validate_palette.js "<hex list>" --mode dark --surface "#192330"`.

| Colors | Pairs checked | Result |
| --- | --- | --- |
| `chart-1` to `chart-5` | Neighbors | All checks pass. The closest pair is 12.8 apart for color-blind readers and 19.4 apart in normal vision. |
| `chart-1` to `chart-3` | All pairs | All checks pass, with the same closest pairs. |
| `chart-1`, `chart-2`, death marker | All pairs | All checks pass, with one warning. The red marker and the aqua line are 7.3 apart under protanopia. |
| `chart-1`, death marker | Neighbors | All checks pass. They are 19.8 apart for color-blind readers and 30.3 apart in normal vision. |

The warning means color alone can't tell a death marker from the aqua line. These rules make up for it.

- Draw a death marker as a cross, never as a dot.
- Put death markers only on charts with one or two series.
- Give each chart one y-axis. CS and level use different scales, so they get two charts that share a time axis.
- Draw gridlines in `--border` and axis text in `--muted-foreground`. Labels, values, and legends use text colors, never a series color.
- Keep chart text out of a scaled `viewBox`. At 390 px wide, a 640-unit `viewBox` shrinks a 12 px label to 6 px. Measure the container, or put the labels in HTML.

## Type

The app uses one family, Archivo, loaded with `next/font/google` in `src/app/layout.tsx`. It is a variable font with a width axis from 62% to 125% and a weight axis from 100 to 900. `font-sans` and `font-heading` both use it. `font-mono` is Geist Mono, for code and raw IDs only.

Words use normal width. Numbers from the game use condensed width.

| Class | Size | Line height | Use |
| --- | --- | --- | --- |
| `text-xs` | 12 px | 16 px | Badges, captions, and chart labels |
| `text-sm` | 14 px | 20 px | Secondary text, tables, and the nav |
| `text-base` | 16 px | 24 px | Body text and review text |
| `text-lg` | 18 px | 26 px | The brand and lead text |
| `text-xl` | 21 px | 28 px | Section headings |
| `text-2xl` | 24 px | 32 px | Page titles |
| `text-3xl` | 36 px | 40 px | Stat values |
| `text-4xl` | 48 px | 48 px | Large stat values |
| `text-5xl` | 60 px | 60 px | The last game's KDA |

The sizes follow the traditional typographic scale. They replace Tailwind's defaults for `text-xl` and for `text-3xl` and up, so `text-3xl` is 36 px here, not 30 px.

Game numbers use the `stat-number` utility. It sets condensed width, weight 600, tabular figures, and -0.01em letter spacing.

```tsx
<span className="stat-number text-5xl">5 / 11 / 4</span>
<dd className="stat-number text-3xl">5.83</dd>
```

- Tables get tabular figures from a base rule, so digits line up in columns. Outside a table, add `tabular-nums` to numbers that line up.
- Write a negative number with the minus sign U+2212, as in `−599`, not with a hyphen. Archivo has the glyph.
- Never add a font size named `text-<word>`. The `cn` helper reads every `text-` class that is not a size step as a color, and it drops one of the two classes. Change the scale in the `@theme` block instead.

## Shape

`--radius` is 6 px. A bigger thing gets a bigger radius.

| Class | Radius | Used by |
| --- | --- | --- |
| `rounded-xl` | 8.4 px | Cards |
| `rounded-lg` | 6 px | Buttons, inputs, and the tab track |
| `rounded-md` | 4.8 px | Tab triggers and the nav focus outline |
| `rounded-sm` | 3.6 px | Badges |

Surfaces are flat. A raised surface is a lighter token with a 1 px border, never a shadow or a gradient.

## Page layout

`src/app/layout.tsx` renders a skip link, the nav, and one `<main id="main">`, all inside one `TooltipProvider`. The body is a grid with two rows. The nav takes the first row, and `<main>` fills the rest of the screen.

- Render a `<div>` at the root of a page, never a second `<main>`.
- Use the nav's container on the page root, so the page lines up with the nav's left edge.

  ```tsx
  <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
  ```

- A page that fills the screen, such as `/coach`, gives its root `absolute inset-0 flex flex-col`. `<main>` is `relative`, so that root covers exactly the space below the nav.
- Set a page title with `export const metadata = { title: "Matches" }`. The layout's template turns it into "Matches · LeagueIQ".
- Use `Tooltip` without adding a provider. The layout already has one.

The nav is not sticky. It is one row on wide screens, 53 px tall, and it wraps to two rows on a phone, 97 px tall at 390 px wide. It never scrolls sideways. `currentState(pathname, href)` in `src/lib/nav.ts` sets `aria-current`. It returns `"page"` for an exact match, `"true"` for a page inside a section such as `/matches/NA1_5689987756`, and nothing otherwise. `/` matches only itself. The current link has a 2 px parchment underline drawn as a border, so it still shows in forced-colors mode.

Focus has one style, set in `globals.css`. It is a 2 px `--ring` outline, 2 px out from the element. Don't add `outline-none`. If a component draws its own focus ring, use `outline-hidden`, which keeps an outline in forced-colors mode.

## Components

### Badge

A badge is a label, and it always holds the status word.

```tsx
<Badge variant="defeat">Defeat</Badge>
<Badge variant="watch">Watch</Badge>
```

| Variant | Look | Use |
| --- | --- | --- |
| `victory`, `defeat` | Colored text, 6% color fill, colored border | Game result from `matches.win` |
| `unknown` | Gray text with a dashed border | A `LIVE_` game with no stored result |
| `good`, `watch`, `problem` | Colored text, 6% color fill, colored border | Rule severity 1 to 2, 3, and 4 to 5 |
| `open` | Solid parchment with dark text | The drill being worked on now |
| `accomplished`, `not_accomplished` | Colored text, 6% color fill, colored border | A graded drill |
| `drill_unknown` | Gray text with a dashed border | A drill that could not be graded |
| `default`, `secondary`, `outline`, `destructive`, `ghost`, `link` | shadcn variants in the dark tokens | Anything else |

The drill variants match the `focus_items.status` values, except that `unknown` becomes `drill_unknown`.

Solid parchment marks what is current. That covers the open drill, the selected tab in a default `TabsList`, and the primary button. A colored badge marks an outcome.

### Button

| Variant | Look |
| --- | --- |
| `default` | Solid parchment with dark text |
| `outline` | Transparent with an `--input` border |
| `secondary` | `bg-secondary` |
| `ghost` | No fill until hover |
| `destructive` | Red text and red border, with a 10% red fill on hover |
| `link` | Underlined parchment text |

The sizes are unchanged. Sizes with text use `min-h-*`, so a button can grow when the user enlarges text spacing.

### Tabs

- `TabsList` with the default variant is a segmented control on `bg-muted`. The selected tab is solid parchment.
- `TabsList variant="line"` gives the selected tab a parchment underline.
- Both variants also draw a 2 px bottom border on the selected tab, so the selection shows in forced-colors mode. The border is transparent in the default variant.
- The list scrolls sideways when it is wider than its container, and triggers keep their natural width.

### Card

A card is `bg-card` with a 1 px border and 16 px padding. `size="sm"` uses 12 px. The card does not clip its children, so popovers and sticky children work inside it. `CardTitle` renders a `div`, so put a heading inside it.

```tsx
<CardTitle>
	<h2>Last game</h2>
</CardTitle>
```

## Contrast

`node ui/scripts/check-contrast.mjs` reads the `.dark` block of `globals.css` and checks 84 pairs against WCAG AA. Text needs 4.5:1. Focus rings and input borders need 3:1. All 84 pairs pass, and the script exits with an error if a token change breaks one.

| Text color | On background | On card | On popover | As a badge, worst surface |
| --- | --- | --- | --- | --- |
| `foreground` | 15.13 | 13.70 | 12.36 | |
| `muted-foreground` | 8.16 | 7.39 | 6.67 | |
| `primary` | 12.99 | 11.76 | 10.61 | |
| `victory` | 8.61 | 7.80 | 7.04 | 6.25 |
| `defeat`, `problem`, `not-accomplished`, `destructive` | 5.99 | 5.43 | 4.90 | 4.54 |
| `unknown`, `drill-unknown` | 6.32 | 5.73 | 5.17 | 4.70 |
| `good`, `accomplished` | 9.27 | 8.39 | 7.57 | 6.72 |
| `watch` | 9.48 | 8.58 | 7.74 | 6.90 |

These are the other pairs.

- `primary-foreground` on `primary` is 13.48 for the primary button, the open badge, and the skip link. On button hover it is 10.01.
- `foreground` on `muted`, `secondary`, and `accent` is 12.00, 11.56, and 10.57.
- `muted-foreground` on `muted`, `secondary`, and `accent` is 6.47, 6.23, and 5.70.
- The destructive button on hover over a card is 4.76. The destructive alert's description on a card is 4.64.
- The focus ring is 9.07 to 12.99. The `ring/50` focus halo in `input-group` and `scroll-area` is 4.00 to 4.15. The input border is 3.20 on a card and 3.53 on the page.

## Do and don't

Do these things.

- Use tokens through classes. A page never holds a hex value or a `neutral-*` class.
- Show every status color with its word.
- Make the row the link, not the badge.
- Run `node ui/scripts/check-contrast.mjs` after you change a token.

Don't do these things.

- Don't use a status color for decoration, or a series color for a status.
- Don't put labels in capitals, join page text with middle dots, or end link text with an arrow.
- Don't use `font-mono` for anything except code and raw IDs.
- Don't use dashes in copy. Use a period or a comma.
