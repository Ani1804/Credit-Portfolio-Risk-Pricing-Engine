import numpy as np

from credit_risk.pricing import annual_interest, annual_profit, avg_balance, break_even_apr, raroc


def test_raroc_hand_computed():
    # (1000 - 200 - 150 - 50) / 2000 = 0.30
    assert np.isclose(raroc(1000 - 200 - 150 - 50, 2000.0), 0.30)


def test_interest_equals_apr_times_average_balance():
    for apr in (0.05, 0.12, 0.25):
        assert np.isclose(annual_interest(10000.0, apr, 36), apr * avg_balance(10000.0, apr, 36), rtol=1e-9)


def test_break_even_zero_costs_is_zero():
    assert break_even_apr(10000.0, 36, 0.0, 0.0, 0.0, 0.0, 0.12) == 0.0


def test_break_even_is_root_and_monotone():
    kw = dict(principal=10000.0, n=36, cost_of_funds=0.045, opex=0.02, hurdle=0.12)
    a = break_even_apr(el_year=300.0, capital=900.0, **kw)
    profit = annual_profit(10000.0, a, 36, 300.0, 0.045, 0.02)
    assert np.isclose(profit, 0.12 * 900.0, atol=1e-3)  # profit equals the capital charge at the root
    a_hi_el = break_even_apr(el_year=600.0, capital=900.0, **kw)
    a_hi_cap = break_even_apr(el_year=300.0, capital=1800.0, **kw)
    assert a_hi_el > a > 0.065 and a_hi_cap > a  # costs plus EL and capital push the price up
    # hand check: (apr - 0.065) * avg_balance = 300 + 108 -> apr ~ 0.065 + 408 / ~5900
    assert 0.12 < a < 0.15
