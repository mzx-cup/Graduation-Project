import type { InjectionKey, ShallowRef } from "vue";
export interface ChartActions {
  exportPng: (title: string) => Promise<void>;
  reset: () => void;
}
export const chartActionsKey: InjectionKey<ShallowRef<ChartActions | null>> =
  Symbol("chart-actions");
