
import json
import os
from coach.focus import FocusItem, negative_rules
from rules.types import RuleType

DEFAULT_MODEL = "anthropic/claude-haiku-4.5"
DEFAULT_BASE_URL = "https://ai-gateway.vercel.sh/v1"


def build_review_prompt(
    match_summary: dict,
    rules: list[RuleType],
    previous_focus: FocusItem | None,
    previous_outcome: str | None,
    coach_lines: list[str] | None = None,
) -> str:
    negative = negative_rules(rules)
    if not negative:
        raise ValueError("no negative rules found; nothing to review")

    rule_lines = [
        f"- {rule.rule_name} (severity {rule.severity}): {rule.message}"
        for rule in negative
    ]
    rule_names = [rule.rule_name for rule in negative]

    result = match_summary["win"]
    result_text = (
        "Victory" if result is True else "Defeat" if result is False else "Unknown (result not visible to the live client)"
    )
    lines = [
        "You are a League of Legends coach. Write a short post-game review.",
        "",
        f"Champion: {match_summary['champion_name']}",
        f"Result: {result_text}",
        f"K/D/A: {match_summary['kills']}/{match_summary['deaths']}/{match_summary['assists']}",
        f"CS per minute: {match_summary['game_cs_per_minute']}",
        f"Vision score: {match_summary['vision_score']}",
        f"Gold at 10 min: {match_summary['gold_at_10']}",
        f"Gold diff vs lane opponent at 15 min: {match_summary['gold_diff_at_15']}",
        "",
        "Findings from the analysis engine:",
        "\n".join(rule_lines),
    ]

    if coach_lines:
        lines += [
            "",
            "Live drill corrections fired during the game:",
            "\n".join(f"- {line}" for line in coach_lines),
            "Mention when the drill was held and when it was lost, using these.",
        ]

    if previous_focus is not None:
        lines += [
            "",
            f"Focus from last game: {previous_focus.text} (rule: {previous_focus.rule_name})",
            f"This game's outcome on that focus: {previous_outcome}",
            "Open the review by addressing that outcome in one or two sentences.",
        ]

    lines += [
        "",
        "Then pick ONE focus item for the next game. It must be a rule the",
        "player should avoid triggering. Choose the rule_name from this list:",
        ", ".join(rule_names),
        "",
        'Reply with ONLY this JSON (no markdown fences):',
        '{"review": "<2-4 sentences, plain text>", '
        '"focus": {"rule_name": "<rule_name from the list>", "text": "<one actionable sentence>"}}',
    ]
    return "\n".join(lines)


def parse_review_response(content: str) -> dict:
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[1]
        cleaned = cleaned.rsplit("```", 1)[0]
    else:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1:
            cleaned = cleaned[start : end + 1]
    parsed = json.loads(cleaned)
    return {
        "review": parsed["review"],
        "focus": {
            "rule_name": parsed["focus"]["rule_name"],
            "text": parsed["focus"]["text"],
        },
    }


def generate_review(
    match_summary: dict,
    rules: list[RuleType],
    previous_focus: FocusItem | None,
    previous_outcome: str | None,
    coach_lines: list[str] | None = None,
) -> dict:
    from openai import OpenAI

    client = OpenAI(
        api_key=os.environ["LLM_API_KEY"],
        base_url=os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL),
    )
    model = os.environ.get("LEAGUEIQ_MODEL", DEFAULT_MODEL)
    prompt = build_review_prompt(
        match_summary, rules, previous_focus, previous_outcome, coach_lines
    )
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )
    content = response.choices[0].message.content
    if content is None:
        raise RuntimeError("model returned an empty response")
    return parse_review_response(content)
