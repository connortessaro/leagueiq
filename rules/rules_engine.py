import storage.db as db
from rules.registry import FAMILIES_BY_FEATURE, TIMELINE_FAMILIES
from rules.types import RuleType

LEVEL_6_XP = 2400
LEVEL_7_XP = 3180


def evaluate_rules(match_id: str, puuid: str) -> list[RuleType]:
    return rules_for_features(db.get_features(match_id, puuid))


def rules_for_features(features: list[dict]) -> list[RuleType]:
    curr_rules = []

    early_game_rules = early_game_check(features)

    curr_rules += early_game_rules
    economy_rules = economy_check(features)
    curr_rules += economy_rules
    objective_rules = objective_check(features)
    curr_rules += objective_rules
    damage_rules = combat_stat_check(features)
    curr_rules += damage_rules
    vision_rules = vision_check(features)
    curr_rules += vision_rules
    curr_rules += timeline_check(features)
    return curr_rules


def timeline_check(features: list[dict]) -> list[RuleType]:
    timeline_families = {family.feature_name: family for family in TIMELINE_FAMILIES}
    return [
        timeline_families[feature["feature_name"]].score(feature["feature_value"])
        for feature in features
        if feature["feature_name"] in timeline_families
    ]


def early_game_check(features: list[dict]) -> list[RuleType]:
    triggered_rules: list[RuleType] = []
    early_death_count = 0
    for feature in features:
        feature_name = feature["feature_name"]
        feature_value = feature["feature_value"]

        if feature_name == "early_death":
            early_death_count += feature_value
        elif feature_name == "cs_at_10":
            triggered_rules.append(FAMILIES_BY_FEATURE["cs_at_10"].score(feature_value))
        elif feature_name == "gold_diff_at_15":
            gold_diff_at_15 = feature_value
            if gold_diff_at_15 >= 600:
                rule = RuleType(
                    rule_name="Strong Gold Lead",
                    message="Player had a strong gold lead at 15 minutes.",
                    severity=1,
                )
            elif gold_diff_at_15 >= 0:
                rule = RuleType(
                    rule_name="Slight Gold Lead",
                    message="Player had a slight gold lead at 15 minutes.",
                    severity=2,
                )
            elif gold_diff_at_15 > -600:
                rule = RuleType(
                    rule_name="Slight Gold Deficit",
                    message="Player had a slight gold deficit at 15 minutes.",
                    severity=3,
                )
            else:
                rule = RuleType(
                    rule_name="Significant Gold Deficit",
                    message="Player had a significant gold deficit at 15 minutes.",
                    severity=5,
                )
            triggered_rules.append(rule)
        elif feature_name == "xp_at_10":
            xp_at_10 = feature_value
            if xp_at_10 >= LEVEL_7_XP:
                rule = RuleType(
                    rule_name="Good Early XP",
                    message="Player had good experience at 10 minutes.",
                    severity=1,
                )
            elif xp_at_10 >= LEVEL_6_XP:
                rule = RuleType(
                    rule_name="Decent Early XP",
                    message="Player had average experience at 10 minutes.",
                    severity=2,
                )
            else:
                rule = RuleType(
                    rule_name="Poor Early XP",
                    message="Player had poor experience at 10 minutes.",
                    severity=4,
                )
            triggered_rules.append(rule)
        elif feature_name == "level_at_10":
            triggered_rules.append(
                FAMILIES_BY_FEATURE["level_at_10"].score(feature_value)
            )

    if early_death_count >= 1:
        triggered_rules.append(
            FAMILIES_BY_FEATURE["early_death"].score(early_death_count)
        )
    return triggered_rules


def economy_check(features: list[dict]) -> list[RuleType]:
    triggered_rules: list[RuleType] = []

    for feature in features:
        feature_name = feature["feature_name"]

        if feature_name == "gold_per_min":
            gpm = feature["feature_value"]
            if gpm >= 400:
                rule = RuleType(
                    rule_name="Excellent Gold Income",
                    message="Player had excellent gold income per minute.",
                    severity=1,
                )
            elif gpm >= 300:
                rule = RuleType(
                    rule_name="Good Gold Income",
                    message="Player had good gold income per minute.",
                    severity=2,
                )
            elif gpm >= 200:
                rule = RuleType(
                    rule_name="Average Gold Income",
                    message="Player had average gold income per minute.",
                    severity=3,
                )
            else:
                rule = RuleType(
                    rule_name="Poor Gold Income",
                    message="Player had poor gold income per minute.",
                    severity=4,
                )
            triggered_rules.append(rule)
    return triggered_rules


