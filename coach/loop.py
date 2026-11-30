
import time

from coach.focus import FocusItem, evaluate_focus
from coach.review import generate_review
from features.feature_builder import build_features
from report.report_builder import build_match_report
from rules.rules_engine import evaluate_rules
from rules.types import RuleType
import storage.db as db


def process_finished_match(
    match_row: dict, notify=print, coach_lines: list[str] | None = None
) -> dict | None:
    outcome_value: str | None = None
    match_id = match_row.get("match_id")
    if match_id is None:
        match_id = f"LIVE_{match_row['match_date']}"
        match_row["match_id"] = match_id
    notify(f"Game finished ({match_id}). Storing captured data...")

    if db.get_match(match_id, match_row["puuid"]) is None:
        db.insert_match(match_row)
    build_features(match_id, match_row["puuid"])
    rules = evaluate_rules(match_id, match_row["puuid"])
    db.replace_match_rules(match_id, match_row["puuid"], rules)
    match_summary = db.get_match(match_id, match_row["puuid"])
    if match_summary is None:
        raise ValueError(f"match not stored after insert: {match_id}")

    previous_row = db.get_open_focus_item()
    previous_focus = None
    previous_outcome = None
    if previous_row is not None:
        previous_focus = FocusItem(
            id=previous_row["id"],
            match_id=previous_row["match_id"],
            rule_name=previous_row["rule_name"],
            text=previous_row["text"],
            status=previous_row["status"],
        )
        feature_names = {
            f["feature_name"] for f in db.get_features(match_id, match_row["puuid"])
        }
        previous_outcome = evaluate_focus(rules, previous_focus, feature_names)
        outcome_value = previous_outcome
        notify(f"Last focus '{previous_focus.rule_name}': {previous_outcome}")

    review = generate_review(
        match_summary,
        rules,
        previous_focus,
        previous_outcome,
        coach_lines=coach_lines,
    )

    if previous_row is not None and outcome_value is not None:
        db.update_focus_item_status(previous_row["id"], outcome_value, match_id)

    db.insert_focus_item(
        {
            "match_id": match_id,
            "rule_name": review["focus"]["rule_name"],
            "text": review["focus"]["text"],
            "status": "open",
            "created_at": int(time.time()),
        }
    )
    db.save_review(
        {
            "match_id": match_id,
            "review": review["review"],
            "focus_rule": review["focus"]["rule_name"],
            "focus_text": review["focus"]["text"],
            "coach_lines": "\n".join(coach_lines or []),
            "created_at": int(time.time()),
        }
    )

    return {
        "report": build_match_report(rules, match_summary["win"]),
        "review": review["review"],
        "focus": review["focus"],
        "previous_outcome": previous_outcome,
    }
