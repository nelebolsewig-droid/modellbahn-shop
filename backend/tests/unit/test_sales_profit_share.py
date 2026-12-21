"""The partners' profit share (ADR 0063): to the cent, losses carried forward."""

from datetime import date

from modellbahn.modules.sales.domain.profit_share import (
    MonthFigures,
    percent_of,
    shares_by_month,
    vat_in,
)


def test_vat_comes_out_half_up() -> None:
    assert vat_in(11900, 19) == 1900
    assert vat_in(1000, 19) == 160  # 159.66
    assert vat_in(1070, 7) == 70
    assert vat_in(500, 0) == 0


def test_twenty_percent_rounds_half_up_to_the_cent() -> None:
    assert percent_of(12345, 20) == 2469
    assert percent_of(12347, 20) == 2469  # 2469.4
    assert percent_of(12348, 20) == 2470  # 2469.6
    assert percent_of(2, 20) == 0
    assert percent_of(3, 20) == 1  # 0.6


def test_each_partner_gets_a_fifth_and_the_company_the_rest() -> None:
    [month] = shares_by_month([MonthFigures(date(2026, 12, 1), 100_001, 0)])
    assert [cents for _, cents in month.shares] == [20_000, 20_000]
    assert month.company_cents == 60_001


def test_a_loss_is_set_off_against_later_profits() -> None:
    nov, dec, jan = shares_by_month(
        [
            MonthFigures(date(2026, 11, 1), 10_000, 30_000),
            MonthFigures(date(2026, 12, 1), 50_000, 10_000),
            MonthFigures(date(2027, 1, 1), 5_000, 0),
        ]
    )
    assert nov.base_cents == 0
    assert nov.loss_carried_out_cents == -20_000
    assert [c for _, c in nov.shares] == [0, 0]
    assert dec.loss_carried_in_cents == -20_000
    assert dec.base_cents == 20_000
    assert [c for _, c in dec.shares] == [4_000, 4_000]
    assert jan.loss_carried_in_cents == 0
    assert [c for _, c in jan.shares] == [1_000, 1_000]
