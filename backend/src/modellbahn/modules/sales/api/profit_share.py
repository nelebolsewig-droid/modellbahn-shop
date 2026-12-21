"""The partners' profit share in the Stellwerk (ADR 0063): owners only."""

from datetime import date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field

from modellbahn.modules.sales.api.deps import OwnerOnly, ProfitShareServiceDep
from modellbahn.modules.sales.api.errors import STAFF_ACCESS
from modellbahn.modules.sales.application.ports import Expense
from modellbahn.modules.sales.application.profit_share import ProfitShareReport
from modellbahn.modules.sales.domain.profit_share import (
    EXPENSE_DESCRIPTION_MAX_LENGTH,
    EXPENSE_GROSS_MAX_CENTS,
    ExpenseCategory,
    MonthShare,
    vat_in,
)
from modellbahn.platform.errors import problems

router = APIRouter(prefix="/admin/profit-share", tags=["admin-profit-share"])


class ExpenseOut(BaseModel):
    id: UUID
    spent_on: date
    category: ExpenseCategory
    description: str
    gross_cents: int
    vat_percent: int
    net_cents: int
    created_at: datetime

    @classmethod
    def from_expense(cls, e: Expense) -> "ExpenseOut":
        return cls(
            id=e.id,
            spent_on=e.spent_on,
            category=e.category,
            description=e.description,
            gross_cents=e.gross_cents,
            vat_percent=e.vat_percent,
            net_cents=e.gross_cents - vat_in(e.gross_cents, e.vat_percent),
            created_at=e.created_at,
        )


class ExpenseIn(BaseModel):
    spent_on: date
    category: ExpenseCategory
    description: str = Field(default="", max_length=EXPENSE_DESCRIPTION_MAX_LENGTH)
    gross_cents: int = Field(gt=0, le=EXPENSE_GROSS_MAX_CENTS, description="VAT included.")
    vat_percent: int = Field(default=19, description="0, 7 or 19.")


class PartnerShareOut(BaseModel):
    name: str
    percent: int
    cents: int


class MonthShareOut(BaseModel):
    month: date = Field(description="The first of the month.")
    profit_cents: int = Field(description="Net income less net expenses; may be negative.")
    loss_carried_in_cents: int = Field(description="Earlier loss still to set off, ≤ 0.")
    base_cents: int = Field(description="What the shares are taken of, ≥ 0.")
    loss_carried_out_cents: int
    shares: list[PartnerShareOut]
    company_cents: int

    @classmethod
    def from_share(cls, s: MonthShare) -> "MonthShareOut":
        return cls(
            month=s.month,
            profit_cents=s.profit_cents,
            loss_carried_in_cents=s.loss_carried_in_cents,
            base_cents=s.base_cents,
            loss_carried_out_cents=s.loss_carried_out_cents,
            shares=[PartnerShareOut(name=p.name, percent=p.percent, cents=c) for p, c in s.shares],
            company_cents=s.company_cents,
        )


class ProfitShareOut(BaseModel):
    month: date
    start: date
    end: date = Field(description="Inclusive; today while the month runs.")
    running: bool
    due_on: date
    income_gross_cents: int
    income_vat_cents: int
    income_net_cents: int
    expenses_gross_cents: int
    expenses_vat_cents: int
    expenses_net_cents: int
    share: MonthShareOut
    expenses: list[ExpenseOut]
    history: list[MonthShareOut]

    @classmethod
    def from_report(cls, r: ProfitShareReport) -> "ProfitShareOut":
        s = r.statement
        return cls(
            month=s.month,
            start=s.start,
            end=s.end,
            running=s.running,
            due_on=s.due_on,
            income_gross_cents=s.income_gross_cents,
            income_vat_cents=s.income_vat_cents,
            income_net_cents=s.income_net_cents,
            expenses_gross_cents=s.expenses_gross_cents,
            expenses_vat_cents=s.expenses_vat_cents,
            expenses_net_cents=s.expenses_net_cents,
            share=MonthShareOut.from_share(s.share),
            expenses=[ExpenseOut.from_expense(e) for e in s.expenses],
            history=[MonthShareOut.from_share(h) for h in r.history],
        )


@router.get(
    "",
    operation_id="getProfitShare",
    summary="The partners' shares of one month's profit, to the cent",
    description="Income from paid orders and pieces sold outside the shop, less expenses "
    "entered here; VAT taken out of both. Earlier losses are set off first (§ 6).",
    responses=problems(STAFF_ACCESS, unsafe=False),
)
async def get_profit_share(
    _: OwnerOnly,
    service: ProfitShareServiceDep,
    month: Annotated[date, Query(description="Any day of the month.")],
) -> ProfitShareOut:
    return ProfitShareOut.from_report(await service.report(month))


@router.post(
    "/expenses",
    status_code=status.HTTP_201_CREATED,
    operation_id="addExpense",
    summary="Enter a cost for the profit share",
    responses=problems(STAFF_ACCESS),
)
async def add_expense(
    staff: OwnerOnly, service: ProfitShareServiceDep, body: ExpenseIn
) -> ExpenseOut:
    expense = await service.add_expense(
        spent_on=body.spent_on,
        category=body.category,
        description=body.description,
        gross_cents=body.gross_cents,
        vat_percent=body.vat_percent,
        staff_id=staff.id,
    )
    return ExpenseOut.from_expense(expense)


@router.delete(
    "/expenses/{expense_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="removeExpense",
    summary="Remove a cost entered by mistake",
    responses=problems(STAFF_ACCESS),
)
async def remove_expense(_: OwnerOnly, service: ProfitShareServiceDep, expense_id: UUID) -> None:
    await service.remove_expense(expense_id)
