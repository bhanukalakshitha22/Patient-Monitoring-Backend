from typing import Any

from app.db.models.rule import Rule, RuleOperator

_OPERATORS = {
    RuleOperator.GTE: lambda actual, expected: actual >= expected,
    RuleOperator.LTE: lambda actual, expected: actual <= expected,
    RuleOperator.EQ: lambda actual, expected: actual == expected,
    RuleOperator.CONTAINS: lambda actual, expected: expected in actual,
}


def evaluate_rule(rule: Rule, answers: dict[str, Any]) -> bool:
    if rule.field not in answers:
        return False
    actual = answers[rule.field]
    try:
        return bool(_OPERATORS[rule.operator](actual, rule.value))
    except TypeError:
        return False


def evaluate_rules(rules: list[Rule], answers: dict[str, Any]) -> list[Rule]:
    return [rule for rule in rules if evaluate_rule(rule, answers)]