def objective_check(features: list[dict]) -> list[RuleType]:
    counts = {}

    for feature in features:
        name = feature["feature_name"]
        if name in (
            "dragon_participation",
            "herald_participation",
            "baron_participation",
            "structure_participation",
        ):
            counts[name] = counts.get(name, 0) + feature["feature_value"]

    triggered_rules: list[RuleType] = []

    dragon_count = None
    if "dragon_participation" in counts:
        dragon_count = counts["dragon_participation"]

    if dragon_count is None:
        pass
    elif dragon_count >= 4:
        triggered_rules.append(
            RuleType(
                rule_name="Great Dragon Participation",
                message="Player participated in four or more dragon kills.",
                severity=1,
            )
        )
    elif dragon_count >= 2:
        triggered_rules.append(
            RuleType(
                rule_name="Good Dragon Participation",
                message="Player participated in multiple dragon kills.",
                severity=2,
            )
        )
    elif dragon_count == 1:
        triggered_rules.append(
            RuleType(
                rule_name="Low Dragon Participation",
                message="Player participated in only one dragon kill.",
                severity=3,
            )
        )
    elif dragon_count == 0:
        triggered_rules.append(
            RuleType(
                rule_name="No Dragon Participation",
                message="Player did not participate in any dragon fights.",
                severity=4,
            )
        )

    herald_count = None

    if "herald_participation" in counts:
        herald_count = counts["herald_participation"]

    if herald_count is None:
        pass
    elif herald_count == 0:
        triggered_rules.append(
            RuleType(
                rule_name="No Herald Participation",
                message="Player did not participate in Rift Herald.",
                severity=3,
            )
        )
    elif herald_count >= 1:
        triggered_rules.append(
            RuleType(
                rule_name="Herald Participation",
                message="Player participated in Rift Herald.",
                severity=1,
            )
        )

    baron_count = None
    if "baron_participation" in counts:
        baron_count = counts.get("baron_participation", 0)

    if baron_count is None:
        pass
    elif baron_count == 0:
        triggered_rules.append(
            RuleType(
                rule_name="No Baron Participation",
                message="Player was not present for Baron fights.",
                severity=3,
            )
        )
    elif baron_count >= 1:
        triggered_rules.append(
            RuleType(
                rule_name="Baron Participation",
                message="Player participated in Baron fights.",
                severity=1,
            )
        )

    structure_count = None
    if "structure_participation" in counts:
        structure_count = counts["structure_participation"]

    if structure_count is None:
        pass
    elif structure_count == 0:
        triggered_rules.append(
            RuleType(
                rule_name="No Structure Pressure",
                message="Player was not involved in taking towers or inhibitors.",
                severity=4,
            )
        )
    elif structure_count >= 4:
        triggered_rules.append(
            RuleType(
                rule_name="Strong Structure Pressure",
                message="Player was heavily involved in taking structures.",
                severity=1,
            )
        )

    return triggered_rules


def combat_stat_check(features: list[dict]) -> list[RuleType]:
    triggered_rules: list[RuleType] = []

    for feature in features:
        feature_name = feature["feature_name"]

        if feature_name == "kill_participation":
            kp = feature["feature_value"]
            if kp >= 0.7:
                rule = RuleType(
                    rule_name="Excellent Kill Participation",
                    message="Player had excellent kill participation.",
                    severity=1,
                )
            elif kp >= 0.5:
                rule = RuleType(
                    rule_name="Good Kill Participation",
                    message="Player had good kill participation.",
                    severity=2,
                )
            elif kp >= 0.3:
                rule = RuleType(
                    rule_name="Average Kill Participation",
                    message="Player had average kill participation.",
                    severity=3,
                )
            else:
                rule = RuleType(
                    rule_name="Poor Kill Participation",
                    message="Player had poor kill participation.",
                    severity=4,
                )
            triggered_rules.append(rule)
        elif feature_name == "deaths_per_10_min":
            triggered_rules.append(
                FAMILIES_BY_FEATURE["deaths_per_10_min"].score(feature["feature_value"])
            )
        elif feature_name == "damage_per_min":
            dpm = feature["feature_value"]
            if dpm < 300:
                rule = RuleType(
                    rule_name="Low Damage Output",
                    message="Player had low damage per minute.",
                    severity=5,
                )
            elif dpm < 450:
                rule = RuleType(
                    rule_name="Below Average Damage Output",
                    message="Player had below average damage per minute.",
                    severity=4,
                )
            elif dpm < 650:
                rule = RuleType(
                    rule_name="Average Damage Output",
                    message="Player had average damage per minute.",
                    severity=3,
                )
            elif dpm < 850:
                rule = RuleType(
                    rule_name="High Damage Output",
                    message="Player had high damage per minute.",
                    severity=1,
                )
            else:
                rule = RuleType(
                    rule_name="Very High Damage Output",
                    message="Player had very high damage per minute.",
                    severity=1,
                )
            triggered_rules.append(rule)
    return triggered_rules


def vision_check(features: list[dict]) -> list[RuleType]:
    triggered_rules: list[RuleType] = []

    for feature in features:
        feature_name = feature["feature_name"]

        if feature_name == "vision_score_per_min":
            triggered_rules.append(
                FAMILIES_BY_FEATURE["vision_score_per_min"].score(
                    feature["feature_value"]
                )
            )
    return triggered_rules
