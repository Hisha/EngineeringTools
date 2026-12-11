"""Derived check, requirement, and run outcomes."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Mapping as TypingMapping

from .models import Contract

OUTCOMES = frozenset({"PASS", "FAIL", "ERROR", "NOT_RUN"})
REQUIREMENT_PRECEDENCE = ("ERROR", "FAIL", "NOT_RUN", "PASS")


@dataclass(frozen=True)
class AggregatedResults:
    check_outcomes: dict[str, str]
    requirement_outcomes: dict[str, str]
    overall_outcome: str
    diagnostics: tuple[str, ...] = ()


def aggregate_results(
    contract: Contract,
    check_outcomes: TypingMapping[str, str],
    *,
    force_error: bool = False,
    diagnostics: tuple[str, ...] = (),
) -> AggregatedResults:
    """Derive mandatory requirement and overall outcomes without overrides."""
    expected_check_ids = {check.id for check in contract.checks}
    if set(check_outcomes) != expected_check_ids:
        raise ValueError("check outcomes must cover every and only mandatory check")
    if any(outcome not in OUTCOMES for outcome in check_outcomes.values()):
        raise ValueError("unsupported check outcome")

    mapped: dict[str, list[str]] = defaultdict(list)
    for mapping in contract.mappings:
        mapped[mapping.requirement_id].append(check_outcomes[mapping.check_id])

    requirement_outcomes: dict[str, str] = {}
    for requirement in contract.requirements:
        outcomes = mapped[requirement.id]
        requirement_outcomes[requirement.id] = next(
            outcome for outcome in REQUIREMENT_PRECEDENCE if outcome in outcomes
        )

    if (
        force_error
        or any(value == "ERROR" for value in check_outcomes.values())
        or any(value == "NOT_RUN" for value in check_outcomes.values())
    ):
        overall = "ERROR"
    elif any(value == "FAIL" for value in check_outcomes.values()):
        overall = "FAIL"
    else:
        overall = "PASS"
    return AggregatedResults(
        check_outcomes=dict(check_outcomes),
        requirement_outcomes=requirement_outcomes,
        overall_outcome=overall,
        diagnostics=diagnostics,
    )


__all__ = ["AggregatedResults", "OUTCOMES", "aggregate_results"]
