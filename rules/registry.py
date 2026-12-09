from dataclasses import dataclass
from typing import Callable

from analysis.death_patterns import (
    PATTERN_FEATURES,
    PATTERN_ORDER,
    PATTERNS,
    TEAMMATE_NEAR_SHARE,
)
from rules.types import RuleType


@dataclass(frozen=True)
class RuleFamily:
    key: str
    feature_name: str
    focus_rules: tuple[str, ...]
    score: Callable[[float], RuleType]
    live: Callable | None


def score_levels(value: float) -> RuleType:
    if value >= 7:
        return RuleType(
            "Good Early Levels", "Player hit a strong level at 10 minutes.", 1
        )
    if value >= 6:
        return RuleType(
            "Decent Early Levels", "Player had an average level at 10 minutes.", 2
        )
    return RuleType(
        "Poor Early Levels", "Player was behind on levels at 10 minutes.", 4
    )


def live_levels(game_time: float, me: dict, context: dict) -> str | None:
    level = me.get("level") or 0
    minutes = game_time / 60
    expected = {5: 5, 10: 7, 15: 9, 20: 11}
    marks_reached = [
        mark_minutes for mark_minutes in expected if minutes >= mark_minutes
    ]
    if not marks_reached:
        return None
    target = expected[max(marks_reached)]
    if level >= target - 1:
        return None
    return (
        f"Drill check (levels): you are level {level} at "
        f"{minutes:.0f} min, target {target}. Sit in XP range; "
        "don't leave the wave."
    )


def score_cs(value: float) -> RuleType:
    if value >= 70:
        return RuleType(
            "Good Early CS", "Player had good creep score at 10 minutes.", 1
        )
    if value >= 50:
        return RuleType(
            "Decent Early CS", "Player had average creep score at 10 minutes.", 2
        )
    return RuleType("Poor Early CS", "Player had poor creep score at 10 minutes.", 4)


def live_cs(game_time: float, me: dict, context: dict) -> str | None:
    cs = (me.get("scores") or {}).get("creepScore") or 0
    minutes = game_time / 60
    targets = {5: 30, 10: 60, 15: 95, 20: 130}
    marks_reached = [
        mark_minutes for mark_minutes in targets if minutes >= mark_minutes
    ]
    if not marks_reached:
        return None
    latest_mark = max(marks_reached)
    target = targets[latest_mark]
    if cs >= target * 0.7:
        return None
    return (
        f"Drill check (CS): {cs} CS at {minutes:.0f} min, "
        f"on pace for under {target} at {latest_mark}. "
        "Take the wave before roaming."
    )


WARD_ITEM_ID = 2055


def live_vision(game_time: float, me: dict, context: dict) -> str | None:
    if game_time / 60 < 8:
        return None
    items = me.get("items") or []
    has_control_ward = any(
        item.get("itemID") == WARD_ITEM_ID for item in items if isinstance(item, dict)
    )
    if not has_control_ward:
        return "Drill check (vision): no control ward on you. Buy one on this back."
    return None


def score_vision_per_min(value: float) -> RuleType:
    if value >= 1.6:
        return RuleType(
            "Excellent Vision Control",
            "Player had excellent vision score per minute.",
            1,
        )
    if value >= 1.2:
        return RuleType(
            "Good Vision Control", "Player had good vision score per minute.", 2
        )
    if value >= 0.6:
        return RuleType(
            "Average Vision Control", "Player had average vision score per minute.", 3
        )
    if value >= 0.4:
        return RuleType(
            "Poor Vision Control", "Player had poor vision score per minute.", 4
        )
    return RuleType(
        "Very Poor Vision Control", "Player had very poor vision score per minute.", 5
    )


def live_deaths(game_time: float, me: dict, context: dict) -> str | None:
    death_events = context.get("death_events", 0)
    if game_time / 60 >= 10 or death_events < 2:
        return None
    return (
        "Drill check (survival): 2 deaths before 10 min. "
        "Play off your wave; let the wave come to you."
    )


def score_deaths(count: float) -> RuleType:
    if count > 1:
        return RuleType(
            "Early Deaths", "Player died more than once in the early game.", 4
        )
    return RuleType("Early Death", "Player died once in the early game.", 3)


MANY_DEATHS_PER_10_MIN = 2.5


def live_total_deaths(game_time: float, me: dict, context: dict) -> str | None:
    minutes = game_time / 60
    if minutes < 10:
        return None
    deaths = int((me.get("scores") or {}).get("deaths") or 0)
    pace = deaths * 10 / minutes
    if pace < MANY_DEATHS_PER_10_MIN:
        return None
    return (
        f"Drill check (deaths): {deaths} deaths at {minutes:.0f} min, "
        f"{pace:.1f} per 10 min. Stay behind your frontline and "
        "do not step up without vision."
    )


def score_deaths_per_10_min(value: float) -> RuleType:
    if value < 1.5:
        return RuleType(
            "Few Deaths", "Player died rarely for the length of the game.", 1
        )
    if value < MANY_DEATHS_PER_10_MIN:
        return RuleType("Average Deaths", "Player had an average number of deaths.", 2)
    if value < 3.5:
        return RuleType("Many Deaths", "Player died often across the game.", 4)
    return RuleType("Too Many Deaths", "Player died far too often across the game.", 5)


