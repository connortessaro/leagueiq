import type { GameRecord, StatFrame } from "@/lib/better-play";
import { one, rows } from "@/lib/db";
import {
  type Frame,
  type Kill,
  LANING_ENDS_MS,
  PATTERN_FEATURES,
  type PatternId,
  habitShare,
  pickContrast,
} from "@/lib/deaths";
import {
  type GameDeaths,
  type Verdict,
  VERDICT_GAMES,
  pickVerdict,
} from "@/lib/verdict";
import type { Features } from "@/lib/goals";
import {
  type MatchResult,
  deathsPer10,
  findCaptureSession,
  gameStartMs,
  matchResult,
} from "@/lib/format";

export type MatchRow = {
  match_id: string;
  match_date: number;
  game_duration: number;
  champion_name: string;
  role: string | null;
  kills: number;
  deaths: number;
  assists: number;
  win: number | null;
  vision_score: number | null;
  game_cs_per_minute: number | null;
  gold_diff_at_15: number | null;
  xp_at_10: number | null;
  level_at_10: number | null;
  cs_at_10: number | null;
  gold_at_10: number | null;
  kill_participation: number | null;
  total_damage_dealt_to_champions: number | null;
  gold_earned: number | null;
  lane_minions_killed: number | null;
  jungle_minions_killed: number | null;
};

export type Match = MatchRow & { result: MatchResult };

export type RuleRow = { rule_name: string; severity: number };

export type ReviewRow = {
  match_id: string;
  review: string;
  focus_rule: string | null;
  focus_text: string | null;
  coach_lines: string | null;
  created_at: number;
};

export type DrillRow = {
  id: number;
  match_id: string | null;
  rule_name: string;
  text: string;
  status: string;
  checked_match_id: string | null;
  created_at: number | null;
  source_champion: string | null;
  source_win: number | null;
  source_date: number | null;
  checked_champion: string | null;
  checked_win: number | null;
  checked_date: number | null;
};

export type CaptureMark = {
  bucket: number;
  game_time: number;
  level: number;
  cs: number;
  kills: number;
  deaths: number;
  assists: number;
};

export type MatchDetail = {
  match: Match;
  rules: RuleRow[];
  features: Features;
  review: ReviewRow | null;
  drillsSet: DrillRow[];
  drillsGraded: DrillRow[];
  marks: CaptureMark[];
};

export type TrendPoint = {
  match_id: string;
  match_date: number;
  champion_name: string;
  result: MatchResult;
  deaths_per_10: number | null;
  cs_per_min: number | null;
  vision_per_min: number | null;
  gold_diff_at_15: number | null;
  xp_at_10: number | null;
};

const MATCH_COLUMNS = `match_id, match_date, game_duration, champion_name, role, kills, deaths,
  assists, win, vision_score, game_cs_per_minute, gold_diff_at_15, xp_at_10, level_at_10,
  cs_at_10, gold_at_10, kill_participation, total_damage_dealt_to_champions, gold_earned,
  lane_minions_killed, jungle_minions_killed`;

const DRILL_SELECT = `SELECT f.id, f.match_id, f.rule_name, f.text, f.status,
    f.checked_match_id, f.created_at,
    source.champion_name AS source_champion,
    source.win AS source_win,
    source.match_date AS source_date,
    checked.champion_name AS checked_champion,
    checked.win AS checked_win,
    checked.match_date AS checked_date
  FROM focus_items f
  LEFT JOIN matches source ON source.match_id = f.match_id
  LEFT JOIN matches checked ON checked.match_id = f.checked_match_id`;

function withResult(row: MatchRow): Match {
  return { ...row, result: matchResult(row.win) };
}

export function recentMatches(limit = 30): Match[] {
  return rows<MatchRow>(
    `SELECT ${MATCH_COLUMNS} FROM matches ORDER BY match_date DESC LIMIT ?`,
    [limit],
  ).map(withResult);
}

export function matchDetail(matchId: string): MatchDetail | null {
  const row = one<MatchRow>(
    `SELECT ${MATCH_COLUMNS} FROM matches WHERE match_id = ?`,
    [matchId],
  );
  if (!row) return null;
  const rules = rows<RuleRow>(
    "SELECT rule_name, severity FROM match_rules WHERE match_id = ? ORDER BY severity DESC, rule_name",
    [matchId],
  );
  const review =
    one<ReviewRow>("SELECT * FROM reviews WHERE match_id = ?", [matchId]) ??
    null;
  const drillsSet = rows<DrillRow>(
    `${DRILL_SELECT} WHERE f.match_id = ? ORDER BY f.id DESC`,
    [matchId],
  );
  const drillsGraded = rows<DrillRow>(
    `${DRILL_SELECT} WHERE f.checked_match_id = ? ORDER BY f.id DESC`,
    [matchId],
  );
  const sessionKeys = rows<{ session_key: string }>(
    "SELECT DISTINCT session_key FROM capture_marks",
  ).map((r) => Number(r.session_key));
  const session = findCaptureSession(
    sessionKeys,
    gameStartMs(row.match_id, row.match_date, row.game_duration),
  );
  const marks =
    session === null
      ? []
      : rows<CaptureMark>(
          `SELECT bucket, game_time, level, cs, kills, deaths, assists
           FROM capture_marks WHERE session_key = ? ORDER BY bucket`,
          [String(session)],
        );
  return {
    match: withResult(row),
    rules,
    features: featuresFor(matchId),
    review,
    drillsSet,
    drillsGraded,
    marks,
  };
}

