import type { ChartDetailInfo } from "../types/chart";
import type { UserDetailInfo } from "../types/user";
import type {
  ChartModerationAction,
  ChartModerationCase,
  ChartRankingRecord,
} from "../types/moderation";

export const MOCK_MODE_KEY = "rp-frontend-mock-mode";

export function isMockApiEnabled(): boolean {
  return (
    import.meta.env.DEV &&
    typeof window !== "undefined" &&
    window.localStorage.getItem(MOCK_MODE_KEY) === "1"
  );
}

export const MOCK_MODERATOR: UserDetailInfo = {
  id: "mock-moderator",
  name: "デモ運営",
  iconUrl: "",
  profile: "フロントエンドのモック確認用アカウントです。",
  discordId: 1234567890123456,
  discordName: "demo-moderator",
  sonolusId: "demo-moderator",
  sonolusHandle: 12345,
  sonolusName: "デモ運営",
  warningCount: 0,
  permission: 80,
};

const MOCK_CHART_DETAIL: ChartDetailInfo = {
  id: "mock-chart-001",
  rating: 28,
  title: "モック譜面「星空のテスト」",
  composer: "Demo Composer",
  vocal: "Demo Vocal",
  author: "デモ投稿者",
  genre: 3,
  difficulty: 5,
  collabo: false,
  r18: false,
  likes: 42,
  firstPublishedAt: 1797500000,
  jacket: null,
  publishStatus: 100,
  events: [],
  tags: [],
  isLiked: null,
  authorUser: {
    id: "mock-chart-author",
    name: "demo-author",
    iconUrl: "",
  },
  description: "違反譜面対処とランキング表示を試すためのダミー譜面です。",
  updatedAt: 1797500000,
  conversionStatus: 7,
};

export function getMockChartDetail(chartId: string): ChartDetailInfo {
  return { ...MOCK_CHART_DETAIL, id: chartId };
}

const MOCK_RANKING: ChartRankingRecord[] = [
  { rank: 1, player: "PrismPlayer", score: 1000000, accuracyScore: 1000000, createdAt: 1797480000 },
  { rank: 2, player: "BlueComet", score: 999840, accuracyScore: 999840, createdAt: 1797470000 },
  { rank: 2, player: "LimeBeat", score: 999700, accuracyScore: 999840, createdAt: 1797460000 },
  { rank: 4, player: "Starfall", score: 998520, accuracyScore: 998520, createdAt: 1797450000 },
  { rank: 5, player: "RhythmFox", score: 997120, accuracyScore: 997120, createdAt: 1797440000 },
];

export function getMockRanking(): ChartRankingRecord[] {
  return MOCK_RANKING.map((record) => ({ ...record }));
}

let mockCases: ChartModerationCase[] = [
  {
    id: "mock-case-001",
    chartId: "mock-chart-001",
    chartTitle: MOCK_CHART_DETAIL.title,
    offenderUserId: "mock-chart-author",
    offenderName: "デモ投稿者",
    operatorUserId: MOCK_MODERATOR.id,
    operatorName: MOCK_MODERATOR.name,
    articleClauses: ["第6条4項"],
    action: "private",
    createdAt: 1797501000,
    dmStatus: "sent",
    channelStatus: "sent",
  },
  {
    id: "mock-case-002",
    chartId: "demo-chart-002",
    chartTitle: "モック譜面「お知らせ確認用」",
    offenderUserId: "mock-user-002",
    offenderName: "テストユーザー",
    operatorUserId: MOCK_MODERATOR.id,
    operatorName: MOCK_MODERATOR.name,
    articleClauses: ["第7条1項"],
    action: "set_r18",
    createdAt: 1797400000,
    dmStatus: "failed",
    channelStatus: "sent",
  },
];

export async function getMockCases(chartId?: string): Promise<ChartModerationCase[]> {
  await new Promise((resolve) => setTimeout(resolve, 180));
  return mockCases
    .filter((record) => !chartId || record.chartId === chartId)
    .map((record) => ({ ...record, articleClauses: [...record.articleClauses] }));
}

export async function createMockCase(
  data: { chartId: string; articleClauses: string[]; action: ChartModerationAction },
): Promise<ChartModerationCase> {
  await new Promise((resolve) => setTimeout(resolve, 250));
  const record: ChartModerationCase = {
    id: `mock-case-${Date.now()}`,
    chartId: data.chartId,
    chartTitle: getMockChartDetail(data.chartId).title,
    offenderUserId: "mock-chart-author",
    offenderName: "デモ投稿者",
    operatorUserId: MOCK_MODERATOR.id,
    operatorName: MOCK_MODERATOR.name,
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
  await new Promise((resolve) => setTimeout(resolve, 180));
  const record = mockCases.find((item) => item.id === caseId);
  if (!record) throw new Error("モック履歴が見つかりません");
  record.dmStatus = "sent";
  record.channelStatus = "sent";
  return { ...record, articleClauses: [...record.articleClauses] };
}
