import numpy as np

from credit_risk.pd_scorecard import BASE_ODDS, BASE_SCORE, PDO, score_from_pd


def test_scorecard_scaling():
    # base odds 50:1 good:bad -> PD = 1/51 -> 600 points ; +PDO points doubles the odds
    pd_base = 1 / (1 + BASE_ODDS)
    assert np.isclose(score_from_pd(np.array([pd_base]))[0], BASE_SCORE)
    pd_double = 1 / (1 + 2 * BASE_ODDS)
    assert np.isclose(score_from_pd(np.array([pd_double]))[0], BASE_SCORE + PDO)
