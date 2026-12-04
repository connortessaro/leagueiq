import {
  type DeathView,
  type Frame,
  type Kill,
  type Participant,
  type PatternId,
  type Point,
  type Region,
  PATH_MINUTES,
  distance,
  mapRegion,
} from "@/lib/deaths";
import {
  FOUNTAINS,
  TOWERS,
  type Tower,
  type WardSpot,
  WARD_SPOTS,
} from "@/lib/map-spots";

export type PlayerStats = {
  currentGold: number;
  level: number;
  health: number;
  healthMax: number;
  moveSpeed: number;
};

export type StatFrame = Record<number, PlayerStats>;

export type WardEvent = {
  timestamp: number;
  participantId: number;
  wardType: string | null;
};

export type ItemPurchase = {
  timestamp: number;
  participantId: number;
  itemId: number;
};

export type TowerDown = {
  timestamp: number;
  teamId: number;
  lane: string;
  towerType: string;
  point: Point;
};

export type GameRecord = {
  participants: Participant[];
  frames: Frame[];
  stats: StatFrame[];
  wards: WardEvent[];
  purchases: ItemPurchase[];
  towersDown: TowerDown[];
  me: number;
};

export type MapSide = "top" | "mid" | "bot";

export type Step =
  | { kind: "back"; minute: number; healthShare: number; gold: number }
  | {
      kind: "jungler";
      championName: string;
      seenOtherSide: { minute: number; side: MapSide } | null;
      nowMinute: number;
      nowSide: MapSide;
      nowRegion: Region;
      secondsAway: number;
    }
  | {
      kind: "ward";
      spot: WardSpot;
      minute: number;
      killerName: string;
      warningSeconds: number;
    }
  | {
      kind: "level";
      championName: string;
      theirLevel: number;
      yourLevel: number;
    }
  | { kind: "retreat"; tower: Tower }
  | { kind: "rule"; pattern: PatternId };

export type Track = {
  participantId: number;
  championName: string;
  isKiller: boolean;
  isJungler: boolean;
  points: { minute: number; point: Point }[];
};

export type BetterPlay = {
  you: { gold: number; healthShare: number; level: number } | null;
  killers: { championName: string; level: number | null }[];
  tracks: Track[];
  ward: { spot: WardSpot; warningSeconds: number } | null;
  retreat: Tower | null;
  wardsInLastMinute: number;
  controlWardsBought: number;
  steps: Step[];
};

export const LOW_HEALTH_SHARE = 0.5;
export const JUNGLER_CLOSE_SECONDS = 20;
export const WARD_REACH_UNITS = 3000;
export const WARD_COVER_UNITS = 1500;
export const BEHIND_YOU_UNITS = 1000;
export const TOWER_MATCH_UNITS = 300;
export const CONTROL_WARD_ITEM_ID = 2055;
export const MAX_STEPS = 3;

const MINUTE_MS = 60_000;

export function mapSide(point: Point): MapSide {
  if (mapRegion(point) === "mid lane") return "mid";
  return point.y > point.x ? "top" : "bot";
}

function distanceToSegment(point: Point, start: Point, end: Point): number {
  const dx = end.x - start.x;
  const dy = end.y - start.y;
  const lengthSquared = dx * dx + dy * dy;
  if (lengthSquared === 0) return distance(point, start);
  const along =
    ((point.x - start.x) * dx + (point.y - start.y) * dy) / lengthSquared;
  const t = Math.max(0, Math.min(1, along));
  return distance(point, { x: start.x + t * dx, y: start.y + t * dy });
}

function participantOf(game: GameRecord, participantId: number) {
  return game.participants.find((p) => p.participantId === participantId);
}

const SHARED_LANES: Record<string, string[]> = {
  BOTTOM: ["BOTTOM", "UTILITY"],
  UTILITY: ["BOTTOM", "UTILITY"],
};

function isLaneOpponent(me: Participant, enemy: Participant): boolean {
  if (enemy.teamPosition === "" || enemy.teamPosition === "JUNGLE") return false;
  const lanes = SHARED_LANES[me.teamPosition] ?? [me.teamPosition];
  return lanes.includes(enemy.teamPosition);
}

function chooseWard(
  myPoint: Point,
  killerFrom: Point,
  deathPoint: Point,
  killerSpeed: number,
): { spot: WardSpot; warningSeconds: number } | null {
  const candidates = WARD_SPOTS.filter(
    (spot) => distance(spot.point, myPoint) <= WARD_REACH_UNITS,
  )
    .map((spot) => ({
      spot,
      offLine: distanceToSegment(spot.point, killerFrom, deathPoint),
    }))
    .filter((candidate) => candidate.offLine <= WARD_COVER_UNITS)
    .toSorted((a, b) => a.offLine - b.offLine);
  const best = candidates[0];
  if (best === undefined) return null;
  return {
    spot: best.spot,
    warningSeconds: Math.round(
      distance(best.spot.point, deathPoint) / killerSpeed,
    ),
  };
}

function chooseRetreat(
  game: GameRecord,
  teamId: number,
  myPoint: Point,
  timestamp: number,
): Tower | null {
  const fountain = FOUNTAINS[teamId];
  const fallen = game.towersDown.filter((down) => down.timestamp < timestamp);
  const standing = TOWERS.filter(
    (tower) =>
      tower.teamId === teamId &&
      !fallen.some(
        (down) =>
          down.teamId === tower.teamId &&
          distance(down.point, tower.point) <= TOWER_MATCH_UNITS,
      ),
  );
  const myDistanceHome = distance(myPoint, fountain);
  const behind = standing.filter(
    (tower) =>
      distance(tower.point, fountain) < myDistanceHome - BEHIND_YOU_UNITS,
  );
  return (
    behind.toSorted(
      (a, b) => distance(a.point, myPoint) - distance(b.point, myPoint),
    )[0] ?? null
  );
}

