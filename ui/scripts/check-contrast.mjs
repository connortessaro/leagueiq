import { readFileSync } from "node:fs";

const css = readFileSync(
  new URL("../src/app/globals.css", import.meta.url),
  "utf8",
);
const darkBlock = css.match(/\.dark\s*\{([\s\S]*?)\n\}/)[1];
const declared = Object.fromEntries(
  [...darkBlock.matchAll(/--([a-z0-9-]+):\s*([^;]+);/g)].map(
    ([, name, value]) => [name, value.trim()],
  ),
);

function oklchToRgb(lightness, chroma, hue) {
  const a = chroma * Math.cos((hue * Math.PI) / 180);
  const b = chroma * Math.sin((hue * Math.PI) / 180);
  const l = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (lightness - 0.0894841775 * a - 1.291485548 * b) ** 3;
  const linear = [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
  return linear.map((channel) => {
    const clamped = Math.min(1, Math.max(0, channel));
    const encoded =
      clamped <= 0.0031308
        ? 12.92 * clamped
        : 1.055 * clamped ** (1 / 2.4) - 0.055;
    return Math.round(encoded * 255) / 255;
  });
}

function color(name) {
  const value = declared[name];
  const alias = value.match(/^var\(--([a-z0-9-]+)\)$/);
  if (alias) return color(alias[1]);
  const [, lightness, chroma, hue] = value.match(
    /^oklch\(([\d.]+) ([\d.]+) ([\d.]+)\)$/,
  );
  return oklchToRgb(Number(lightness), Number(chroma), Number(hue));
}

const toHex = (rgb) =>
  "#" +
  rgb
    .map((channel) =>
      Math.round(channel * 255)
        .toString(16)
        .padStart(2, "0"),
    )
    .join("");
const blend = (top, opacity, bottom) =>
  top.map(
    (channel, index) => channel * opacity + bottom[index] * (1 - opacity),
  );

function luminance(rgb) {
  const [r, g, b] = rgb.map((channel) =>
    channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4,
  );
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(first, second) {
  const [lighter, darker] = [luminance(first), luminance(second)].sort(
    (x, y) => y - x,
  );
  return (lighter + 0.05) / (darker + 0.05);
}

const pairs = [];
const addPair = (label, text, background, minimum) =>
  pairs.push({ label, text, background, minimum });

const surfaces = [
  "background",
  "card",
  "popover",
  "muted",
  "secondary",
  "accent",
];
for (const ink of ["foreground", "muted-foreground"]) {
  for (const surface of surfaces)
    addPair(`${ink} on ${surface}`, color(ink), color(surface), 4.5);
}
addPair(
  "primary-foreground on primary",
  color("primary-foreground"),
  color("primary"),
  4.5,
);
addPair(
  "primary-foreground on primary/85 (button hover)",
  color("primary-foreground"),
  blend(color("primary"), 0.85, color("background")),
  4.5,
);
addPair(
  "primary-foreground on open badge",
  color("primary-foreground"),
  color("open"),
  4.5,
);
for (const surface of ["background", "card"]) {
  addPair(
    `primary link text on ${surface}`,
    color("primary"),
    color(surface),
    4.5,
  );
  addPair(
    `destructive text on ${surface}`,
    color("destructive"),
    color(surface),
    4.5,
  );
  addPair(
    `destructive text on destructive/10 over ${surface}`,
    color("destructive"),
    blend(color("destructive"), 0.1, color(surface)),
    4.5,
  );
}
addPair(
  "alert description (destructive/90) on card",
  blend(color("destructive"), 0.9, color("card")),
  color("card"),
  4.5,
);

const statusColors = [
  "victory",
  "defeat",
  "unknown",
  "good",
  "watch",
  "problem",
  "accomplished",
  "not-accomplished",
  "drill-unknown",
];
for (const status of statusColors) {
  for (const surface of ["background", "card", "popover"]) {
    addPair(
      `${status} badge on ${surface}`,
      color(status),
      blend(color(status), 0.06, color(surface)),
      4.5,
    );
    addPair(`${status} text on ${surface}`, color(status), color(surface), 4.5);
  }
}

for (const surface of ["background", "card", "popover", "accent"]) {
  addPair(
    `focus ring vs ${surface} (non-text)`,
    color("ring"),
    color(surface),
    3,
  );
}
for (const surface of ["background", "card"]) {
  addPair(
    `ring/50 halo vs ${surface} (non-text)`,
    blend(color("ring"), 0.5, color(surface)),
    color(surface),
    3,
  );
  addPair(
    `input border vs ${surface} (non-text)`,
    color("input"),
    color(surface),
    3,
  );
}

let failures = 0;
for (const { label, text, background, minimum } of pairs) {
  const ratio = contrast(text, background);
  const passed = ratio >= minimum;
  if (!passed) failures += 1;
  console.log(
    `${passed ? "PASS" : "FAIL"}  ${ratio.toFixed(2).padStart(5)}:1  need ${minimum}  ${label}  ${toHex(text)} on ${toHex(background)}`,
  );
}
console.log(`\n${pairs.length} pairs, ${failures} below WCAG AA`);
process.exit(failures ? 1 : 0);
