import { gameClock, scaleLinear } from "@/lib/chart";

export type Point = { x: number; y: number };

export type Participant = {
  participantId: number;
  teamId: number;
  championName: string;
  teamPosition: string;
};

export type Frame = Record<number, Point>;

export type Kill = {
  timestamp: number;
  killerId: number;
  victimId: number;
  assistingIds: number[];
  position: Point;
};

export type PatternId = "lane" | "alone" | "outnumbered" | "teamfight" | "even";

export type Pattern = { name: string; rule: string };

export const PATTERNS: Record<PatternId, Pattern> = {
  lane: {
    name: "Lane death",
    rule: "Respect the enemy's level and summoner spells. Trade when they use cooldowns.",
  },
  alone: {
    name: "Caught alone",
    rule: "Stay within reach of a teammate unless you can see where the enemy jungler is.",
  },
  outnumbered: {
    name: "Outnumbered",
    rule: "Back off when you can see fewer allies than enemies.",
  },
  teamfight: {
    name: "Teamfight",
    rule: "Stay behind your frontline and hit the closest target.",
  },
  even: {
    name: "Lost an even fight",
    rule: "Take even fights only when you are ahead in items or levels, or their key spell is down.",
  },
};

export const PATTERN_ORDER: PatternId[] = [
  "lane",
  "alone",
  "outnumbered",
  "teamfight",
  "even",
];

export const PATTERN_FEATURES: Record<PatternId, string> = {
  lane: "lane_deaths",
  alone: "caught_alone_deaths",
  outnumbered: "outnumbered_deaths",
  teamfight: "teamfight_deaths",
  even: "even_fight_deaths",
};

export const TEAMMATE_NEAR_SHARE = "teammate_near_share";

export const NEARBY_UNITS = 2000;
export const LANING_ENDS_MS = 14 * 60_000;
export const LANE_DEATH_MAX_ENEMIES = 2;
export const TEAMFIGHT_MIN_ALLIES = 2;
export const TEAMFIGHT_MIN_ENEMIES = 3;
export const PATH_MINUTES = 3;

const MINUTE_MS = 60_000;

export type Region =
  | "blue base"
  | "red base"
  | "top lane"
  | "mid lane"
  | "bot lane"
  | "river"
  | "top side jungle"
  | "bot side jungle";

const LANES: Region[] = ["top lane", "mid lane", "bot lane"];

const BLUE_BASE_EDGE = 4900;
const RED_BASE_EDGE = 9900;
const SIDE_LANE_WIDTH = 2100;
const FAR_SIDE_LANE_START = 12700;
const MID_LANE_HALF_WIDTH = 1200;
const RIVER_CENTER_SUM = 14800;
const RIVER_HALF_WIDTH = 1300;

export function mapRegion({ x, y }: Point): Region {
  if (x < BLUE_BASE_EDGE && y < BLUE_BASE_EDGE) return "blue base";
  if (x > RED_BASE_EDGE && y > RED_BASE_EDGE) return "red base";
  if (Math.abs(x - y) < MID_LANE_HALF_WIDTH) return "mid lane";
  if (x < SIDE_LANE_WIDTH || y > FAR_SIDE_LANE_START) return "top lane";
  if (y < SIDE_LANE_WIDTH || x > FAR_SIDE_LANE_START) return "bot lane";
  if (Math.abs(x + y - RIVER_CENTER_SUM) < RIVER_HALF_WIDTH) return "river";
  return y > x ? "top side jungle" : "bot side jungle";
}

export const MINIMAP_BOUNDS = {
  min: { x: -120, y: -120 },
  max: { x: 14870, y: 14980 },
};

const leftPercent = scaleLinear(
  [MINIMAP_BOUNDS.min.x, MINIMAP_BOUNDS.max.x],
  [0, 100],
);
const topPercent = scaleLinear(
  [MINIMAP_BOUNDS.min.y, MINIMAP_BOUNDS.max.y],
  [100, 0],
);

export function mapPercent(point: Point): { left: number; top: number } {
  return { left: leftPercent(point.x), top: topPercent(point.y) };
}

