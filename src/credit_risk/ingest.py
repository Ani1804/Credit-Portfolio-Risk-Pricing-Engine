"""Phase 1: raw Lending Club CSV -> parquet (DuckDB, never pandas), plus FRED macro series."""
from __future__ import annotations

import logging
import subprocess
from pathlib import Path

import duckdb
import pandas as pd

from credit_risk.config import Config, load_config, setup_logging
from credit_risk.io import write_parquet

log = logging.getLogger(__name__)

# columns kept: allowed origination features (PLAN 2.2), LC pricing columns, and outcome columns (2.3)
FEATURE_COLS = [
    "loan_amnt", "term", "emp_length", "home_ownership", "annual_inc", "verification_status", "purpose",
    "addr_state", "dti", "delinq_2yrs", "earliest_cr_line", "fico_range_low", "fico_range_high",
    "inq_last_6mths", "mths_since_last_delinq", "mths_since_last_record", "open_acc", "pub_rec",
    "revol_bal", "revol_util", "total_acc", "initial_list_status", "application_type", "mort_acc",
    "pub_rec_bankruptcies", "acc_open_past_24mths", "bc_util", "num_actv_rev_tl", "percent_bc_gt_75",
    "tot_cur_bal", "total_rev_hi_lim", "avg_cur_bal", "num_tl_90g_dpd_24m", "mo_sin_old_rev_tl_op",
    "mo_sin_rcnt_tl",
]
PRICING_COLS = ["grade", "sub_grade", "int_rate", "installment", "funded_amnt"]
OUTCOME_COLS = ["loan_status", "total_rec_prncp", "total_rec_int", "total_pymnt", "recoveries",
                "collection_recovery_fee", "last_pymnt_d", "last_pymnt_amnt", "out_prncp"]
CATEGORICAL = ["home_ownership", "verification_status", "purpose", "addr_state", "initial_list_status",
               "application_type", "grade", "sub_grade", "loan_status"]
DATE_COLS = {"issue_d", "last_pymnt_d", "earliest_cr_line"}
PCT_COLS = {"int_rate": True, "revol_util": False, "bc_util": False}  # True -> convert to fraction

FALLBACK_UNRATE = {2006: 4.6, 2007: 4.6, 2008: 5.8, 2009: 9.3, 2010: 9.6, 2011: 8.9, 2012: 8.1,
                   2013: 7.4, 2014: 6.2, 2015: 5.3, 2016: 4.9, 2017: 4.4, 2018: 3.9}
FALLBACK_FFR = {2006: 4.96, 2007: 5.02, 2008: 1.93, 2009: 0.16, 2010: 0.18, 2011: 0.10, 2012: 0.14,
                2013: 0.11, 2014: 0.09, 2015: 0.13, 2016: 0.40, 2017: 1.00, 2018: 1.83}


def find_raw_file(raw_dir: Path) -> Path | None:
    """Locate the accepted-loans file (may be nested or gzipped)."""
    hits = sorted(raw_dir.rglob("accepted_2007_to_2018*.csv*"))
    return hits[0] if hits else None


def _num(col: str) -> str:
    return f"TRY_CAST(NULLIF(TRIM({col}), '') AS DOUBLE)"


def _pct_expr(col: str, as_fraction: bool) -> str:
    """Parse '13.5%' strings or plain numbers. Fractions: '%' or values > 1 are divided by 100."""
    stripped = f"TRY_CAST(NULLIF(REPLACE(TRIM({col}), '%', ''), '') AS DOUBLE)"
    if not as_fraction:
        return stripped
    return (f"CASE WHEN {col} LIKE '%\\%%' ESCAPE '\\' THEN {stripped} / 100.0 "
            f"WHEN {stripped} > 1.0 THEN {stripped} / 100.0 ELSE {stripped} END")