export type Timeline = GameRecord & { deaths: Kill[] };

export type DeathReview = {
  match: Match;
  timeline: Timeline | null;
  habit: {
    thisGame: number | null;
    best: { match: Match; share: number } | null;
  };
};

type ParticipantRow = {
  participant_id: number;
  puuid: string;
  team_id: number;
  champion_name: string;
  team_position: string;
};

type FrameRow = {
  minute: number;
  participant_id: number;
  x: number;
  y: number;
  current_gold: number;
  level: number;
  health: number;
  health_max: number;
  move_speed: number;
};

type WardRow = {
  timestamp: number;
  participant_id: number;
  ward_type: string | null;
};

type PurchaseRow = {
  timestamp: number;
  participant_id: number;
  item_id: number;
};

type TowerRow = {
  timestamp: number;
  team_id: number;
  lane: string;
  tower_type: string;
  x: number;
  y: number;
};

type KillRow = {
  timestamp: number;
  killer_id: number;
  victim_id: number;
  assisting_ids: string;
  x: number;
  y: number;
};

function timelineStored(): boolean {
  return (
    one(
      "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'participant_frames'",
    ) !== undefined
  );
}

function timelineFor(matchId: string, puuid: string): Timeline | null {
  const participantRows = rows<ParticipantRow>(
    `SELECT participant_id, puuid, team_id, champion_name, team_position
     FROM match_participants WHERE match_id = ? ORDER BY participant_id`,
    [matchId],
  );
  const me = participantRows.find((p) => p.puuid === puuid);
  if (me === undefined) return null;
  const frameRows = rows<FrameRow>(
    `SELECT minute, participant_id, x, y, current_gold, level, health, health_max, move_speed
     FROM participant_frames WHERE match_id = ?`,
    [matchId],
  );
  if (frameRows.length === 0) return null;
  const lastMinute = Math.max(...frameRows.map((p) => p.minute));
  const frames: Frame[] = Array.from({ length: lastMinute + 1 }, () => ({}));
  const stats: StatFrame[] = Array.from({ length: lastMinute + 1 }, () => ({}));
  for (const p of frameRows) {
    frames[p.minute][p.participant_id] = { x: p.x, y: p.y };
    stats[p.minute][p.participant_id] = {
      currentGold: p.current_gold,
      level: p.level,
      health: p.health,
      healthMax: p.health_max,
      moveSpeed: p.move_speed,
    };
  }
  const deaths = rows<KillRow>(
    `SELECT timestamp, killer_id, victim_id, assisting_ids, x, y FROM champion_kills
     WHERE match_id = ? AND victim_id = ? ORDER BY timestamp`,
    [matchId, me.participant_id],
  ).map((k) => ({
    timestamp: k.timestamp,
    killerId: k.killer_id,
    victimId: k.victim_id,
    assistingIds: JSON.parse(k.assisting_ids) as number[],
    position: { x: k.x, y: k.y },
  }));
  return {
    participants: participantRows.map((p) => ({
      participantId: p.participant_id,
      teamId: p.team_id,
      championName: p.champion_name,
      teamPosition: p.team_position,
    })),
    frames,
    stats,
    wards: rows<WardRow>(
      "SELECT timestamp, participant_id, ward_type FROM ward_events WHERE match_id = ? ORDER BY timestamp",
      [matchId],
    ).map((w) => ({
      timestamp: w.timestamp,
      participantId: w.participant_id,
      wardType: w.ward_type,
    })),
    purchases: rows<PurchaseRow>(
      "SELECT timestamp, participant_id, item_id FROM item_purchases WHERE match_id = ? ORDER BY timestamp",
      [matchId],
    ).map((p) => ({
      timestamp: p.timestamp,
      participantId: p.participant_id,
      itemId: p.item_id,
    })),
    towersDown: rows<TowerRow>(
      "SELECT timestamp, team_id, lane, tower_type, x, y FROM towers_destroyed WHERE match_id = ? ORDER BY timestamp",
      [matchId],
    ).map((t) => ({
      timestamp: t.timestamp,
      teamId: t.team_id,
      lane: t.lane,
      towerType: t.tower_type,
      point: { x: t.x, y: t.y },
    })),
    me: me.participant_id,
    deaths,
  };
}