export function distance(a: Point, b: Point): number {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

export type NearestAlly = { participantId: number; distance: number };

export type Diagnosis = {
  pattern: PatternId;
  region: Region;
  enemiesInvolved: number[];
  alliesNearby: number[];
  enemiesNearby: number[];
  nearestAlly: NearestAlly | null;
};

function teamOf(participants: Participant[], participantId: number) {
  return participants.find((p) => p.participantId === participantId)?.teamId;
}

function pickPattern(
  timestamp: number,
  region: Region,
  allies: number,
  enemies: number,
): PatternId {
  if (
    timestamp < LANING_ENDS_MS &&
    LANES.includes(region) &&
    enemies <= LANE_DEATH_MAX_ENEMIES
  )
    return "lane";
  if (enemies > allies + 1) return "outnumbered";
  if (allies === 0 && enemies >= 1) return "alone";
  if (allies >= TEAMFIGHT_MIN_ALLIES && enemies >= TEAMFIGHT_MIN_ENEMIES)
    return "teamfight";
  return "even";
}

export function diagnoseDeath(
  death: Kill,
  frame: Frame,
  participants: Participant[],
): Diagnosis {
  const myTeam = teamOf(participants, death.victimId);
  const others = participants.filter(
    (p) => p.participantId !== death.victimId && frame[p.participantId],
  );
  const withDistance = others.map((p) => ({
    participantId: p.participantId,
    isAlly: p.teamId === myTeam,
    distance: distance(frame[p.participantId], death.position),
  }));
  const allies = withDistance.filter((p) => p.isAlly);
  const nearby = (p: { distance: number }) => p.distance <= NEARBY_UNITS;
  const alliesNearby = allies.filter(nearby).map((p) => p.participantId);
  const enemiesNearby = withDistance
    .filter((p) => !p.isAlly && nearby(p))
    .map((p) => p.participantId);
  const enemiesInvolved = [death.killerId, ...death.assistingIds].filter(
    (id) => {
      const team = teamOf(participants, id);
      return team !== undefined && team !== myTeam;
    },
  );
  const closest = allies.toSorted((a, b) => a.distance - b.distance)[0];
  const region = mapRegion(death.position);
  return {
    pattern: pickPattern(
      death.timestamp,
      region,
      alliesNearby.length,
      enemiesInvolved.length,
    ),
    region,
    enemiesInvolved,
    alliesNearby,
    enemiesNearby,
    nearestAlly: closest
      ? { participantId: closest.participantId, distance: closest.distance }
      : null,
  };
}

export function habitShare(
  frames: Frame[],
  me: number,
  team: number[],
  fromMinute: number,
): number | null {
  const minutes = frames.slice(fromMinute).filter((frame) => frame[me]);
  if (minutes.length === 0) return null;
  const withTeammate = minutes.filter((frame) =>
    team.some(
      (id) => frame[id] && distance(frame[id], frame[me]) <= NEARBY_UNITS,
    ),
  );
  return withTeammate.length / minutes.length;
}

export type Side = "me" | "ally" | "enemy";

export type MapPlayer = {
  participantId: number;
  championName: string;
  side: Side;
  point: Point;
};

export type Attacker = {
  participantId: number;
  championName: string;
  from: Point;
};

export type DeathView = {
  timestamp: number;
  beforeMinute: number;
  secondsBefore: number;
  diagnosis: Diagnosis;
  deathPoint: Point;
  path: Point[];
  players: MapPlayer[];
  playersAtDeath: MapPlayer[];
  attackers: Attacker[];
  nearestAlly: (MapPlayer & { distance: number }) | null;
};

export function positionsAt(frames: Frame[], timestamp: number): Frame {
  const minute = Math.floor(timestamp / MINUTE_MS);
  const start = frameAt(frames, minute);
  const end = frames[minute + 1];
  if (end === undefined) return start;
  const share = (timestamp - minute * MINUTE_MS) / MINUTE_MS;
  const moment: Frame = {};
  for (const [id, from] of Object.entries(start)) {
    const to = end[Number(id)];
    moment[Number(id)] = to
      ? { x: from.x + (to.x - from.x) * share, y: from.y + (to.y - from.y) * share }
      : from;
  }
  return moment;
}

function frameAt(frames: Frame[], minute: number): Frame {
  return frames[Math.max(0, Math.min(minute, frames.length - 1))] ?? {};
}

function championOf(participants: Participant[], participantId: number) {
  return (
    participants.find((p) => p.participantId === participantId)?.championName ??
    "Unknown"
  );
}

export function deathView(
  death: Kill,
  frames: Frame[],
  participants: Participant[],
  me: number,
): DeathView {
  const beforeMinute = Math.floor(death.timestamp / MINUTE_MS);
  const moment = positionsAt(frames, death.timestamp);
  const before = frameAt(frames, beforeMinute);
  const myTeam = teamOf(participants, me);
  const diagnosis = diagnoseDeath(death, moment, participants);
  const sideOf = (p: Participant): Side =>
    p.participantId === me ? "me" : p.teamId === myTeam ? "ally" : "enemy";

  const path: Point[] = [];
  for (
    let minute = Math.max(1, beforeMinute - PATH_MINUTES);
    minute <= beforeMinute;
    minute += 1
  ) {
    const point = frameAt(frames, minute)[me];
    if (point) path.push(point);
  }

  const players = participants
    .filter((p) => before[p.participantId])
    .map((p) => ({
      participantId: p.participantId,
      championName: p.championName,
      side: sideOf(p),
      point: before[p.participantId],
    }));

  const playersAtDeath = participants
    .filter((p) => p.participantId === me || moment[p.participantId])
    .map((p) => ({
      participantId: p.participantId,
      championName: p.championName,
      side: sideOf(p),
      point: p.participantId === me ? death.position : moment[p.participantId],
    }));

  const attackers = diagnosis.enemiesInvolved
    .filter((id) => moment[id])
    .map((id) => ({
      participantId: id,
      championName: championOf(participants, id),
      from: moment[id],
    }));

  const ally = diagnosis.nearestAlly;
  return {
    timestamp: death.timestamp,
    beforeMinute,
    secondsBefore: Math.round((death.timestamp - beforeMinute * MINUTE_MS) / 1000),
    diagnosis,
    deathPoint: death.position,
    path,
    players,
    playersAtDeath,
    attackers,
    nearestAlly: ally
      ? {
          participantId: ally.participantId,
          championName: championOf(participants, ally.participantId),
          side: "ally",
          point: moment[ally.participantId],
          distance: ally.distance,
        }
      : null,
  };
}

export type PatternCount = { pattern: PatternId; count: number };

export function patternCounts(patterns: PatternId[]): PatternCount[] {
  return PATTERN_ORDER.map((pattern) => ({
    pattern,
    count: patterns.filter((p) => p === pattern).length,
  }))
    .filter((entry) => entry.count > 0)
    .toSorted((a, b) => b.count - a.count);
}

const NAMES = new Intl.ListFormat("en", { type: "conjunction" });

function roundedUnits(units: number): string {
  return (Math.round(units / 100) * 100).toLocaleString("en-US");
}

export function deathFacts(view: DeathView): string {
  const names = view.attackers.map((a) => a.championName);
  const who =
    names.length === 0
      ? "Killed by minions or a tower"
      : names.length === 1
        ? `Killed solo by ${names[0]}`
        : `Killed by ${NAMES.format(names)}`;
  const where = `${who} at ${gameClock(view.timestamp / 1000)} in the ${view.diagnosis.region}.`;
  const ally = view.nearestAlly;
  if (ally === null) return `${where} No teammate position was recorded.`;
  return `${where} Nearest teammate, ${ally.championName}, about ${roundedUnits(ally.distance)} units away.`;
}

export const CONTRAST_MIN_SECONDS = 25 * 60;

export type ContrastCandidate = { id: string; durationSeconds: number; share: number };

export function pickContrast<T extends ContrastCandidate>(
  thisGameShare: number | null,
  candidates: T[],
): T | null {
  if (thisGameShare === null) return null;
  const long = candidates.filter((game) => game.durationSeconds >= CONTRAST_MIN_SECONDS);
  const best = long.reduce<T | null>((top, game) => (top === null || game.share > top.share ? game : top), null);
  return best !== null && best.share > thisGameShare ? best : null;
}
