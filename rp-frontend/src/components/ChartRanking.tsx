import type { ChartRankingRecord } from "../types/chart";
import { formatDate } from "../lib/format";

interface Props {
  records: ChartRankingRecord[];
}

export default function ChartRanking({ records }: Props) {
  return (
    <section className="space-y-4 rounded-2xl border border-border bg-surface/80 p-5 sm:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-lg font-bold">スコアランキング</h2>
        <p className="text-xs text-muted">精度スコア順・各プレイヤーのベストリザルト</p>
      </div>

      {records.length === 0 ? (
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
