
import os
from collections import defaultdict
from dataclasses import dataclass

from rules.rules_engine import evaluate_rules
from rules.types import RuleType
import storage.db as db

MIN_SEVERITY = 3
MIN_GAMES = 2
DEFAULT_GAMES = 10
DEFAULT_MODEL = "anthropic/claude-haiku-4.5"
DEFAULT_BASE_URL = "https://ai-gateway.vercel.sh/v1"


@dataclass
class RepeatedRule:
    rule_name: str
    severity: int
    message: str
    games: int


def find_repeated_rules(
    rules_by_match: dict[str, list[RuleType]],
    min_games: int = MIN_GAMES,
    min_severity: int = MIN_SEVERITY,
) -> list[RepeatedRule]:
    hits: dict[str, list[RuleType]] = defaultdict(list)
    for rules in rules_by_match.values():
        for rule in rules:
            if rule.severity >= min_severity:
                hits[rule.rule_name].append(rule)

    repeated = [
        RepeatedRule(
            rule_name=name,
            severity=max(rule.severity for rule in group),
            message=group[0].message,
            games=len(group),
        )
        for name, group in hits.items()
        if len(group) >= min_games
    ]
    repeated.sort(key=lambda rule: (rule.games, rule.severity), reverse=True)
    return repeated


def build_pattern_prompt(
    repeated: list[RepeatedRule], games_analyzed: int
) -> str:
    lines = [
        "You are a League of Legends coach. You analyzed the player's",
        f"last {games_analyzed} games. Below are analysis-engine findings",
        "that appeared in at least two of those games. These are patterns,",
        " not one-offs.",
        "",
        "Write ONE short paragraph (3-5 sentences, plain text, no markdown):",
        "name the strongest pattern, explain in plain game terms why it",
        "keeps happening for this player, and give one concrete thing to",
        "change next game. Do not list every rule; lead with what matters.",
        "",
        "Repeated findings:",
    ]
    for rule in repeated:
        lines.append(
            f"- {rule.rule_name} (fired in {rule.games} games, "
            f"severity {rule.severity}): {rule.message}"
        )
    return "\n".join(lines)


def generate_pattern_summary(
    repeated: list[RepeatedRule], games_analyzed: int
) -> str:
    from openai import OpenAI

    client = OpenAI(
        api_key=os.environ["LLM_API_KEY"],
        base_url=os.environ.get("LLM_BASE_URL", DEFAULT_BASE_URL),
    )
    model = os.environ.get("LEAGUEIQ_MODEL", DEFAULT_MODEL)
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": build_pattern_prompt(repeated, games_analyzed)}],
    )
    content = response.choices[0].message.content
    if content is None:
        raise RuntimeError("model returned an empty response")
    return content.strip()


def collect_recent_rules(limit: int = DEFAULT_GAMES) -> dict[str, list[RuleType]]:
    rules_by_match: dict[str, list[RuleType]] = {}
    for match_id, puuid in db.get_recent_match_ids(limit):
        rules_by_match[match_id] = evaluate_rules(match_id, puuid)
    return rules_by_match
