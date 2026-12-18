import type { ChartRankingRecord } from "../types/moderation";
import { authFetch } from "./http";
import { getMockRanking, isMockApiEnabled } from "./mockApi";

export async function fetchChartRanking(
  chartId: string,
  signal?: AbortSignal,
): Promise<ChartRankingRecord[]> {
  if (isMockApiEnabled()) {
    return getMockRanking();
  }

  const query = new URLSearchParams({
    chart_id: chartId,
    limit: "10",
  });
  const response = await authFetch(`/api/chart/ranking?${query}`, {
    signal,
    headers: { Accept: "application/json" },
  });
  if (!response.ok) {
    throw new Error(`ランキングの取得に失敗しました (${response.status})`);
  }
  const body = (await response.json()) as { records: ChartRankingRecord[] };
  return body.records;
}
