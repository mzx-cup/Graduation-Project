export type Metric =
  | "urbanIncome"
  | "ruralIncome"
  | "urbanConsumption"
  | "ruralConsumption";
export type ScoreKey = Metric | "incomeRatio" | "consumptionRatio";
export interface RecordRow {
  city: string;
  year: number;
  urbanIncome: number;
  ruralIncome: number;
  urbanConsumption: number;
  ruralConsumption: number;
  incomeRatio: number;
  consumptionRatio: number;
  incomeGap: number;
  consumptionGap: number;
  urbanRate: number;
  ruralRate: number;
  score: number;
  sourceIds: number[];
  normalized: Record<ScoreKey, number>;
}
export interface StructureRow {
  city: string;
  year: number;
  group: string;
  kind: string;
  category: string;
  value: number;
  sourceId: number;
}
export interface Source {
  id: number;
  title: string;
  table: string;
  coverage: string;
  indicator: string;
  url: string;
  localFile: string;
  sha256: string;
  checked: string;
}
export interface Audit {
  城市: string;
  年份: number;
  指标: string;
  原文件值: number;
  核验值: number;
  结果: string;
  来源编号: number;
  来源链接: string;
  差异类别?: string;
}
export interface SecondaryCheck {
  城市: string;
  年份: number;
  指标: string;
  主选年鉴值: number;
  独立发布值: number;
  状态: string;
  主选来源: string;
  独立发布来源: string;
  独立发布日期: string;
  取值策略: string;
}
export interface Dataset {
  meta: {
    updated: string;
    cities: string[];
    startYear: number;
    endYear: number;
    defaultStart: number;
    defaultEnd: number;
    verifiedCells: number;
    correctedCells: number;
    coreCells: number;
    targetCoreCells: number;
    nationalCells: number;
    weights: Record<ScoreKey, number>;
    calibration: string;
    structureYears?: number[];
    datasetVersion?: string;
    precisionCells?: number;
    substantiveCells?: number;
    sourceConflictCells?: number;
  };
  records: RecordRow[];
  national: RecordRow[];
  structure: StructureRow[];
  sources: Source[];
  audit: Audit[];
  corrections: Audit[];
  secondaryChecks: SecondaryCheck[];
  sourceConflicts: SecondaryCheck[];
  quality?: QualityReport;
  clustering?: ClusteringResult;
}
export interface QualityReport {runId:string;engine:string;executionMode:string;rawRows:number;validBeforeDedup:number;cleanedRows:number;coreFactRows:number;auxiliaryFactRows:number;historicalExcluded:number;rejectedRows:number;duplicateVersions:number;sourceConflictKeys:number;targetRows:number;targetReached:boolean;countDefinition:string;teacherSampleDefinitionConfirmed:boolean;coreCoverage:{actual:number;expected:number;percent:number};consumptionStructureCoverage:{actual:number;expected:number;percent:number};imputedRows:number;independentCityYearCount:number;populationYearCount:number;warnings:string[];}
export interface PipelineRun {id:string;status:string;startedAt:string;finishedAt:string|null;currentStage:string;stages:({name:string;seconds:number}&Record<string,unknown>)[];summary:Partial<QualityReport>;error:string|null;}
export interface ClusteringResult {algorithm:string;mode:string;seed:number;features:string[];standardization:string;sampleCount:number;selectedK:number;silhouette:number;candidates:{k:number;silhouette:number;sse:number;clusterSizes:Record<string,number>;eligible:boolean}[];clusters:{cluster:number;count:number;income:number;consumption:number;consumptionRate:number;populationCounts:Record<string,number>}[];points:{city:string;year:number;population:string;income:number;consumption:number;consumption_rate:number;cluster:number}[];period:string;limitations:string[];}