function teamHabit(timeline: Timeline): number | null {
  const myTeam = timeline.participants.find(
    (p) => p.participantId === timeline.me,
  )?.teamId;
  const team = timeline.participants
    .filter((p) => p.teamId === myTeam && p.participantId !== timeline.me)
    .map((p) => p.participantId);
  return habitShare(
    timeline.frames,
    timeline.me,
    team,
    LANING_ENDS_MS / 60_000,
  );
}

function bestOtherHabit(
  matchId: string,
  puuid: string,
  thisGameShare: number | null,
): { match: Match; share: number } | null {
  const others = rows<MatchRow>(
    `SELECT ${MATCH_COLUMNS} FROM matches
     WHERE puuid = ? AND match_id != ? AND substr(match_id, 1, 5) != 'LIVE_'`,
    [puuid, matchId],
  );
  const candidates = others.flatMap((other) => {
    const timeline = timelineFor(other.match_id, puuid);
    const share = timeline === null ? null : teamHabit(timeline);
    return share === null
      ? []
      : [
          {
            id: other.match_id,
            durationSeconds: other.game_duration,
            share,
            match: withResult(other),
          },
        ];
  });
  const best = pickContrast(thisGameShare, candidates);
  return best === null ? null : { match: best.match, share: best.share };
}

export function matchTimeline(
  matchId: string,
): { match: Match; puuid: string; timeline: Timeline | null } | null {
  const row = one<MatchRow & { puuid: string }>(
    `SELECT ${MATCH_COLUMNS}, puuid FROM matches WHERE match_id = ?`,
    [matchId],
  );
  if (!row) return null;
  const { puuid, ...matchRow } = row;
  return {
    match: withResult(matchRow),
    puuid,
    timeline: timelineStored() ? timelineFor(matchId, puuid) : null,
  };
}

export function recentGameDeaths(limit = VERDICT_GAMES): GameDeaths[] {
  const games = rows<{ match_id: string }>(
    `SELECT m.match_id FROM matches m
     WHERE substr(m.match_id, 1, 5) != 'LIVE_'
       AND EXISTS (SELECT 1 FROM features f
                   WHERE f.match_id = m.match_id AND f.puuid = m.puuid
                     AND f.feature_name = ?)
     ORDER BY m.match_date DESC LIMIT ?`,
    [PATTERN_FEATURES.lane, limit],
  );
  return games.map(({ match_id }) => {
    const features = featuresFor(match_id);
    const count = (pattern: PatternId) =>
      features[PATTERN_FEATURES[pattern]] ?? 0;
    return {
      matchId: match_id,
      counts: {
        lane: count("lane"),
        alone: count("alone"),
        outnumbered: count("outnumbered"),
        teamfight: count("teamfight"),
        even: count("even"),
      },
    };
  });
}

export function currentVerdict(): Verdict | null {
  return pickVerdict(recentGameDeaths());
}

export function deathReview(matchId: string): DeathReview | null {
  const found = matchTimeline(matchId);
  if (!found) return null;
  const { match, puuid, timeline } = found;
  if (timeline === null && !timelineStored()) {
    return { match, timeline: null, habit: { thisGame: null, best: null } };
  }
  const thisGame = timeline === null ? null : teamHabit(timeline);
  return {
    match,
    timeline,
    habit: {
      thisGame,
      best: timeline === null ? null : bestOtherHabit(matchId, puuid, thisGame),
    },
  };
}

export function featuresFor(matchId: string): Features {
  const featureRows = rows<{ feature_name: string; value: number }>(
    `SELECT feature_name, SUM(feature_value) AS value
     FROM features WHERE match_id = ? GROUP BY feature_name`,
    [matchId],
  );
  return Object.fromEntries(
    featureRows.map((row) => [row.feature_name, row.value]),
  );
}

export function openDrill(): DrillRow | null {
  return (
    one<DrillRow>(
      `${DRILL_SELECT} WHERE f.status = 'open' ORDER BY f.id DESC LIMIT 1`,
    ) ?? null
  );
}

export function drillHistory(limit = 50): DrillRow[] {
  return rows<DrillRow>(`${DRILL_SELECT} ORDER BY f.id DESC LIMIT ?`, [limit]);
}

export function latestReview(): ReviewRow | null {
  return (
    one<ReviewRow>("SELECT * FROM reviews ORDER BY created_at DESC LIMIT 1") ??
    null
  );
}

export function trendSeries(limit = 20): TrendPoint[] {
  return recentMatches(limit)
    .reverse()
    .map((match) => ({
      match_id: match.match_id,
      match_date: match.match_date,
      champion_name: match.champion_name,
      result: match.result,
      deaths_per_10: deathsPer10(match.deaths, match.game_duration),
      cs_per_min: match.game_cs_per_minute,
      vision_per_min:
        match.vision_score === null || !match.game_duration
          ? null
          : match.vision_score / (match.game_duration / 60),
      gold_diff_at_15: match.gold_diff_at_15,
      xp_at_10: match.xp_at_10,
    }));
}
