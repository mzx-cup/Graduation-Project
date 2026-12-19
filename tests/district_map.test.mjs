import { test } from "node:test";
import assert from "node:assert/strict";
import {
  matchRegion, alignFacts, indexFacts, valueAt, coverageByYear,
  bestCoverageYear, preferCoverageYear,
} from "../src/domain/districtMap.ts";

const fact = (overrides = {}) => ({
  year: 2023, region: "渝中区", city: "重庆", indicator: "可支配收入",
  population: "全体", frequency: "annual", statistic: "level", value: 50000,
  unit: "元/人", source_url: "https://example.test/source", ...overrides,
});

test("历史县名按行政区归并，非标准单元不匹配", () => {
  assert.equal(matchRegion("重庆", "梁平县", ["梁平区"]), "梁平区");
  assert.equal(matchRegion("重庆", " 彭水县 ", ["彭水苗族土家族自治县"]), "彭水苗族土家族自治县");
  assert.equal(matchRegion("重庆", "綦江区(不含万盛)", ["綦江区"]), null);
  assert.equal(matchRegion("重庆", "万盛经开区", ["綦江区"]), null);
  assert.equal(matchRegion("北京", "梁平县", ["梁平区"]), null);
  assert.equal(matchRegion("重庆", "渝中区", ["渝中区"]), "渝中区");
});

test("同格同时有旧称和标准名时保留标准名，空缺格用旧称补齐", () => {
  const boundaries = ["梁平区", "万州区"];
  const rows = alignFacts([
    fact({ region: "梁平县", year: 2017, value: 30000 }),
    fact({ region: "梁平区", year: 2017, value: 31000, source_url: "direct" }),
    fact({ region: "梁平县", year: 2016, value: 28000 }),
    fact({ region: "梁平县", year: 2017, population: "农村", value: 18000 }),
    fact({ region: "万州区", year: 2016, value: 27000 }),
  ], "重庆", boundaries);
  assert.equal(rows.items.length, 4);
  const direct = rows.items.find((r) => r.year === 2017 && r.population === "全体");
  assert.equal(direct.region, "梁平区");
  assert.equal(direct.value, 31000);
  assert.equal(rows.items.find((r) => r.year === 2016).region, "梁平区");
  assert.equal(rows.items.find((r) => r.population === "农村").region, "梁平区");
  assert.deepEqual(rows.aliases, { 梁平县: "梁平区" });
  assert.deepEqual(rows.excluded, []);
});

test("未匹配到官方边界的口径保留在库中但不进入地图", () => {
  const rows = alignFacts([
    fact({ region: "綦江区(不含万盛)" }),
    fact({ region: "万盛经开区" }),
    fact({ region: "两江新区" }),
    fact({ region: "綦江区" }),
  ], "重庆", ["綦江区"]);
  assert.equal(rows.items.length, 1);
  assert.equal(rows.items[0].region, "綦江区");
  assert.deepEqual(rows.excluded.sort(), ["两江新区", "万盛经开区", "綦江区(不含万盛)"].sort());
});

test("指标取值按图层、城乡和年份区分，缺测返回 null", () => {
  const aligned = alignFacts([
    fact({ region: "渝中区", population: "全体", value: 50000 }),
    fact({ region: "渝中区", population: "城镇", value: 60000 }),
    fact({ region: "渝中区", population: "农村", value: 30000 }),
    fact({ region: "渝中区", population: "全体", indicator: "消费支出", value: 32000, unit: "元/人" }),
  ], "重庆", ["渝中区"]).items;
  const index = indexFacts(aligned);
  assert.equal(valueAt(index, "渝中区", 2023, "income", "全体").value, 50000);
  assert.equal(valueAt(index, "渝中区", 2023, "spending", "城镇").value, null);
  assert.equal(valueAt(index, "渝中区", 2023, "gap", "全体").value, 2);
  assert.equal(valueAt(index, "渝中区", 2023, "coverage", "全体").value, 4);
  assert.equal(valueAt(index, "江北区", 2023, "income", "全体").value, null);
  assert.equal(valueAt(index, "渝中区", 2022, "coverage", "全体").value, null);
});

test("城乡收入比不拿百分比或零作为有效值", () => {
  const rows = alignFacts([
    fact({ region: "A区", population: "城镇", value: 50000 }),
    fact({ region: "A区", population: "农村", value: 0 }),
    fact({ region: "B区", population: "城镇", value: 50000 }),
    fact({ region: "B区", population: "农村", value: 25000, unit: "%" }),
  ], "重庆", ["A区", "B区"]).items;
  const index = indexFacts(rows);
  assert.equal(valueAt(index, "A区", 2023, "gap", "全体").value, null);
  assert.equal(valueAt(index, "B区", 2023, "gap", "全体").value, null);
});

test("覆盖统计逐年计数，优先定位覆盖最高的年份（并列取较近）", () => {
  const boundaries = ["A区", "B区", "C区"];
  const rows = alignFacts([
    fact({ region: "A区", year: 2022, value: 10 }),
    fact({ region: "B区", year: 2022, value: 20 }),
    fact({ region: "C区", year: 2022, value: 30 }),
    fact({ region: "A区", year: 2023, value: 11 }),
    fact({ region: "B区", year: 2023, value: 21 }),
    fact({ region: "A区", year: 2024, value: 12 }),
    fact({ region: "B区", year: 2024, value: 22 }),
    fact({ region: "A区", year: 2024, population: "城镇", value: 15 }),
    fact({ region: "A区", year: 2024, indicator: "消费支出", value: 8 }),
  ], "重庆", boundaries).items;
  const index = indexFacts(rows);
  const coverage = coverageByYear(index, boundaries, [2022, 2023, 2024, 2025], "income", "全体");
  assert.deepEqual(coverage.map((item) => item.count), [3, 2, 2, 0]);
  assert.deepEqual(bestCoverageYear(coverage), { year: 2022, count: 3, total: 3 });
  assert.deepEqual(bestCoverageYear(coverage.slice(1, 3)), { year: 2024, count: 2, total: 3 });
  assert.equal(bestCoverageYear([{ year: 2025, count: 0 }]), undefined);
});

test("仅在当前年份过稀时推荐覆盖更好的年份", () => {
  const stats = [{ year: 2022, count: 3 }, { year: 2027, count: 12 }, { year: 2026, count: 12 }];
  assert.deepEqual(preferCoverageYear(stats, 2022, 16), { year: 2027, count: 12 });
  assert.equal(preferCoverageYear(stats, 2027, 16), null);
  assert.equal(preferCoverageYear(stats, 2027, 12), null);
  assert.deepEqual(preferCoverageYear([{ year: 2025, count: 1 }, { year: 2024, count: 8 }], 2025, 16), { year: 2024, count: 8 });
  assert.equal(preferCoverageYear(stats, 2022, 4), null);
  assert.equal(preferCoverageYear([{ year: 2025, count: 0 }], 2025, 16), null);
});
