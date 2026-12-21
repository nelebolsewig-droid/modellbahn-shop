"""The partners' profit share (ADR 0063), to the cent.

The contract of 18.11.2026 gives Nele and Hannes 20 % each of the profit, paid monthly on
the previous month's figures by the 15th (§ 5). The profit is net income less net
expenses, as in the cash-basis accounts (EÜR): VAT collected and VAT paid pass through.
A month without profit pays nothing; its loss is set off against later profits before
shares arise again (§ 6). The yearly statement by the tax adviser stays authoritative:
these are the monthly instalments.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Final

SHARES_START: Final = date(2026, 11, 18)
"""The contract's first day: income and expenses before it do not count."""


@dataclass(frozen=True, slots=True)
class Partner:
    name: str
    percent: int


PARTNERS: Final = (Partner("Nele", 20), Partner("Hannes", 20))
EXPENSE_VAT_PERCENTS: Final = (0, 7, 19)
EXPENSE_DESCRIPTION_MAX_LENGTH: Final = 200
EXPENSE_GROSS_MAX_CENTS: Final = 100_000_000


class ExpenseCategory(StrEnum):
    MATERIAL = "material"
    SHIPPING = "shipping"
    FEES = "fees"
    SOFTWARE = "software"
    FAIR = "fair"
    EQUIPMENT = "equipment"
    OTHER = "other"


def vat_in(gross_cents: int, percent: int) -> int:
    """The VAT contained in a gross amount, rounded half up to the cent."""
    if gross_cents < 0:
        return -vat_in(-gross_cents, percent)
    return (2 * gross_cents * percent + 100 + percent) // (2 * (100 + percent))


def percent_of(cents: int, percent: int) -> int:
    """``cents * percent / 100``, half up to the cent; never negative here."""
    return (2 * cents * percent + 100) // 200


@dataclass(frozen=True, slots=True)
class MonthFigures:
    month: date
    """The first of the month."""
    income_net_cents: int
    expenses_net_cents: int

    @property
    def profit_cents(self) -> int:
        return self.income_net_cents - self.expenses_net_cents


@dataclass(frozen=True, slots=True)
class MonthShare:
    month: date
    profit_cents: int
    loss_carried_in_cents: int
    """Loss of earlier months still to set off, zero or negative."""
    base_cents: int
    """What the shares are taken of: profit after the loss carried in, at least zero."""
    loss_carried_out_cents: int
    shares: tuple[tuple[Partner, int], ...]

    @property
    def company_cents(self) -> int:
        return self.base_cents - sum(cents for _, cents in self.shares)


def shares_by_month(months: Sequence[MonthFigures]) -> list[MonthShare]:
    """Each month's shares, in order, carrying losses forward (§ 6)."""
    carried = 0
    result: list[MonthShare] = []
    for figures in sorted(months, key=lambda m: m.month):
        running = carried + figures.profit_cents
        base = max(running, 0)
        out = min(running, 0)
        result.append(
            MonthShare(
                month=figures.month,
                profit_cents=figures.profit_cents,
                loss_carried_in_cents=carried,
                base_cents=base,
                loss_carried_out_cents=out,
                shares=tuple((p, percent_of(base, p.percent)) for p in PARTNERS),
            )
        )
        carried = out
    return result
