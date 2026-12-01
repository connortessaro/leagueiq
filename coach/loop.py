import time

from coach.focus import ACCOMPLISHED, FocusItem, evaluate_focus
from coach.review import generate_review
from features.feature_builder import build_features
from report.report_builder import build_match_report
from rules.rules_engine import evaluate_rules
from rules.types import RuleType
import storage.db as db


def process_finished_match(
    match_row: dict, notify=print, coach_lines: list[str] | None = None
) -> dict | None:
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
        previous_outcome = evaluate_focus(
            rules, previous_focus, measured_features(match_id, match_row["puuid"])
        )
        db.update_focus_item_status(previous_row["id"], previous_outcome, match_id)
        notify(f"Last focus '{previous_focus.rule_name}': {previous_outcome}")

    try:
        review = generate_review(
            match_summary,
            rules,
            previous_focus,
            previous_outcome,
            coach_lines=coach_lines,
        )
    except Exception:
        keep_watching_unfinished_drill(previous_focus, previous_outcome, match_id)
        raise

    new_drill = review["focus"]
    if new_drill is not None:
        open_drill(match_id, new_drill["rule_name"], new_drill["text"])
    else:
        keep_watching_unfinished_drill(previous_focus, previous_outcome, match_id)

    db.save_review(
        {
            "match_id": match_id,
            "review": review["review"],
            "focus_rule": new_drill["rule_name"] if new_drill is not None else None,
            "focus_text": new_drill["text"] if new_drill is not None else None,
            "coach_lines": "\n".join(coach_lines or []),
            "created_at": int(time.time()),
        }
    )

    return {
        "report": build_match_report(rules, match_summary["win"]),
        "review": review["review"],
        "focus": new_drill,
        "previous_outcome": previous_outcome,
    }


def measured_features(match_id: str, puuid: str) -> set[str]:
    stored = {row["feature_name"] for row in db.get_features(match_id, puuid)}
    riot_timeline_was_read = not match_id.startswith("LIVE_")
    if riot_timeline_was_read:
        return stored | {"early_death"}
    return stored


def keep_watching_unfinished_drill(
    previous_focus: FocusItem | None, previous_outcome: str | None, match_id: str
) -> None:
    if previous_focus is None or previous_outcome == ACCOMPLISHED:
        return
    open_drill(match_id, previous_focus.rule_name, previous_focus.text)


def open_drill(match_id: str, rule_name: str, text: str) -> None:
    db.insert_focus_item(
        {
            "match_id": match_id,
            "rule_name": rule_name,
            "text": text,
            "status": "open",
            "created_at": int(time.time()),
        }
    )