export function betterPlay(
  death: Kill,
  view: DeathView,
  game: GameRecord,
): BetterPlay {
  const minute = view.beforeMinute;
  const frame = game.frames[minute] ?? {};
  const stats = game.stats[minute] ?? {};
  const me = participantOf(game, game.me);
  const myPoint = frame[game.me];
  const myStats = stats[game.me];
  const enemiesInvolved = view.diagnosis.enemiesInvolved;
  const enemyJungler = game.participants.find(
    (p) =>
      p.teamId !== me?.teamId &&
      p.teamPosition === "JUNGLE" &&
      enemiesInvolved.includes(p.participantId),
  );
  const killerId = enemiesInvolved.includes(death.killerId)
    ? death.killerId
    : enemiesInvolved[0];

  const trackedIds = [
    ...new Set([
      ...enemiesInvolved,
      ...(enemyJungler ? [enemyJungler.participantId] : []),
    ]),
  ];
  const firstMinute = Math.max(0, minute - PATH_MINUTES);
  const tracks: Track[] = trackedIds.map((participantId) => {
    const points = [];
    for (let m = firstMinute; m <= minute; m += 1) {
      const point = game.frames[m]?.[participantId];
      if (point) points.push({ minute: m, point });
    }
    return {
      participantId,
      championName:
        participantOf(game, participantId)?.championName ?? "Unknown",
      isKiller: participantId === killerId,
      isJungler: participantId === enemyJungler?.participantId,
      points,
    };
  });

  const you = myStats
    ? {
        gold: myStats.currentGold,
        healthShare: myStats.health / myStats.healthMax,
        level: myStats.level,
      }
    : null;

  const killers = enemiesInvolved.map((id) => ({
    championName: participantOf(game, id)?.championName ?? "Unknown",
    level: stats[id]?.level ?? null,
  }));

  const killerFrom = killerId === undefined ? undefined : frame[killerId];
  const killerSpeed =
    killerId === undefined ? undefined : stats[killerId]?.moveSpeed;
  const killer =
    killerId === undefined ? undefined : participantOf(game, killerId);
  const killedByLaneOpponent =
    me !== undefined && killer !== undefined && isLaneOpponent(me, killer);
  const ward =
    myPoint && killerFrom && killerSpeed && !killedByLaneOpponent
      ? chooseWard(myPoint, killerFrom, view.deathPoint, killerSpeed)
      : null;

  const retreat =
    me && myPoint
      ? chooseRetreat(game, me.teamId, myPoint, death.timestamp)
      : null;

  const steps: Step[] = [];
  const lowHealth = you !== null && you.healthShare < LOW_HEALTH_SHARE;
  if (you && lowHealth) {
    steps.push({
      kind: "back",
      minute,
      healthShare: you.healthShare,
      gold: you.gold,
    });
  }

  if (view.diagnosis.pattern === "lane" && you) {
    const leader = killers
      .filter((k) => k.level !== null && k.level > you.level)
      .toSorted((a, b) => (b.level ?? 0) - (a.level ?? 0))[0];
    if (leader && leader.level !== null) {
      steps.push({
        kind: "level",
        championName: leader.championName,
        theirLevel: leader.level,
        yourLevel: you.level,
      });
    }
  }

  const junglerPoint = enemyJungler
    ? frame[enemyJungler.participantId]
    : undefined;
  const junglerSpeed = enemyJungler
    ? stats[enemyJungler.participantId]?.moveSpeed
    : undefined;
  const junglerClose =
    enemyJungler !== undefined &&
    junglerPoint !== undefined &&
    junglerSpeed !== undefined &&
    myPoint !== undefined &&
    distance(junglerPoint, myPoint) / junglerSpeed <= JUNGLER_CLOSE_SECONDS;
  if (junglerClose) {
    const nowSide = mapSide(junglerPoint);
    let seenOtherSide: { minute: number; side: MapSide } | null = null;
    for (let m = minute - 1; m >= Math.max(1, firstMinute); m -= 1) {
      const earlier = game.frames[m]?.[enemyJungler.participantId];
      if (earlier && mapSide(earlier) !== nowSide) {
        seenOtherSide = { minute: m, side: mapSide(earlier) };
        break;
      }
    }
    steps.push({
      kind: "jungler",
      championName: enemyJungler.championName,
      seenOtherSide,
      nowMinute: minute,
      nowSide,
      nowRegion: mapRegion(junglerPoint),
      secondsAway: Math.round(distance(junglerPoint, myPoint) / junglerSpeed),
    });
  }

  if (ward && killerId !== undefined) {
    steps.push({
      kind: "ward",
      spot: ward.spot,
      minute,
      killerName: participantOf(game, killerId)?.championName ?? "Unknown",
      warningSeconds: ward.warningSeconds,
    });
  }

  if (!lowHealth && junglerClose && retreat) {
    steps.push({ kind: "retreat", tower: retreat });
  }

  if (steps.length === 0) {
    steps.push({ kind: "rule", pattern: view.diagnosis.pattern });
  }

  const before = (timestamp: number) => timestamp < death.timestamp;
  return {
    you,
    killers,
    tracks,
    ward,
    retreat,
    wardsInLastMinute: game.wards.filter(
      (w) =>
        w.participantId === game.me &&
        before(w.timestamp) &&
        w.timestamp >= death.timestamp - MINUTE_MS,
    ).length,
    controlWardsBought: game.purchases.filter(
      (p) =>
        p.participantId === game.me &&
        p.itemId === CONTROL_WARD_ITEM_ID &&
        before(p.timestamp),
    ).length,
    steps: steps.slice(0, MAX_STEPS),
  };
}
