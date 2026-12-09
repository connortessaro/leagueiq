from dataclasses import dataclass


@dataclass
class RuleType:
    rule_name: str
    message: str
    severity: int