def _select_sql(available: set[str]) -> str:
    """Build the SELECT list; columns missing from the file become NULL."""
    def has(c: str) -> bool:
        return c in available

    parts = ["TRY_CAST(id AS BIGINT) AS id"]
    for c in ["loan_amnt", "funded_amnt", "installment"]:
        parts.append(f"{_num(c) if has(c) else 'NULL'} AS {c}")
    parts.append(f"TRY_CAST(regexp_extract({'term' if has('term') else chr(39)+chr(39)}, '(\\d+)', 1) AS INTEGER) AS term_months")
    parts.append(f"{_pct_expr('int_rate', True) if has('int_rate') else 'NULL'} AS int_rate")
    for c in ("revol_util", "bc_util"):
        parts.append(f"{_pct_expr(c, False) if has(c) else 'NULL'} AS {c}")
    if has("emp_length"):
        parts.append("CASE WHEN emp_length IS NULL OR TRIM(emp_length) = '' OR lower(emp_length) = 'n/a' THEN NULL "
                     "WHEN emp_length LIKE '<%' THEN 0 "
                     "ELSE TRY_CAST(regexp_extract(emp_length, '(\\d+)', 1) AS DOUBLE) END AS emp_length")
    else:
        parts.append("NULL AS emp_length")
    for c in ("issue_d", "last_pymnt_d", "earliest_cr_line"):
        parts.append(f"{'TRY_STRPTIME(TRIM(' + c + '), ' + chr(39) + '%b-%Y' + chr(39) + ')::DATE' if has(c) else 'NULL'} AS {c}")
    done = {"id", "loan_amnt", "funded_amnt", "installment", "term", "int_rate", "revol_util", "bc_util",
            "emp_length", "issue_d", "last_pymnt_d", "earliest_cr_line"}
    for c in FEATURE_COLS + PRICING_COLS + OUTCOME_COLS:
        if c in done:
            continue
        done.add(c)
        if c in CATEGORICAL:
            parts.append(f"{('TRIM(' + c + ')') if has(c) else 'NULL'} AS {c}")
        else:
            parts.append(f"{_num(c) if has(c) else 'NULL'} AS {c}")
    return ",\n  ".join(parts)


def ingest_loans(raw_file: Path, out_path: Path, memory_limit: str = "4GB") -> int:
    """Convert the raw CSV into loans.parquet. Returns the row count."""
    con = duckdb.connect()
    con.execute(f"PRAGMA memory_limit='{memory_limit}'")
    src = (f"read_csv('{raw_file.as_posix()}', header=true, all_varchar=true, null_padding=true, "
           "ignore_errors=true, strict_mode=false, sample_size=-1)")
    available = {r[0] for r in con.execute(f"DESCRIBE SELECT * FROM {src}").fetchall()}
    select = _select_sql(available)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    query = f"""
    COPY (
      SELECT * , EXTRACT(year FROM issue_d)::INTEGER AS issue_year FROM (
        SELECT {select} FROM {src}
        WHERE TRY_CAST(id AS BIGINT) IS NOT NULL AND TRY_CAST(loan_amnt AS DOUBLE) IS NOT NULL
      )
    ) TO '{out_path.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)
    """
    con.execute(query)
    n = con.execute(f"SELECT COUNT(*) FROM read_parquet('{out_path.as_posix()}')").fetchone()[0]
    log.info("loans.parquet: %d rows", n)
    return int(n)


def _fred(series: str, raw_dir: Path) -> pd.DataFrame | None:
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
    dest = raw_dir / f"fred_{series}.csv"
    try:
        subprocess.run(["curl", "-sSf", "-m", "40", "-o", str(dest), url], check=True)
        df = pd.read_csv(dest)
        df.columns = ["date", series]
        df["date"] = pd.to_datetime(df["date"])
        df[series] = pd.to_numeric(df[series], errors="coerce")
        return df
    except Exception as exc:  # noqa: BLE001 - network is best-effort, fallback below
        log.warning("FRED download failed for %s: %s", series, exc)
        return None


def _fallback(table: dict[int, float], name: str) -> pd.DataFrame:
    idx = pd.date_range("2006-01-01", "2018-12-01", freq="MS")
    s = pd.Series({pd.Timestamp(f"{y}-07-01"): v for y, v in table.items()})
    s = s.reindex(s.index.union(idx)).interpolate(limit_direction="both").reindex(idx)
    return pd.DataFrame({"date": idx, name: s.values})


def build_macro_fallback() -> pd.DataFrame:
    """Offline macro table from the hard-coded annual averages (used in tests)."""
    m = _fallback(FALLBACK_UNRATE, "unrate").merge(_fallback(FALLBACK_FFR, "fedfunds"), on="date")
    m["is_fallback"] = True
    return m


