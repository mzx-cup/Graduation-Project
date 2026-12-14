"""Translate chart questions into a bounded read-only visualization request."""
import re
from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from . import local_ai
from .config import settings

City = Literal["北京", "天津", "重庆", "上海"]
Metric = Literal["urbanIncome", "ruralIncome", "urbanConsumption", "ruralConsumption",
                 "incomeRatio", "consumptionRatio", "incomeGap", "consumptionGap",
                 "urbanRate", "ruralRate"]


class Choice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    metric: Metric | None
    kind: Literal["line", "bar"]


class Plan(Choice):
    metric: Metric
    cities: list[City]
    start: int
    end: int
    method: Literal["规则", "Ollama"]
    operator: Literal["gt", "gte", "lt", "lte"] | None = None
    threshold: float | None = Field(default=None, allow_inf_nan=False)


class ChartRequest(BaseModel):
    question: str = Field(min_length=1, max_length=500)
    cities: list[City] = Field(min_length=1, max_length=4)
    start: int = Field(ge=2013, le=2025)
    end: int = Field(ge=2013, le=2025)
    previous: Plan | None = None


def plan_chart(request: ChartRequest) -> Plan:
    text = re.sub(r"\s+", "", request.question)
    text = text.replace("可支配所得", "可支配收入").replace("开销", "消费支出").replace("支出水平", "消费支出")
    if re.search("预测|区县|发布|删除|覆盖|写入|同比|增速|增长率|排名|占比|排除|全国", text):
        raise HTTPException(422, "图表助手只读取四市年度收支数据。请指定一个收入、消费、比值、差额或消费率指标。")
    all_cities = ["重庆", "北京", "上海", "天津"]
    cities = [c for c in all_cities if c in text]
    if re.search("四市|四大直辖市|全部城市", text):
        cities = all_cities
    prev = request.previous
    if prev and re.search("加上|再加|加入", text):
        cities = list(dict.fromkeys(prev.cities + cities))
    year_text = re.sub(r"(?:大于等于|小于等于|不低于|不高于|超过|高于|低于|大于|小于|[<>]=?)-?[0-9.]+", "", text)
    years = [int(y) for y in re.findall(r"(?<!\d)(?:19|20|21)\d{2}(?!\d|\.\d)", year_text)]
    start, end = (years[0], years[-1]) if years else ((prev.start, prev.end) if prev else (request.start, request.end))
    if len(years) > 2 or not 2013 <= start <= end <= 2025:
        raise HTTPException(422, "请给出 2013—2025 年内的一个年份或连续时段。")
    if ("收入" in text and "消费" in text) or ("城镇" in text and "农村" in text):
        raise HTTPException(422, "每次绘制一个指标。可分别尝试农村收入、城镇消费支出或城乡收入比。")
    kind = "bar" if "柱" in text or ("折线" not in text and start == end) else "line"
    if prev and not re.search("折线|柱", text) and start != end:
        kind = prev.kind
    method = "规则"
    metric = None
    topic = "income" if "收入" in text else "consumption" if "消费" in text else None
    population = "rural" if re.search("农村|乡村", text) else "urban" if re.search("城镇|城市居民", text) else None
    if "差距" in text and not re.search("绝对|相对",text):
        raise HTTPException(422, "请区分相对差距（比值）或绝对差额（元/人）。")
    if topic and re.search("差额|绝对差", text):
        metric = topic + "Gap"
    elif topic and re.search("收入比(?!较)|消费比(?!较)|相对差距|倍数", text):
        metric = topic + "Ratio"
    elif population and topic:
        metric = population + ("Rate" if "消费率" in text else topic.title())
    elif topic:
        raise HTTPException(422, "请说明城镇或农村，或者明确指定城乡收入比、城乡消费差额等指标。")
    if prev and not metric and not population and re.fullmatch(
        r"(?:换成|改成|改为|只看|切换到|再加|加上|加入|北京|天津|上海|重庆|四市|全部城市|和|、|到|至|年|柱状图|折线图|取消筛选|清除条件|大于等于|小于等于|不低于|不高于|超过|高于|低于|大于|小于|万|元|[0-9.<>=%—-])+", text
    ):
        metric = prev.metric
    if not metric:
        try:
            answer = local_ai.generate(
                "只识别四个直辖市城乡收支的单个指标和折线图或柱状图。无法确定指标时 metric 为 null。禁止推测数据。",
                {"question": request.question, "population":population,
                 "definitions":{"urban":"城镇", "rural":"农村、乡村","Income":"人均所得、可支配收入",
                                "Consumption":"人均开支、花费、支出","Rate":"消费率"},
                 "example":"农村花费对应 ruralConsumption，城镇所得对应 urbanIncome"},
                format=Choice.model_json_schema(), model=settings.ollama_chat_model)
            choice = Choice.model_validate_json(answer)
        except (ValueError, RuntimeError, TimeoutError) as exc:
            raise HTTPException(422, "暂时无法识别，请明确写出指标，例如农村收入。") from exc
        if not choice.metric:
            raise HTTPException(422, "未识别到唯一的市级收支指标，请补充说明。")
        candidate = choice.metric
        # Constrain the model to concepts actually mentioned in the question.
        cues = {"Income": r"所得|进账", "Consumption": r"开支|支出|花费|花销", "Rate": r"比率|比例"}
        if (not population or not candidate.startswith(population)
                or not any(candidate.endswith(suffix) and re.search(cue, text) for suffix, cue in cues.items())):
            raise HTTPException(422, "模型建议与问题口径无法核对。请明确写出城乡类别和收入、消费指标。")
        metric, kind, method = candidate, choice.kind, "Ollama"
    ops = {"大于等于":"gte","小于等于":"lte","不低于":"gte","不高于":"lte","超过":"gt",
           "高于":"gt","低于":"lt","大于":"gt","小于":"lt",">=":"gte","<=":"lte",">":"gt","<":"lt"}
    cuts = re.findall(r"(" + "|".join(ops) + r")(-?\d+(?:\.\d+)?)(万?)", text)
    if len(cuts)>1:
        raise HTTPException(422, "请先使用一个数值条件，更多条件可在数据表中添加。")
    op, threshold = None, None
    if prev and metric == prev.metric and not re.search("取消筛选|清除条件", text):
        op, threshold = prev.operator, prev.threshold
    if cuts:
        token, number, scale = cuts[0]
        op = ops[token]
        threshold = float(number) * (10000 if scale else 1)
        if not abs(threshold) <= 1e12:
            raise HTTPException(422, "请检查筛选数值。")
    return Plan(metric=metric, kind=kind, cities=cities or list(dict.fromkeys(prev.cities if prev else request.cities)),
                start=start, end=end, method=method, operator=op, threshold=threshold)
