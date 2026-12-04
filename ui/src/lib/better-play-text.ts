import type { MapSide, Step } from "@/lib/better-play";
import { gameClock } from "@/lib/chart";
import { PATTERNS } from "@/lib/deaths";
import type { Lane, TowerType } from "@/lib/map-spots";

const LANE_NAME: Record<Lane, string> = {
  TOP_LANE: "top",
  MID_LANE: "mid",
  BOT_LANE: "bot",
};

const TOWER_NAME: Record<TowerType, string> = {
  OUTER_TURRET: "outer",
  INNER_TURRET: "inner",
  BASE_TURRET: "inhibitor",
  NEXUS_TURRET: "nexus",
};

function at(minute: number) {
  return gameClock(minute * 60);
}

function onSide(side: MapSide) {
  return side === "mid" ? "in mid lane" : `on the ${side} side`;
}

export function stepText(step: Step): string {
  switch (step.kind) {
    case "back":
      return `Back at ${at(step.minute)}. You had ${Math.round(step.healthShare * 100)}% health and ${step.gold.toLocaleString("en-US")} gold to spend.`;
    case "jungler": {
      const now = `By ${at(step.nowMinute)} ${step.championName} was in the ${step.nowRegion}, ${step.secondsAway} seconds of walking from you.`;
      if (step.seenOtherSide === null) return now;
      return `At ${at(step.seenOtherSide.minute)} ${step.championName} was ${onSide(step.seenOtherSide.side)}. ${now} A jungler seen on one side often shows up on the other side next.`;
    }
    case "ward":
      return `Ward ${step.spot.name} before ${at(step.minute)}. ${step.killerName} came in that way, so a ward there shows ${step.killerName} about ${step.warningSeconds} seconds before reaching you.`;
    case "level":
      return `${step.championName} was level ${step.theirLevel} and you were level ${step.yourLevel}. Don't trade until you catch up.`;
    case "retreat":
      return `Play next to your ${LANE_NAME[step.tower.lane]} ${TOWER_NAME[step.tower.towerType]} tower until the enemy jungler shows somewhere else.`;
    case "rule":
      return PATTERNS[step.pattern].rule;
  }
}
