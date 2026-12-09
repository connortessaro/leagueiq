import json
import os
from analysis.death_patterns import PATTERNS
from coach.focus import FocusItem, negative_rules
from coach.main_problem import MainProblem
from rules.types import RuleType

DEFAULT_MODEL = "anthropic/claude-haiku-4.5"
DEFAULT_BASE_URL = "https://ai-gateway.vercel.sh/v1"


def build_review_prompt(
    match_summary: dict,
    rules: list[RuleType],
    previous_focus: FocusItem | None,
    previous_outcome: str | None,
    coach_lines: list[str] | None = None,
    main_problem: MainProblem | None = None,
    next_drill: dict | None = None,
) -> str:
    findings = negative_rules(rules)
    drill_choices = findings if next_drill is None else []

    result = match_summary["win"]
    result_text = (
        "Victory"
        if result is True
        else "Defeat"
        if result is False
        else "Unknown (result not visible to the live client)"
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
    ]

    if findings:
        lines += [
            "Findings from the analysis engine:",
            "\n".join(
                f"- {rule.rule_name} (severity {rule.severity}): {rule.message}"
                for rule in findings
            ),
        ]
    else:
        lines.append("The analysis engine found no problems in this game.")

    if coach_lines:
        lines += [
            "",
            "Live drill corrections fired during the game:",
            "\n".join(f"- {line}" for line in coach_lines),
            "Mention when the drill was held and when it was lost, using these.",
        ]

    if main_problem is not None:
        pattern = PATTERNS[main_problem.pattern]
        lines += [
            "",
            f"The player's main problem: {pattern.name}, {main_problem.deaths} of "
            f"{main_problem.total_deaths} deaths in the last {main_problem.games} games.",
            f"The rule for it: {pattern.rule}",
            "Connect the review to this main problem.",
        ]

    if previous_focus is not None:
        lines += [
            "",
            f"Focus from last game: {previous_focus.text} (rule: {previous_focus.rule_name})",
            f"This game's outcome on that focus: {previous_outcome}",
            "Open the review by addressing that outcome in one or two sentences.",
        ]

    if drill_choices:
        lines += [
            "",
            "Then pick ONE focus item for the next game. It must be a rule the",
            "player should avoid triggering. Choose the rule_name from this list:",
            ", ".join(rule.rule_name for rule in drill_choices),
            "",
            "Reply with ONLY this JSON (no markdown fences):",
            '{"review": "<2-4 sentences, plain text>", '
            '"focus": {"rule_name": "<rule_name from the list>", "text": "<one actionable sentence>"}}',
        ]
    elif next_drill is not None:
        lines += [
            "",
            f"The focus for the next game is already set: {next_drill['text']}",
            "End the review by telling the player to work on it.",
            "Do not give a different focus item.",
            "",
            "Reply with ONLY this JSON (no markdown fences):",
            '{"review": "<2-4 sentences, plain text>"}',
        ]
    else:
        lines += [
            "",
            "Say what went well and what the player should keep doing.",
            "Do not give a new focus item.",
            "",
            "Reply with ONLY this JSON (no markdown fences):",
            '{"review": "<2-4 sentences, plain text>"}',
        ]
    return "\n".join(lines)


def parse_review_response(content: str, drill_choices: list[RuleType]) -> dict:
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
    if not drill_choices:
        return {"review": parsed["review"], "focus": None}
    return {
        "review": parsed["review"],
        "focus": {
            "rule_name": engine_rule_name(parsed["focus"]["rule_name"], drill_choices),
            "text": parsed["focus"]["text"],
        },
    }


def engine_rule_name(chosen_name: str, drill_choices: list[RuleType]) -> str:
    for rule in drill_choices:
        if rule.rule_name.lower() == chosen_name.lower():
            return rule.rule_name
    raise ValueError(f"model chose a drill that did not fire this game: {chosen_name}")


def ask_model(prompt: str) -> str:
    from openai import OpenAI

    client = OpenAI(
        api_key=os.environ["LLM_API_KEY"],
        base_url=os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL),
    )
    model = os.environ.get("LEAGUEIQ_MODEL", DEFAULT_MODEL)
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    )
    content = response.choices[0].message.content
    if content is None:
        raise RuntimeError("model returned an empty response")
    return content


def generate_review(
    match_summary: dict,
    rules: list[RuleType],
    previous_focus: FocusItem | None,
    previous_outcome: str | None,
    coach_lines: list[str] | None = None,
    main_problem: MainProblem | None = None,
    next_drill: dict | None = None,
) -> dict:
    prompt = build_review_prompt(
        match_summary,
        rules,
        previous_focus,
        previous_outcome,
        coach_lines,
        main_problem,
        next_drill,
    )
    drill_choices = negative_rules(rules) if next_drill is None else []
    return parse_review_response(ask_model(prompt), drill_choices)
