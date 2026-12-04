import type { Point } from "@/lib/deaths";

export type WardSpot = { name: string; point: Point };

export const WARD_SPOTS: WardSpot[] = [
  { name: "the bot river mouth", point: { x: 11650, y: 3450 } },
  { name: "the dragon pit entrance", point: { x: 9200, y: 5150 } },
  { name: "the bot-side pixel bush", point: { x: 8900, y: 6100 } },
  { name: "blue's bot tri-bush", point: { x: 10050, y: 2850 } },
  { name: "red's bot tri-bush", point: { x: 12520, y: 5380 } },
  { name: "the bot lane bush", point: { x: 12500, y: 1700 } },
  { name: "the top river mouth", point: { x: 3223, y: 11435 } },
  { name: "the baron pit entrance", point: { x: 5673, y: 9735 } },
  { name: "the top-side pixel bush", point: { x: 5973, y: 8785 } },
  { name: "red's top tri-bush", point: { x: 4823, y: 12035 } },
  { name: "blue's top tri-bush", point: { x: 2353, y: 9505 } },
  { name: "the top lane bush", point: { x: 2373, y: 13185 } },
];

export type Lane = "TOP_LANE" | "MID_LANE" | "BOT_LANE";

export type TowerType =
  "OUTER_TURRET" | "INNER_TURRET" | "BASE_TURRET" | "NEXUS_TURRET";

export type Tower = {
  teamId: number;
  lane: Lane;
  towerType: TowerType;
  point: Point;
};

export const TOWERS: Tower[] = [
  {
    teamId: 100,
    lane: "TOP_LANE",
    towerType: "OUTER_TURRET",
    point: { x: 981, y: 10441 },
  },
  {
    teamId: 100,
    lane: "TOP_LANE",
    towerType: "INNER_TURRET",
    point: { x: 1512, y: 6699 },
  },
  {
    teamId: 100,
    lane: "TOP_LANE",
    towerType: "BASE_TURRET",
    point: { x: 1169, y: 4287 },
  },
  {
    teamId: 100,
    lane: "MID_LANE",
    towerType: "OUTER_TURRET",
    point: { x: 5846, y: 6396 },
  },
  {
    teamId: 100,
    lane: "MID_LANE",
    towerType: "INNER_TURRET",
    point: { x: 5048, y: 4812 },
  },
  {
    teamId: 100,
    lane: "MID_LANE",
    towerType: "BASE_TURRET",
    point: { x: 3651, y: 3696 },
  },
  {
    teamId: 100,
    lane: "BOT_LANE",
    towerType: "OUTER_TURRET",
    point: { x: 10504, y: 1029 },
  },
  {
    teamId: 100,
    lane: "BOT_LANE",
    towerType: "INNER_TURRET",
    point: { x: 6919, y: 1483 },
  },
  {
    teamId: 100,
    lane: "BOT_LANE",
    towerType: "BASE_TURRET",
    point: { x: 4281, y: 1253 },
  },
  {
    teamId: 100,
    lane: "MID_LANE",
    towerType: "NEXUS_TURRET",
    point: { x: 1758, y: 2246 },
  },
  {
    teamId: 100,
    lane: "MID_LANE",
    towerType: "NEXUS_TURRET",
    point: { x: 2177, y: 1807 },
  },
  {
    teamId: 200,
    lane: "TOP_LANE",
    towerType: "OUTER_TURRET",
    point: { x: 4318, y: 13875 },
  },
  {
    teamId: 200,
    lane: "TOP_LANE",
    towerType: "INNER_TURRET",
    point: { x: 7943, y: 13411 },
  },
  {
    teamId: 200,
    lane: "TOP_LANE",
    towerType: "BASE_TURRET",
    point: { x: 10481, y: 13650 },
  },
  {
    teamId: 200,
    lane: "MID_LANE",
    towerType: "OUTER_TURRET",
    point: { x: 8955, y: 8510 },
  },
  {
    teamId: 200,
    lane: "MID_LANE",
    towerType: "INNER_TURRET",
    point: { x: 9767, y: 10113 },
  },
  {
    teamId: 200,
    lane: "MID_LANE",
    towerType: "BASE_TURRET",
    point: { x: 11134, y: 11207 },
  },
  {
    teamId: 200,
    lane: "BOT_LANE",
    towerType: "OUTER_TURRET",
    point: { x: 13861, y: 4516 },
  },
  {
    teamId: 200,
    lane: "BOT_LANE",
    towerType: "INNER_TURRET",
    point: { x: 13327, y: 8226 },
  },
  {
    teamId: 200,
    lane: "BOT_LANE",
    towerType: "BASE_TURRET",
    point: { x: 13624, y: 10572 },
  },
  {
    teamId: 200,
    lane: "MID_LANE",
    towerType: "NEXUS_TURRET",
    point: { x: 13052, y: 12612 },
  },
  {
    teamId: 200,
    lane: "MID_LANE",
    towerType: "NEXUS_TURRET",
    point: { x: 12611, y: 13084 },
  },
];

export const FOUNTAINS: Record<number, Point> = {
  100: { x: 400, y: 400 },
  200: { x: 14340, y: 14390 },
};
