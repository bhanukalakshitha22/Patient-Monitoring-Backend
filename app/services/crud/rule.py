import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.rule import Rule, RuleAction, RuleCompareMode, RuleOperator


async def create_rule(
    db: AsyncSession,
    *,
    name: str,
    field: str,
    operator: RuleOperator,
    value: Any,
    action: RuleAction,
    condition_scope: str | None,
    patient_id: uuid.UUID | None,
    created_by: uuid.UUID,
    compare_mode: RuleCompareMode = RuleCompareMode.ABSOLUTE,
) -> Rule:
    rule = Rule(
        name=name,
        # Normalize casing so a rule author's "Creatinine" still matches an OCR'd
        # "creatinine" test name from services/followup/flatten.py.
        field=field.strip().lower(),
        operator=operator,
        value=value,
        action=action,
        condition_scope=condition_scope,
        patient_id=patient_id,
        created_by=created_by,
        compare_mode=compare_mode,
    )
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    return rule


async def get_by_id(db: AsyncSession, rule_id: uuid.UUID) -> Rule | None:
    return await db.get(Rule, rule_id)


async def update_rule(
    db: AsyncSession,
    *,
    rule: Rule,
    name: str,
    field: str,
    operator: RuleOperator,
    value: Any,
    action: RuleAction,
    compare_mode: RuleCompareMode,
    condition_scope: str | None,
    patient_id: uuid.UUID | None,
    is_active: bool,
) -> Rule:
    rule.name = name
    rule.field = field.strip().lower()
    rule.operator = operator
    rule.value = value
    rule.action = action
    rule.compare_mode = compare_mode
    rule.condition_scope = condition_scope
    rule.patient_id = patient_id
    rule.is_active = is_active
    await db.commit()
    await db.refresh(rule)
    return rule


async def delete_rule(db: AsyncSession, *, rule: Rule) -> None:
    await db.delete(rule)
    await db.commit()


def _applies(rule: Rule, *, patient_id: uuid.UUID | None, condition_scope: str | None) -> bool:
    # Precedence: a rule scoped to this specific patient always applies; otherwise a rule
    # scoped to a condition applies if it matches; a fully unscoped rule applies to everyone.
    if rule.patient_id is not None:
        return rule.patient_id == patient_id
    if rule.condition_scope is not None:
        return rule.condition_scope == condition_scope
    return True


async def list_active(
    db: AsyncSession,
    *,
    patient_id: uuid.UUID | None = None,
    condition_scope: str | None = None,
) -> list[Rule]:
    result = await db.execute(select(Rule).where(Rule.is_active.is_(True)))
    rules = list(result.scalars().all())
    return [r for r in rules if _applies(r, patient_id=patient_id, condition_scope=condition_scope)]


async def list_all(db: AsyncSession, *, patient_id: uuid.UUID | None = None) -> list[Rule]:
    stmt = select(Rule).order_by(Rule.created_at.desc())
    if patient_id is not None:
        stmt = stmt.where(Rule.patient_id == patient_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())
