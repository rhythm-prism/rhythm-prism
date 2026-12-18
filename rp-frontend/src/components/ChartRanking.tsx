import { useEffect, useState } from "react";
import type { ChartRankingRecord } from "../types/moderation";
import { fetchChartRanking } from "../lib/rankingApi";
import { formatDate } from "../lib/format";

interface Props {
  chartId: string;
}

export default function ChartRanking({ chartId }: Props) {
  const [reloadId, setReloadId] = useState(0);
  const [result, setResult] = useState<{
    key: string;
    records: ChartRankingRecord[];
    error: string | null;
  } | null>(null);
  const requestKey = `${chartId}:${reloadId}`;

  useEffect(() => {
    const controller = new AbortController();
    fetchChartRanking(chartId, controller.signal)
      .then((records) => setResult({ key: requestKey, records, error: null }))
      .catch((cause: unknown) => {
        if (cause instanceof DOMException && cause.name === "AbortError") return;
        setResult({
          key: requestKey,
          records: [],
          error: cause instanceof Error ? cause.message : "不明なエラー",
        });
      });
    return () => controller.abort();
  }, [chartId, requestKey]);

  const currentResult = result?.key === requestKey ? result : null;
  const loading = currentResult === null;
  const records = currentResult?.records ?? [];
  const error = currentResult?.error ?? null;

  return (
    <section className="space-y-4 rounded-2xl border border-border bg-surface/80 p-5 sm:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-lg font-bold">スコアランキング</h2>
        <p className="text-xs text-muted">精度スコア順・各プレイヤーのベストリザルト</p>
      </div>

      {loading ? (
        <div className="space-y-2" aria-label="ランキングを読み込み中">
          {Array.from({ length: 3 }).map((_, index) => (
            <div key={index} className="h-12 animate-pulse rounded-lg bg-surface-2" />
          ))}
        </div>
      ) : error ? (
        <div className="rounded-xl border border-red-500/30 bg-red-500/5 p-4">
          <p role="alert" className="text-sm text-red-300">{error}</p>
          <button
            type="button"
            onClick={() => setReloadId((value) => value + 1)}
            className="mt-3 rounded-lg border border-border px-3 py-1.5 text-sm hover:bg-surface-2"
          >
            再試行
          </button>
        </div>
      ) : records.length === 0 ? (
        <p className="rounded-xl border border-dashed border-border px-4 py-8 text-center text-sm text-muted">
          まだランキング記録がありません。
        </p>
      ) : (
        <ol className="divide-y divide-border/70">
          {records.map((record, index) => (
            <li
              key={`${record.player}:${record.rank}:${record.createdAt}:${index}`}
              className="grid grid-cols-[2.5rem_minmax(0,1fr)_auto] items-center gap-3 py-3 first:pt-0 last:pb-0"
            >
              <span className={`text-center text-lg font-extrabold tabular-nums ${
                record.rank === 1 ? "text-amber-300" : record.rank === 2 ? "text-slate-300" : record.rank === 3 ? "text-orange-300" : "text-muted"
              }`}>
                {record.rank}
              </span>
              <span className="min-w-0">
                <span className="block truncate text-sm font-semibold">{record.player}</span>
                <span className="block text-xs text-muted">{formatDate(record.createdAt)}</span>
              </span>
              <span className="text-right">
                <span className="block font-bold tabular-nums">{record.accuracyScore.toLocaleString()}</span>
                <span className="block text-xs text-muted">スコア {record.score.toLocaleString()}</span>
              </span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
