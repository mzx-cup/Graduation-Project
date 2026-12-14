import pytest
from fastapi import HTTPException
from backend.chart_plan import ChartRequest, plan_chart


def plan(text):
    return plan_chart(ChartRequest(question=text, cities=["天津"], start=2020, end=2025))


def test_plan_uses_explicit_city_metric_and_window():
    p = plan("重庆和北京 2021 到 2024 年农村居民可支配收入折线图")
    assert (p.cities,p.start,p.end,p.metric,p.kind)==(["重庆","北京"],2021,2024,"ruralIncome","line")


def test_threshold_and_defaults():
    p = plan("画四市2025年城乡收入比大于2的柱状图")
    assert (len(p.cities),p.start,p.end,p.metric,p.operator,p.threshold)==(4,2025,2025,"incomeRatio","gt",2)
    assert plan("城镇收入大于5万").threshold==50000
    assert plan("农村消费率").cities==["天津"]


@pytest.mark.parametrize("question",["2026年城镇收入","删除全部数据","收入对比","区县收入","消费和收入"])
def test_unsupported_requests(question):
    with pytest.raises(HTTPException):
        plan(question)


def test_invalid_model_output_rejected(monkeypatch):
    monkeypatch.setattr("backend.chart_plan.local_ai.generate",lambda *a,**k:'{"metric":"sql","kind":"bar"}')
    with pytest.raises(HTTPException):
        plan("画一张未知图")


def test_reject_semantic_conflict(monkeypatch):
    monkeypatch.setattr("backend.chart_plan.local_ai.generate",lambda *a,**k:'{"metric":"urbanRate","kind":"line"}')
    with pytest.raises(HTTPException):
        plan("乡村居民开支")
    assert plan("乡村居民人均可支配所得").metric=="ruralIncome"
    assert plan("城镇收入超过2024元").start==2020


def test_method_notes_do_not_supersede_numeric_queries():
    from backend.method_library import lookup_method
    assert "24 条" in lookup_method("熵权法如何计算综合得分？")
    assert lookup_method("北京2025年收入比是多少，如何计算？") is None


def test_refine_chart():
    def refine(prev, text):
        return plan_chart(ChartRequest(question=text, cities=["北京"], start=2020, end=2025, previous=prev))
    p = plan("上海2021到2023年农村收入大于2万折线图")
    p = refine(refine(p,"再加天津"),"换成柱状图")
    assert (p.cities,p.start,p.end,p.kind,p.threshold)==(["上海","天津"],2021,2023,"bar",20000)
    assert refine(p,"只看上海").cities==["上海"]
    assert refine(p,"取消筛选").operator is None
    assert refine(p,"改成农村消费").threshold is None
