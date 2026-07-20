import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.rule import Rule, RuleAction, RuleOperator


async def create_rule(
    db: AsyncSession,
    *,
    name: str,
    field: str,
    operator: RuleOperator,
    value: Any,
    action: RuleAction,
    condition_scope: str | None,
    created_by: uuid.UUID,
) -> Rule:
    rule = Rule(
        name=name,
        field=field,
        operator=operator,
        value=value,
        action=action,
        condition_scope=condition_scope,
        created_by=created_by,
    )
    db.add(rule)
    await db.commit()
    await db.refresh(rule)
    return rule


async def list_active(db: AsyncSession, *, condition_scope: str | None = None) -> list[Rule]:
    result = await db.execute(select(Rule).where(Rule.is_active.is_(True)))
    rules = list(result.scalars().all())
    if condition_scope is None:
        return rules
    return [r for r in rules if r.condition_scope is None or r.condition_scope == condition_scope]


async def list_all(db: AsyncSession) -> list[Rule]:
    result = await db.execute(select(Rule).order_by(Rule.created_at.desc()))
    return list(result.scalars().all())
