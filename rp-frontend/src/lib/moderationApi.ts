import type {
  ChartModerationCase,
  ChartModerationCreateData,
} from "../types/moderation";
import { authFetch } from "./http";
import {
  createMockCase,
  getMockCases,
  isMockApiEnabled,
  retryMockCase,
} from "./mockApi";

async function responseError(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (body?.detail) return body.detail;
  } catch {
    // Use the status code when the response is not JSON.
  }
  return String(response.status);
}

export async function fetchChartModerationCases(
  chartId?: string,
  offset = 0,
  signal?: AbortSignal,
): Promise<{ cases: ChartModerationCase[]; nextOffset: number | null }> {
  if (isMockApiEnabled()) {
    return { cases: await getMockCases(chartId), nextOffset: null };
  }

  const query = new URLSearchParams({ limit: "100", offset: String(offset) });
  if (chartId) query.set("chart_id", chartId);
  const response = await authFetch(`/api/moderation/chart-cases?${query}`, {
    signal,
    headers: { Accept: "application/json" },
  });
  if (!response.ok) throw new Error(await responseError(response));
  return (await response.json()) as {
    cases: ChartModerationCase[];
    nextOffset: number | null;
  };
}

export async function submitChartModeration(
  data: ChartModerationCreateData,
  signal?: AbortSignal,
): Promise<ChartModerationCase> {
  if (isMockApiEnabled()) return createMockCase(data);

  const response = await authFetch("/api/moderation/chart-cases", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
    signal,
  });
  if (!response.ok) throw new Error(await responseError(response));
  return (await response.json()) as ChartModerationCase;
}

export async function retryChartModerationNotifications(
  caseId: string,
  signal?: AbortSignal,
): Promise<ChartModerationCase> {
  if (isMockApiEnabled()) return retryMockCase(caseId);

  const response = await authFetch(
    `/api/moderation/chart-cases/${encodeURIComponent(caseId)}/retry`,
    { method: "POST", signal },
  );
  if (!response.ok) throw new Error(await responseError(response));
  return (await response.json()) as ChartModerationCase;
}
