from backend.publication import dashboard_view


def test_formal_default_does_not_rewrite_published_snapshot():
    payload = {"meta": {"cities": ["A", "B"], "startYear": 2013, "endYear": 2025,
                        "defaultStart": 2013, "coreCells": 208}, "records": [{}] * 15}
    result = dashboard_view(payload)
    assert result["meta"]["defaultStart"] == 2013
    assert result["meta"]["defaultEnd"] == 2025
    assert result["meta"]["startYear"] == 2013
    assert result["meta"]["coreCells"] == 60
    assert result["meta"]["targetCoreCells"] == 104
    assert payload["meta"]["defaultStart"] == 2013
    assert payload["meta"]["coreCells"] == 208