def pattern_rule_names(pattern: str) -> tuple[str, str, str]:
    name = PATTERNS[pattern].name
    return (f"{name}: no deaths", f"{name}: 1 death", f"{name}: 2+ deaths")


def pattern_death_scorer(pattern: str) -> Callable[[float], RuleType]:
    no_deaths, one_death, many_deaths = pattern_rule_names(pattern)
    name = PATTERNS[pattern].name

    def score(count: float) -> RuleType:
        if count >= 2:
            return RuleType(
                many_deaths, f"Player died {count:.0f} times this way: {name}.", 4
            )
        if count >= 1:
            return RuleType(one_death, f"Player died once this way: {name}.", 2)
        return RuleType(no_deaths, f"Player never died this way: {name}.", 1)

    return score


def score_teammate_near_share(share: float) -> RuleType:
    if share >= 0.8:
        return RuleType(
            "Stays near your team",
            "Player had a teammate within reach in most minutes after 14:00.",
            1,
        )
    if share >= 0.65:
        return RuleType(
            "Sometimes away from your team",
            "Player was away from every teammate in some minutes after 14:00.",
            2,
        )
    return RuleType(
        "Often away from your team",
        "Player was away from every teammate in many minutes after 14:00.",
        4,
    )


TIMELINE_FAMILIES = (
    *(
        RuleFamily(
            key=PATTERN_FEATURES[pattern],
            feature_name=PATTERN_FEATURES[pattern],
            focus_rules=pattern_rule_names(pattern),
            score=pattern_death_scorer(pattern),
            live=None,
        )
        for pattern in PATTERN_ORDER
    ),
    RuleFamily(
        key=TEAMMATE_NEAR_SHARE,
        feature_name=TEAMMATE_NEAR_SHARE,
        focus_rules=(
            "Stays near your team",
            "Sometimes away from your team",
            "Often away from your team",
        ),
        score=score_teammate_near_share,
        live=None,
    ),
)

FAMILIES = (
    RuleFamily(
        key="levels",
        feature_name="level_at_10",
        focus_rules=("Poor Early Levels", "Decent Early Levels", "Good Early Levels"),
        score=score_levels,
        live=live_levels,
    ),
    RuleFamily(
        key="cs",
        feature_name="cs_at_10",
        focus_rules=("Poor Early CS", "Decent Early CS", "Good Early CS"),
        score=score_cs,
        live=live_cs,
    ),
    RuleFamily(
        key="vision",
        feature_name="vision_score_per_min",
        focus_rules=(
            "Excellent Vision Control",
            "Good Vision Control",
            "Average Vision Control",
            "Poor Vision Control",
            "Very Poor Vision Control",
        ),
        score=score_vision_per_min,
        live=live_vision,
    ),
    RuleFamily(
        key="deaths",
        feature_name="early_death",
        focus_rules=("Early Death", "Early Deaths"),
        score=score_deaths,
        live=live_deaths,
    ),
    RuleFamily(
        key="total_deaths",
        feature_name="deaths_per_10_min",
        focus_rules=("Few Deaths", "Average Deaths", "Many Deaths", "Too Many Deaths"),
        score=score_deaths_per_10_min,
        live=live_total_deaths,
    ),
    *TIMELINE_FAMILIES,
)

FAMILIES_BY_FEATURE = {family.feature_name: family for family in FAMILIES}


def family_for_rule(rule_name: str) -> RuleFamily | None:
    lowered = rule_name.lower()
    for family in FAMILIES:
        for focus in family.focus_rules:
            if focus.lower() == lowered:
                return family
    return None


RULE_GROUPS: dict[str, tuple[str, ...]] = {
    **{family.feature_name: family.focus_rules for family in FAMILIES},
    "gold_diff_at_15": (
        "Strong Gold Lead",
        "Slight Gold Lead",
        "Slight Gold Deficit",
        "Significant Gold Deficit",
    ),
    "xp_at_10": ("Good Early XP", "Decent Early XP", "Poor Early XP"),
    "gold_per_min": (
        "Excellent Gold Income",
        "Good Gold Income",
        "Average Gold Income",
        "Poor Gold Income",
    ),
    "dragon_participation": (
        "Great Dragon Participation",
        "Good Dragon Participation",
        "Low Dragon Participation",
        "No Dragon Participation",
    ),
    "herald_participation": ("Herald Participation", "No Herald Participation"),
    "baron_participation": ("Baron Participation", "No Baron Participation"),
    "structure_participation": ("Strong Structure Pressure", "No Structure Pressure"),
    "kill_participation": (
        "Excellent Kill Participation",
        "Good Kill Participation",
        "Average Kill Participation",
        "Poor Kill Participation",
    ),
    "damage_per_min": (
        "Very High Damage Output",
        "High Damage Output",
        "Average Damage Output",
        "Below Average Damage Output",
        "Low Damage Output",
    ),
}

GROUP_BY_LOWERCASE_RULE_NAME = {
    rule_name.lower(): feature_name
    for feature_name, rule_names in RULE_GROUPS.items()
    for rule_name in rule_names
}


def group_for_rule(rule_name: str) -> str | None:
    return GROUP_BY_LOWERCASE_RULE_NAME.get(rule_name.lower())
