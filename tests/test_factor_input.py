"""Check both input series before a market replay starts."""

import pytest

from microalpha.market_case import _load_factors


@pytest.mark.parametrize("column", ["Mkt_RF", "RF"])
@pytest.mark.parametrize("bad", ["", "NaN", "inf", "-inf"])
def test_factor_input_rejects_nonfinite_returns(tmp_path, column, bad):
    path = tmp_path / "factor.csv"
    row = {"Mkt_RF": "0.01", "RF": "0.0001"}
    row[column] = bad
    path.write_text(
        "date,Mkt_RF,RF\n"
        "2015-01-01,0.02,0.0001\n"
        f"2015-01-02,{row['Mkt_RF']},{row['RF']}\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="non-finite returns"):
        _load_factors(path)


def test_finite_input_keeps_both_series_in_date_order(tmp_path):
    path = tmp_path / "factor.csv"
    path.write_text(
        "date,Mkt_RF,RF\n2015-01-02,0,0.0001\n2015-01-01,-0.02,0\n",
        encoding="utf-8",
    )
    frame = _load_factors(path)
    assert frame.index.strftime("%Y-%m-%d").tolist() == ["2015-01-01", "2015-01-02"]
    assert frame["Mkt_RF"].tolist() == [-0.02, 0.0]
    assert frame["RF"].tolist() == [0.0, 0.0001]
