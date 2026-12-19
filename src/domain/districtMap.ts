export type DistrictFact = {
  year: number; region: string; city: string; indicator: string; population: string;
  frequency: string; statistic: string; value: number; unit: string; source_url: string;
};

export type MapLayer = "income" | "spending" | "gap" | "coverage";

/** Official short names in older facts → the full administrative name used by GeoJSON. */
export const REGION_ALIASES: Record<string, Record<string, string>> = {
  重庆: {
    彭水县: "彭水苗族土家族自治县",
    酉阳县: "酉阳土家族苗族自治县",
    石柱县: "石柱土家族自治县",
    秀山县: "秀山土家族苗族自治县",
    梁平县: "梁平区",
  },
};

const clean = (value: string) => value.trim();

export function matchRegion(city: string, region: string, boundaries: readonly string[]): string | null {
  const raw = clean(region);
  if (boundaries.includes(raw)) return raw;
  const alias = REGION_ALIASES[city]?.[raw];
  return alias && boundaries.includes(alias) ? alias : null;
}

/** Map facts onto boundary names. Direct names win over an alias for the same cell. */
export function alignFacts(facts: readonly DistrictFact[], city: string, boundaries: readonly string[]) {
  const items: { fact: DistrictFact; direct: boolean }[] = [];
  const aliases = new Map<string, string>();
  const excluded = new Set<string>();
  for (const fact of facts) {
    const raw = clean(fact.region);
    const name = matchRegion(city, raw, boundaries);
    if (!name) { if (raw !== city) excluded.add(raw); continue; }
    const direct = raw === name;
    if (!direct) aliases.set(raw, name);
    items.push({ fact: { ...fact, region: name }, direct });
  }
  // A source may publish both 梁平县 (before rename) and 梁平区 (after). Keep both
  // unless they describe the same year/indicator/group; then prefer the direct name.
  const chosen = new Map<string, { fact: DistrictFact; direct: boolean }>();
  for (const item of items) {
    const { fact } = item;
    const key = [fact.region, fact.year, fact.indicator, fact.population, fact.unit, fact.statistic, fact.frequency].join("|");
    const old = chosen.get(key);
    if (!old || (item.direct && !old.direct)) chosen.set(key, item);
  }
  return { items: [...chosen.values()].map((item) => item.fact), aliases: Object.fromEntries(aliases), excluded: [...excluded] };
}

export type FactLookup = Map<string, DistrictFact[]>;

export function indexFacts(facts: readonly DistrictFact[]): FactLookup {
  const index: FactLookup = new Map();
  for (const row of facts) {
    const key = row.region + "|" + row.year;
    const list = index.get(key) ?? [];
    list.push(row);
    index.set(key, list);
  }
  return index;
}

export type MetricValue = { value: number | null; unit: string; source: string };

export function valueAt(index: FactLookup, region: string, year: number, layer: MapLayer, population: string): MetricValue {
  const items = index.get(region + "|" + year) ?? [];
  if (layer === "coverage") return { value: items.length || null, unit: "条", source: "" };
  if (layer === "gap") {
    const income = items.filter((item) => item.indicator === "可支配收入");
    const urban = income.find((item) => item.population === "城镇");
    const rural = income.find((item) => item.population === "农村");
    return {
      value: urban && rural && rural.value > 0 && urban.unit === rural.unit ? urban.value / rural.value : null,
      unit: "倍", source: "",
    };
  }
  const indicator = layer === "spending" ? "消费支出" : "可支配收入";
  const row = items.find((item) => item.indicator === indicator && item.population === population);
  return { value: row?.value ?? null, unit: row?.unit ?? "元/人", source: row?.source_url ?? "" };
}

export function coverageByYear(index: FactLookup, boundaries: readonly string[], years: readonly number[], layer: MapLayer, population: string) {
  return years.map((year) => ({
    year,
    count: boundaries.filter((region) => valueAt(index, region, year, layer, population).value !== null).length,
    total: boundaries.length,
  }));
}

/** Latest year with the largest number of coloured districts. */
export function bestCoverageYear(stats: readonly { year: number; count: number }[]) {
  let best: (typeof stats)[number] | undefined;
  for (const item of stats) {
    if (item.count <= 0) continue;
    if (!best || item.count > best.count || (item.count === best.count && item.year > best.year)) best = item;
  }
  return best;
}

/** Jump to a well-covered year only when the current view would mostly be blank. */
export function preferCoverageYear(stats: readonly { year: number; count: number }[], current: number, total: number) {
  const currentCount = stats.find((item) => item.year === current)?.count ?? 0;
  const best = bestCoverageYear(stats);
  if (!best || best.count <= currentCount) return null;
  const sparse = currentCount === 0 || currentCount * 2 < total;
  return sparse && best.year !== current ? best : null;
}
