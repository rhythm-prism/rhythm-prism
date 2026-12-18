import type { ChartDetailInfo } from "../types/chart";
import type { UserDetailInfo } from "../types/user";
import type {
  ChartModerationAction,
  ChartModerationCase,
} from "../types/moderation";
import localMockData from "virtual:rp-local-mock-data";

export const MOCK_MODE_KEY = "rp-frontend-mock-mode";
const mockData = import.meta.env.DEV ? localMockData : null;
export const MOCK_MODERATOR: UserDetailInfo | null = mockData?.moderator ?? null;
export const MOCK_CHART_ID = mockData?.chartDetail.id ?? null;

export function isMockApiEnabled(): boolean {
  return (
    import.meta.env.DEV &&
    mockData !== null &&
    typeof window !== "undefined" &&
    window.localStorage.getItem(MOCK_MODE_KEY) === "1"
  );
}

export function getMockChartDetail(chartId: string): ChartDetailInfo {
  if (!mockData) throw new Error("ローカルモックデータは開発環境でのみ使用できます");
  return {
    ...mockData.chartDetail,
    id: chartId,
    ranking: mockData.ranking.map((record) => ({ ...record })),
  };
}

let mockCases: ChartModerationCase[] =
  mockData?.cases.map((record) => ({ ...record, articleClauses: [...record.articleClauses] })) ?? [];

export async function getMockCases(chartId?: string): Promise<ChartModerationCase[]> {
  if (!mockData) throw new Error("ローカルモックデータは開発環境でのみ使用できます");
  await new Promise((resolve) => setTimeout(resolve, 180));
  return mockCases
    .filter((record) => !chartId || record.chartId === chartId)
    .map((record) => ({ ...record, articleClauses: [...record.articleClauses] }));
}

export async function createMockCase(
  data: { chartId: string; articleClauses: string[]; action: ChartModerationAction },
): Promise<ChartModerationCase> {
  await new Promise((resolve) => setTimeout(resolve, 250));
  if (!mockData) throw new Error("ローカルモックデータは開発環境でのみ使用できます");
  const record: ChartModerationCase = {
    id: `mock-case-${Date.now()}`,
    chartId: data.chartId,
    chartTitle: mockData.chartDetail.title,
    offenderUserId: mockData.chartDetail.authorUser.id,
    offenderName: mockData.chartDetail.author,
    operatorUserId: mockData.moderator.id,
    operatorName: mockData.moderator.name,
    articleClauses: [...data.articleClauses],
    action: data.action,
    createdAt: Math.floor(Date.now() / 1000),
    dmStatus: "sent",
    channelStatus: "sent",
  };
  mockCases = [record, ...mockCases];
  return record;
}

export async function retryMockCase(caseId: string): Promise<ChartModerationCase> {
  if (!mockData) throw new Error("ローカルモックデータは開発環境でのみ使用できます");
  await new Promise((resolve) => setTimeout(resolve, 180));
  const record = mockCases.find((item) => item.id === caseId);
  if (!record) throw new Error("モック履歴が見つかりません");
  record.dmStatus = "sent";
  record.channelStatus = "sent";
  return { ...record, articleClauses: [...record.articleClauses] };
}
