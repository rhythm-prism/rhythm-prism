declare module "virtual:rp-local-mock-data" {
  const data: {
    moderator: import("./types/user").UserDetailInfo;
    chartDetail: Omit<import("./types/chart").ChartDetailInfo, "ranking">;
    ranking: import("./types/chart").ChartRankingRecord[];
    cases: import("./types/moderation").ChartModerationCase[];
  } | null;

  export default data;
}
