export type ChartModerationAction = "warning" | "set_r18" | "private" | "delete";
export type NotificationStatus = "pending" | "sent" | "failed";

export interface ChartRankingRecord {
  rank: number;
  player: string;
  score: number;
  accuracyScore: number;
  createdAt: number;
}

export interface ChartModerationCase {
  id: string;
  chartId: string;
  chartTitle: string;
  offenderUserId: string;
  offenderName: string;
  operatorUserId: string;
  operatorName: string;
  articleClauses: string[];
  action: ChartModerationAction;
  createdAt: number;
  dmStatus: NotificationStatus;
  channelStatus: NotificationStatus;
}

export interface ChartModerationCreateData {
  chartId: string;
  articleClauses: string[];
  action: ChartModerationAction;
}
