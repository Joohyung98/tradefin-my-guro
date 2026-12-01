"""2일차: buyers 정제 결과(d2_buyers_clean.csv) 검증.

먼저 `uv run python scripts/clean_buyers.py`로 CSV를 만든 뒤 `uv run pytest -q`.
"""
from pathlib import Path

import pandas as pd
import pytest

CSV = Path(__file__).resolve().parents[1] / "outputs" / "d2_buyers_clean.csv"


@pytest.fixture(scope="module")
def df():
    assert CSV.exists(), f"{CSV} 없음 — scripts/clean_buyers.py를 먼저 실행"
    return pd.read_csv(CSV)


def test_row_count(df):
    assert len(df) == 150


def test_buyer_id_unique(df):
    assert df.buyer_id.notna().all()
    assert df.buyer_id.is_unique
    assert df.columns[0] == "buyer_id"


def test_currency_four_codes(df):
    assert df.ccy_clean.notna().all()
    assert set(df.ccy_clean) == {"USD", "EUR", "JPY", "CNY"}


@pytest.mark.parametrize("col", ["amt_num", "ar_balance_usd"])
def test_amounts_non_negative(df, col):
    assert pd.api.types.is_numeric_dtype(df[col]), f"{col}이 숫자 열이 아님"
    assert df[col].notna().all(), f"{col} 빈칸 {df[col].isna().sum()}건"
    assert (df[col] >= 0).all(), df.loc[df[col] < 0, ["buyer_id", col]].to_dict("records")


def test_b072_unit_flag(df):
    row = df.set_index("buyer_id").loc["B072"]
    assert row.unit_flag == 1
    assert row.amt_num == pytest.approx(8_320)  # 8,320,000 ÷ 1,000 = 버킷 합
    assert set(df.loc[df.unit_flag == 1, "buyer_id"]) == {"B072"}
