import duckdb

from credit_risk.ingest import find_raw_file, ingest_loans, write_data_dictionary


def test_find_raw_file_nested(raw_csv):
    assert find_raw_file(raw_csv.parent.parent) == raw_csv
    assert find_raw_file(raw_csv.parent.parent / "missing") is None


def test_ingest_parses_formats(raw_csv, tmp_path):
    out = tmp_path / "loans.parquet"
    n = ingest_loans(raw_csv, out)
    assert n == 4000  # footer rows dropped
    con = duckdb.connect()
    row = con.execute(
        f"SELECT min(int_rate), max(int_rate), min(term_months), max(term_months), min(emp_length), "
        f"max(emp_length), max(revol_util), max(typeof(issue_d)) FROM read_parquet('{out}')").fetchone()
    assert 0.04 < row[0] and row[1] < 0.35  # fractions, not percent strings
    assert {row[2], row[3]} == {36, 60}
    assert row[4] == 0 and row[5] == 10
    assert row[6] <= 150 and row[7] == "DATE"
    write_data_dictionary(out, tmp_path / "dd.md")
    assert "allowed at origination" in (tmp_path / "dd.md").read_text()
