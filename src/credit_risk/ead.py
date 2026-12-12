"""Phase 7a: amortisation maths and exposure at default for term loans."""
from __future__ import annotations

import numpy as np


def annuity_payment(principal: np.ndarray | float, annual_rate: np.ndarray | float, n_months: int | np.ndarray) -> np.ndarray | float:
    """Level monthly payment of an amortising loan; annual_rate is a fraction (0.10 = 10%)."""
    r = np.asarray(annual_rate, dtype=float) / 12.0
    n = np.asarray(n_months, dtype=float)
    pay = np.where(r > 0, principal * r / (1 - (1 + r) ** (-n)), principal / n)
    return pay if np.ndim(pay) else float(pay)


def scheduled_balance(principal: np.ndarray | float, annual_rate: np.ndarray | float, n_months: int | np.ndarray,
                      k: np.ndarray | float) -> np.ndarray | float:
    """Scheduled outstanding principal after k payments (k clipped to [0, n])."""
    r = np.asarray(annual_rate, dtype=float) / 12.0
    n = np.asarray(n_months, dtype=float)
    kk = np.clip(np.asarray(k, dtype=float), 0, n)
    pay = annuity_payment(principal, annual_rate, n_months)
    bal = np.where(r > 0, principal * (1 + r) ** kk - pay * ((1 + r) ** kk - 1) / np.where(r > 0, r, 1), principal * (1 - kk / n))
    bal = np.maximum(bal, 0.0)
    return bal if np.ndim(bal) else float(bal)


def balance_path(principal: np.ndarray, annual_rate: np.ndarray, n_months: int) -> np.ndarray:
    """Scheduled balances after payments 0..n as an (n_loans, n+1) array."""
    ks = np.arange(0, n_months + 1)[None, :]
    p = np.asarray(principal, dtype=float)[:, None]
    r = np.asarray(annual_rate, dtype=float)[:, None]
    return scheduled_balance(p, r, n_months, ks)


def ead_12m(principal: np.ndarray, annual_rate: np.ndarray, n_months: int, horizon: int = 12) -> np.ndarray:
    """Average scheduled balance after payments 1..horizon (12-month EAD)."""
    path = balance_path(principal, annual_rate, n_months)
    return path[:, 1 : horizon + 1].mean(axis=1)


def ead_at_month(principal: np.ndarray, annual_rate: np.ndarray, n_months: int, month: np.ndarray) -> np.ndarray:
    """Scheduled balance at a given payment month per loan."""
    return scheduled_balance(principal, annual_rate, n_months, month)
