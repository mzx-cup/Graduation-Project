import { annualPairs } from "./domain/panel";
import type { EChartsOption } from "echarts";
import type { RecordRow, StructureRow } from "./types";
import { colors, fmt, growthPct } from "./utils";
export function base(dark = false): EChartsOption {
  const text = dark ? "#a6b4ce" : "#596c87",
    line = dark ? "rgba(180,200,240,.09)" : "rgba(124,145,180,.12)";
  return {
    animationEasing:"cubicOut",
    animationEasingUpdate:"cubicInOut",
    animationDuration: 420,
    animationDurationUpdate: 260,
    textStyle: {
      fontFamily:
        'Inter, -apple-system, BlinkMacSystemFont, "PingFang SC", sans-serif',
      fontSize: 12,
      color: text,
    },
    color: Object.values(colors),
    grid: { top: 44, left: 16, right: 20, bottom: 20, containLabel: true },
    tooltip: {
      trigger: "axis",
      transitionDuration: 0.12,
      axisPointer:{type:"line",lineStyle:{color:dark?"#87a8d9":"#7795bd",type:"dashed"}},
      backgroundColor: dark ? "rgba(29,41,66,.97)" : "rgba(255,255,255,.97)",
      borderColor: line,
      borderWidth: 1,
      padding: 12,
      textStyle: { color: dark ? "#e1eafa" : "#33415a", fontSize: 12 },
      extraCssText:
        "box-shadow:0 8px 30px rgba(37,61,105,.12);border-radius:12px;",
      confine: true,
    },
    legend: {
      top: 0,
      left: 8,
      type:"scroll",
      pageTextStyle:{color:text},
      itemWidth: 16,
      itemHeight: 6,
      itemGap: 17,
      textStyle: { color: text, fontSize: 12 },
    },
    xAxis: {
      type: "category",
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: text, margin: 14 },
    },
    yAxis: {
      type: "value",
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: text },
      splitLine: { lineStyle: { color: line, type: "dashed" } },
    },
  };
}
export function trend(
  rows: RecordRow[],
  cities: string[],
  years: number[],
  kind: "income" | "consumption",
  dark: boolean,
  national: RecordRow[] = [],
  ruralOnly = false,
): EChartsOption {
  const urban = kind === "income" ? "urbanIncome" : "urbanConsumption",
    rural = kind === "income" ? "ruralIncome" : "ruralConsumption";
  const series: any[] = [];
  for (const c of cities) {
    for (const [key, label] of ruralOnly
      ? [[rural, "农村"]]
      : [
          [urban, "城镇"],
          [rural, "农村"],
        ]) {
      const isRural = label === "农村";
      series.push({
        name: `${c} · ${label}`,
        type: "line",
        smooth: 0.3,
        symbol: "circle",
        symbolSize: 5,
        showSymbol: years.length < 12,
        itemStyle: { color: colors[c], opacity: isRural ? 0.7 : 1 },
        lineStyle: {
          width: isRural ? 1.7 : 2.5,
          type: isRural ? "dashed" : "solid",
        },
        emphasis: { focus: "series" },
        data: years.map((y) => {
          const r = rows.find((r) => r.city === c && r.year === y);
          return r ? r[key as keyof RecordRow] : null;
        }),
      });
    }
  }
  if (national.length)
    series.push({
      name: "全国 · 城镇",
      type: "line",
      smooth: 0.2,
      symbol: "none",
      lineStyle: { color: colors.全国, type: "dotted", width: 2 },
      data: years.map(
        (y) => national.find((r) => r.year === y)?.[urban] ?? null,
      ),
    });
  return {
    ...base(dark),
    grid: {
      top: cities.length > 2 ? 54 : 35,
      left: 12,
      right: 22,
      bottom: 26,
      containLabel: true,
    },
    xAxis: { ...(base(dark).xAxis as object), data: years, boundaryGap: false },
    yAxis: {
      ...(base(dark).yAxis as object),
      axisLabel: {
        color: dark ? "#a6b4ce" : "#596c87",
        formatter: (v: number) => (v >= 10000 ? `${v / 10000}万` : String(v)),
      },
    },
    series,
  };
}
export function ratioBars(
  rows: RecordRow[],
  kind: "incomeRatio" | "consumptionRatio",
  dark: boolean,
): EChartsOption {
  return {
    ...base(dark),
    grid: { top: 26, left: 6, right: 6, bottom: 8, containLabel: true },
    legend: { show: false },
    xAxis: { ...(base(dark).xAxis as object), data: rows.map((r) => r.city) },
    yAxis: { ...(base(dark).yAxis as object), min: 0, splitNumber: 3 },
    series: [
      {
        type: "bar",
        barWidth: 34,
        data: rows.map((r) => ({
          value: +r[kind].toFixed(3),
          itemStyle: {
            borderRadius: [7, 7, 0, 0],
            color: {
              type: "linear",
              x: 0,
              y: 0,
              x2: 0,
              y2: 1,
              colorStops: [
                { offset: 0, color: colors[r.city] + "b5" },
                { offset: 1, color: colors[r.city] + "12" },
              ],
            },
          },
        })),
        label: {
          show: true,
          position: "top",
          formatter: (p: any) => p.value.toFixed(2),
          color: dark ? "#c5d3ed" : "#64799a",
          fontWeight: 600,
          fontSize: 12,
        },
        markLine: {
          symbol: "none",
          silent: true,
          label: { show: false },
          lineStyle: { color: "#96a8bf", type: "dashed", opacity: 0.4 },
          data: [{ yAxis: 1 }],
        },
      },
    ],
  };
}
export function comparison(
  rows: RecordRow[],
  kind: "income" | "consumption",
  dark: boolean,
): EChartsOption {
  const u = kind === "income" ? "urbanIncome" : "urbanConsumption",
    r = kind === "income" ? "ruralIncome" : "ruralConsumption";
  return {
    ...base(dark),
    grid: { top: 32, left: 6, right: 8, bottom: 4, containLabel: true },
    legend: { ...(base(dark).legend as object), left: "center" },
    xAxis: { ...(base(dark).xAxis as object), data: rows.map((r) => r.city) },
    yAxis: {
      ...(base(dark).yAxis as object),
      axisLabel: {
        color: dark ? "#a6b4ce" : "#596c87",
        formatter: (v: number) => `${v / 10000}万`,
      },
      splitNumber: 4,
    },
    series: [
      {
        name: "城镇居民",
        type: "bar",
        barMaxWidth: 22,
        itemStyle: { color: "#6496fb", borderRadius: [4, 4, 0, 0] },
        data: rows.map((r) => r[u]),
      },
      {
        name: "农村居民",
        type: "bar",
        barMaxWidth: 22,
        itemStyle: { color: "#b7a5ee", borderRadius: [4, 4, 0, 0] },
        data: rows.map((x) => x[r]),
      },
    ],
  };
}
export function heatmap(
  rows: RecordRow[],
  cities: string[],
  years: number[],
  dark: boolean,
  key: "incomeRatio" | "consumptionRatio" = "incomeRatio",
): EChartsOption {
  const data = rows.map((r) => [
    years.indexOf(r.year),
    cities.indexOf(r.city),
    +r[key].toFixed(2),
  ]);
  const values = rows.map((r) => r[key]),
    min = Math.floor(Math.min(...values) * 10) / 10,
    max = Math.ceil(Math.max(...values) * 10) / 10;
  return {
    ...base(dark),
    grid: { top: 10, left: 4, right: 10, bottom: 44, containLabel: true },
    tooltip: {
      ...(base(dark).tooltip as object),
      trigger: "item",
      formatter: (p: any) =>
        `${cities[p.value[1]]} · ${years[p.value[0]]}<br/>城乡${key === "incomeRatio" ? "收入" : "消费"}比：<b>${p.value[2].toFixed(2)}</b>`,
    },
    legend: { show: false },
    xAxis: {
      ...(base(dark).xAxis as object),
      data: years,
      splitArea: { show: false },
      axisLabel: {
        color: dark ? "#a6b4ce" : "#596c87",
        fontSize: 12,
        interval: 0,
      },
    },
    yAxis: {
      type: "category",
      data: cities,
      inverse: true,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: dark ? "#a6b4ce" : "#71829c", fontSize: 12 },
    },
    visualMap: {
      min,
      max,
      orient: "horizontal",
      left: "center",
      bottom: 0,
      itemWidth: 8,
      itemHeight: 150,
      calculable: false,
      text: [`≥ ${max.toFixed(1)}`, `≤ ${min.toFixed(1)}`],
      textStyle: { color: dark ? "#93a3be" : "#8290a7", fontSize: 9 },
      inRange: {
        color: dark
          ? ["#263f56", "#4e6c88", "#7068b2"]
          : ["#e4f3ec", "#d8e9f9", "#ded5f5"],
      },
    },
    series: [
      {
        type: "heatmap",
        data,
        label: {
          show: years.length <= 10,
          fontSize: 12,
          color: dark ? "#e4edff" : "#566782",
          formatter: (p: any) => p.value[2].toFixed(2),
        },
        itemStyle: {
          borderWidth: 4,
          borderColor: dark ? "#1c2940" : "#f8faff",
          borderRadius: 5,
        },
        emphasis: {
          itemStyle: { shadowBlur: 10, shadowColor: "rgba(66,133,250,.3)" },
        },
      },
    ],
  };
}
export function metricTrend(
  rows: RecordRow[],
  cities: string[],
  years: number[],
  key: keyof RecordRow,
  dark: boolean,
  percent = false,
): EChartsOption {
  return {
    ...base(dark),
    xAxis: { ...(base(dark).xAxis as object), data: years, boundaryGap: false },
    yAxis: {
      ...(base(dark).yAxis as object),
      scale: true,
      axisLabel: {
        color: dark ? "#a6b4ce" : "#596c87",
        formatter: (v: number) =>
          percent ? `${v}%` : fmt(v, Math.abs(v) < 5 ? 1 : 0),
      },
    },
    series: cities.map((c) => ({
      name: c,
      type: "line",
      smooth: 0.25,
      symbolSize: 5,
      itemStyle: { color: colors[c] },
      lineStyle: { width: 2.5 },
      data: years.map(
        (y) => rows.find((r) => r.city === c && r.year === y)?.[key] ?? null,
      ),
    })) as any,
  };
}
export function growth(
  rows: RecordRow[],
  cities: string[],
  years: number[],
  kind: "income" | "consumption",
  dark: boolean,
): EChartsOption {
  const key = kind === "income" ? "ruralIncome" : "ruralConsumption";
  return {
    ...base(dark),
    xAxis: { ...(base(dark).xAxis as object), data: years },
    yAxis: {
      ...(base(dark).yAxis as object),
      axisLabel: { color: dark ? "#a6b4ce" : "#596c87", formatter: "{value}%" },
    },
    series: cities.map((c) => ({
      name: c,
      type: "line",
      smooth: 0.2,
      symbolSize: 5,
      itemStyle: { color: colors[c] },
      data: years.map((y) => {
        const now = rows.find((r) => r.city === c && r.year === y),
          prev = rows.find((r) => r.city === c && r.year === y - 1);
        // 基期为 0 或缺失时同比无定义，返回 null 让曲线断开，而不是画出 Infinity。
        if (!now || !prev) return null;
        const g = growthPct(prev[key], now[key]);
        return g === null ? null : +g.toFixed(2);
      }),
    })),
  };
}
export function structureBars(
  rows: StructureRow[],
  cities: string[],
  kind: string,
  group: string,
  dark: boolean,
  year = 2024,
): EChartsOption {
  const relevant = rows.filter((r) => r.kind === kind && r.group === group && r.year === year),
    categories = [...new Set(relevant.map((r) => r.category))];
  const palette = [
    "#6496fb",
    "#a68ae9",
    "#5fc5b0",
    "#f4b36b",
    "#7fb8ef",
    "#b5a1d9",
    "#82c8bd",
    "#becbdc",
  ];
  return {
    ...base(dark),
    grid: { top: 65, left: 5, right: 18, bottom: 8, containLabel: true },
    legend: { ...(base(dark).legend as object), itemGap: 12 },
    xAxis: { ...(base(dark).xAxis as object), data: cities },
    yAxis: {
      ...(base(dark).yAxis as object),
      max: 100,
      axisLabel: { color: dark ? "#a6b4ce" : "#596c87", formatter: "{value}%" },
    },
    series: categories.map((name, i) => ({
      name,
      type: "bar",
      stack: "total",
      barMaxWidth: 64,
      itemStyle: {
        color: palette[i],
        borderWidth: 0.5,
        borderColor: "rgba(255,255,255,.4)",
      },
      data: cities.map((city) => {
        const cs = relevant.filter((r) => r.city === city);
        if (cs.length !== (kind === 'income' ? 4 : 8)) return null;
        const total = cs.reduce((s, r) => s + r.value, 0);
        // 分项合计为 0 时占比无定义，留空而不是产生 NaN/Infinity。
        if (!total) return null;
        return +(
          (100 * (cs.find((r) => r.category === name)?.value ?? 0)) /
          total
        ).toFixed(2);
      }),
    })),
  };
}
export function scatter(
  rows: RecordRow[],
  cities: string[],
  dark: boolean,
  group: string,
  differenced: boolean,
): EChartsOption {
  const ik = group === "城镇" ? "urbanIncome" : "ruralIncome",
    ck = group === "城镇" ? "urbanConsumption" : "ruralConsumption";
  return {
    ...base(dark),
    grid: { top: 38, left: 20, right: 25, bottom: 32, containLabel: true },
    tooltip: {
      ...(base(dark).tooltip as object),
      trigger: "item",
      formatter: (p: any) =>
        `${p.seriesName} · ${p.value[2]}<br/>收入${differenced ? "增量" : ""}：${fmt(p.value[0])} 元<br/>消费${differenced ? "增量" : ""}：${fmt(p.value[1])} 元`,
    },
    xAxis: {
      ...(base(dark).yAxis as object),
      name: differenced ? "收入增量 / 元" : "人均收入 / 元",
      nameLocation: "middle",
      nameGap: 30,
      scale: true,
    },
    yAxis: {
      ...(base(dark).yAxis as object),
      name: differenced ? "消费增量 / 元" : "人均消费 / 元",
      scale: true,
    },
    series: cities.map((c) => {
      const rs = rows.filter((r) => r.city === c);
      return {
        name: c,
        type: "scatter",
        symbolSize: 12,
        itemStyle: {
          color: colors[c],
          opacity: 0.8,
          borderWidth: 2,
          borderColor: "rgba(255,255,255,.8)",
          shadowColor: colors[c] + "50",
          shadowBlur: 8,
        },
        emphasis: { scale: 1.5 },
        data: annualPairs(rs, ik, ck, differenced),
      };
    }),
  };
}
export function engel(
  records: RecordRow[],
  structure: StructureRow[],
  cities: string[],
  dark: boolean,
  year = 2024,
): EChartsOption {
  return {
    ...base(dark),
    grid: { top: 35, left: 14, right: 15, bottom: 10, containLabel: true },
    xAxis: { ...(base(dark).xAxis as object), data: cities },
    yAxis: {
      ...(base(dark).yAxis as object),
      axisLabel: { color: dark ? "#a6b4ce" : "#596c87", formatter: "{value}%" },
      min: 0,
    },
    series: ["城镇", "农村"].map((group, i) => ({
      name: `${group}居民`,
      type: "bar",
      barMaxWidth: 38,
      itemStyle: {
        color: i === 0 ? "#78a4f5" : "#b0a0e8",
        borderRadius: [6, 6, 0, 0],
      },
      label: {
        show: true,
        position: "top",
        formatter: "{c}%",
        fontSize: 12,
        color: dark ? "#bdd0ee" : "#7d8fae",
      },
      data: cities.map((city) => {
        const food = structure.find(
          (s) =>
            s.city === city &&
            s.year === year &&
            s.group === group &&
            s.kind === "consumption" &&
            s.category === "食品烟酒",
        );
        const total = records.find((r) => r.city === city && r.year === year)?.[
          group === "城镇" ? "urbanConsumption" : "ruralConsumption"
        ];
        return food && total ? +((food.value / total) * 100).toFixed(2) : null;
      }),
    })),
  };
}
export function radar(rows: RecordRow[], dark: boolean): EChartsOption {
  return {
    ...base(dark),
    tooltip: { ...(base(dark).tooltip as object), trigger: "item" },
    legend: { ...(base(dark).legend as object), bottom: 0, top: undefined },
    radar: {
      center: ["50%", "47%"],
      radius: "64%",
      indicator: [
        { name: "城镇收入", max: 100 },
        { name: "农村收入", max: 100 },
        { name: "城镇消费", max: 100 },
        { name: "农村消费", max: 100 },
        { name: "收入均衡", max: 100 },
        { name: "消费均衡", max: 100 },
      ],
      axisName: { color: dark ? "#a6b4ce" : "#78869f", fontSize: 12 },
      splitArea: {
        areaStyle: {
          color: ["rgba(125,154,230,.02)", "rgba(125,154,230,.04)"],
        },
      },
      splitLine: { lineStyle: { color: "rgba(125,154,230,.17)" } },
      axisLine: { lineStyle: { color: "rgba(125,154,230,.17)" } },
    },
    xAxis: undefined,
    yAxis: undefined,
    series: [
      {
        type: "radar",
        symbolSize: 4,
        lineStyle: { width: 2 },
        data: rows.map((r) => ({
          name: r.city,
          value: [
            "urbanIncome",
            "ruralIncome",
            "urbanConsumption",
            "ruralConsumption",
            "incomeRatio",
            "consumptionRatio",
          ].map((k) => r.normalized[k as keyof typeof r.normalized]),
          itemStyle: { color: colors[r.city] },
          areaStyle: { opacity: 0.05, color: colors[r.city] },
        })),
      },
    ],
  };
}
