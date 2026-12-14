from backend.upload_analysis import rolling_backtest


def test_time_order_no_target_leakage():
    rows = [{"year": 2020+i, "value": value}
            for i, value in enumerate([1, 2, 3, 6, 1, 20, 999])]
    result = rolling_backtest(rows[::-1])
    assert [f["year"] for f in result["folds"]] == [2023, 2024, 2025]
    assert result["folds"][0] == {"year": 2023, "actual": 6, "baseline": 3, "linear": 4}
    assert result == rolling_backtest(rows[:-1])


def test_errors_and_unavailable_windows():
    rows = [{"year": 2020+i, "value": i} for i in range(6)]
    assert rolling_backtest(rows[:3]) is None
    assert rolling_backtest(rows[:3]+rows[4:5]) is None
    result = rolling_backtest(rows)
    assert result["baseline"] == {"mae": 1, "rmse": 1}
    assert result["linear"] == {"mae": 0, "rmse": 0}
