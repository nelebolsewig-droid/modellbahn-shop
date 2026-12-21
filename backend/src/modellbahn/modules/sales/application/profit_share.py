"""The partners' monthly profit share (ADR 0063): income from the shop's own records,
expenses as entered by an owner, shares to the cent."""

from dataclasses import dataclass
from datetime import date, timedelta
from uuid import UUID, uuid4

from modellbahn.modules.sales.application.common import UnitOfWorkFactory
from modellbahn.modules.sales.application.mails import SHOP_TIME_ZONE
from modellbahn.modules.sales.application.ports import Expense
from modellbahn.modules.sales.application.report import shop_day_bounds
from modellbahn.modules.sales.domain.errors import ExpenseNotFoundError, InvalidFieldError
from modellbahn.modules.sales.domain.model import VAT_PERCENT
from modellbahn.modules.sales.domain.profit_share import (
    EXPENSE_DESCRIPTION_MAX_LENGTH,
    EXPENSE_GROSS_MAX_CENTS,
    EXPENSE_VAT_PERCENTS,
    SHARES_START,
    ExpenseCategory,
    MonthFigures,
    MonthShare,
    shares_by_month,
    vat_in,
)
from modellbahn.platform.clock import Clock


def first_of(day: date) -> date:
    return day.replace(day=1)


def next_month(month: date) -> date:
    return (month.replace(day=28) + timedelta(days=4)).replace(day=1)


@dataclass(frozen=True, slots=True)
class MonthStatement:
    month: date
    start: date
    end: date
    """Inclusive; today while the month runs."""
    running: bool
    income_gross_cents: int
    income_vat_cents: int
    expenses_gross_cents: int
    expenses_vat_cents: int
    share: MonthShare
    expenses: list[Expense]
    due_on: date
    """§ 5: by the 15th of the following month."""

    @property
    def income_net_cents(self) -> int:
        return self.income_gross_cents - self.income_vat_cents

    @property
    def expenses_net_cents(self) -> int:
        return self.expenses_gross_cents - self.expenses_vat_cents


@dataclass(frozen=True, slots=True)
class ProfitShareReport:
    statement: MonthStatement
    history: list[MonthShare]
    """Every month since the contract began, up to the one asked for."""


class ProfitShareService:
    def __init__(self, *, uow_factory: UnitOfWorkFactory, clock: Clock) -> None:
        self._uow = uow_factory
        self._clock = clock

    def _today(self) -> date:
        return self._clock.now().astimezone(SHOP_TIME_ZONE).date()

    async def report(self, month: date) -> ProfitShareReport:
        month = first_of(month)
        today = self._today()
        if month < first_of(SHARES_START) or month > first_of(today):
            raise InvalidFieldError("month", "out_of_range", "outside the contract's months")
        months: list[tuple[date, date, date, int, list[Expense]]] = []
        async with self._uow() as uow:
            current = first_of(SHARES_START)
            while current <= month:
                start = max(current, SHARES_START)
                end = min(next_month(current) - timedelta(days=1), today)
                since, until = shop_day_bounds(start, end)
                gross = await uow.sales_ledger.income(since, until)
                months.append((current, start, end, gross, await uow.expenses.between(start, end)))
                current = next_month(current)
        history = shares_by_month(
            [
                MonthFigures(
                    first,
                    gross - vat_in(gross, VAT_PERCENT),
                    sum(e.gross_cents - vat_in(e.gross_cents, e.vat_percent) for e in spent),
                )
                for first, _, _, gross, spent in months
            ]
        )
        first, start, end, gross, spent = months[-1]
        statement = MonthStatement(
            month=first,
            start=start,
            end=end,
            running=end < next_month(first) - timedelta(days=1),
            income_gross_cents=gross,
            income_vat_cents=vat_in(gross, VAT_PERCENT),
            expenses_gross_cents=sum(e.gross_cents for e in spent),
            expenses_vat_cents=sum(vat_in(e.gross_cents, e.vat_percent) for e in spent),
            share=history[-1],
            expenses=spent,
            due_on=next_month(first).replace(day=15),
        )
        return ProfitShareReport(statement=statement, history=history)

    async def add_expense(
        self,
        *,
        spent_on: date,
        category: ExpenseCategory,
        description: str,
        gross_cents: int,
        vat_percent: int,
        staff_id: UUID | None,
    ) -> Expense:
        description = description.strip()
        if len(description) > EXPENSE_DESCRIPTION_MAX_LENGTH:
            raise InvalidFieldError("description", "too_long", "too long")
        if not 0 < gross_cents <= EXPENSE_GROSS_MAX_CENTS:
            raise InvalidFieldError("gross_cents", "out_of_range", "must be above zero")
        if vat_percent not in EXPENSE_VAT_PERCENTS:
            raise InvalidFieldError("vat_percent", "out_of_range", "0, 7 or 19")
        if spent_on > self._today():
            raise InvalidFieldError("spent_on", "out_of_range", "not in the future")
        expense = Expense(
            id=uuid4(),
            spent_on=spent_on,
            category=category,
            description=description,
            gross_cents=gross_cents,
            vat_percent=vat_percent,
            created_by=staff_id,
            created_at=self._clock.now(),
        )
        async with self._uow() as uow:
            await uow.expenses.add(expense)
            await uow.commit()
        return expense

    async def remove_expense(self, expense_id: UUID) -> None:
        async with self._uow() as uow:
            if not await uow.expenses.remove(expense_id):
                raise ExpenseNotFoundError
            await uow.commit()