def build_macro(cfg: Config) -> pd.DataFrame:
    """Monthly UNRATE and FEDFUNDS, 2006-01..2018-12 (fallback = annual averages, flagged)."""
    cfg.paths.raw.mkdir(parents=True, exist_ok=True)
    un = _fred("UNRATE", cfg.paths.raw)
    ff = _fred("FEDFUNDS", cfg.paths.raw)
    used_fallback = un is None or ff is None
    if un is None:
        un = _fallback(FALLBACK_UNRATE, "UNRATE")
        un.to_csv(cfg.paths.raw / "fred_UNRATE_fallback.csv", index=False)
    if ff is None:
        ff = _fallback(FALLBACK_FFR, "FEDFUNDS")
    macro = un.merge(ff, on="date", how="outer").sort_values("date")
    macro = macro[(macro["date"] >= "2006-01-01") & (macro["date"] <= "2018-12-31")].reset_index(drop=True)
    macro = macro.rename(columns={"UNRATE": "unrate", "FEDFUNDS": "fedfunds"})
    macro["is_fallback"] = used_fallback
    return macro


DESCRIPTIONS = {
    "loan_amnt": "Requested loan amount (USD)", "funded_amnt": "Amount funded (USD)",
    "installment": "Monthly payment (USD)", "term_months": "Loan term in months (parsed from 'term')",
    "int_rate": "Lending Club interest rate (fraction)", "grade": "LC grade", "sub_grade": "LC sub-grade",
    "emp_length": "Years employed (0 = under 1 year, 10 = 10+)", "home_ownership": "Home ownership status",
    "annual_inc": "Self-reported annual income (USD)", "verification_status": "Income verification",
    "issue_d": "Month the loan was funded", "loan_status": "Current loan status (outcome)",
    "purpose": "Loan purpose", "addr_state": "Borrower state", "dti": "Debt-to-income ratio (%)",
    "delinq_2yrs": "30+ day delinquencies in past 2 years", "earliest_cr_line": "Month earliest credit line opened",
    "fico_range_low": "FICO low bound at origination", "fico_range_high": "FICO high bound at origination",
    "inq_last_6mths": "Credit inquiries in last 6 months", "revol_util": "Revolving utilisation (%)",
    "total_rec_prncp": "Principal received to date (outcome)", "recoveries": "Post charge-off recoveries (outcome)",
    "collection_recovery_fee": "Collection fee on recoveries (outcome)", "last_pymnt_d": "Last payment month (outcome)",
    "out_prncp": "Outstanding principal at snapshot (outcome)", "total_pymnt": "Total payments received (outcome)",
}


def write_data_dictionary(parquet: Path, out: Path) -> None:
    """Write reports/data_dictionary.md: dtype, % missing, description, allowed at origination."""
    con = duckdb.connect()
    cols = con.execute(f"DESCRIBE SELECT * FROM read_parquet('{parquet.as_posix()}')").fetchall()
    n = con.execute(f"SELECT COUNT(*) FROM read_parquet('{parquet.as_posix()}')").fetchone()[0]
    allowed = set(FEATURE_COLS) | {"term_months", "issue_d", "issue_year"}
    lines = ["# Data dictionary", "", f"Source: loans.parquet, {n:,} rows.", "",
             "| column | dtype | % missing | description | allowed at origination |", "|---|---|---|---|---|"]
    for name, dtype, *_ in cols:
        miss = con.execute(f'SELECT AVG(("{name}" IS NULL)::INT) FROM read_parquet(\'{parquet.as_posix()}\')').fetchone()[0]
        ok = "yes" if name in allowed else "no (pricing/outcome/id)"
        lines.append(f"| {name} | {dtype} | {100 * miss:.1f} | {DESCRIPTIONS.get(name, '')} | {ok} |")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")


def main() -> None:
    """Entry point: python -m credit_risk.ingest."""
    setup_logging()
    cfg = load_config()
    raw = find_raw_file(cfg.paths.raw)
    if raw is None:
        raise SystemExit(f"raw file accepted_2007_to_2018*.csv* not found under {cfg.paths.raw}")
    ingest_loans(raw, cfg.paths.interim / "loans.parquet")
    macro = build_macro(cfg)
    write_parquet(macro, cfg.paths.interim / "macro.parquet")
    write_data_dictionary(cfg.paths.interim / "loans.parquet", cfg.paths.reports / "data_dictionary.md")


if __name__ == "__main__":
    main()
