import { useCallback, useEffect, useState } from "react";
import type { FormEvent } from "react";
import type { ChartModerationCase, ChartModerationAction, NotificationStatus } from "../types/moderation";
import { fetchChartModerationCases, retryChartModerationNotifications } from "../lib/moderationApi";
import { formatDateTime } from "../lib/charterAuth";
import { useAuth } from "../auth/context";
import { PERMISSION } from "../lib/constants";
import { isMockApiEnabled } from "../lib/mockApi";

interface Props {
  onBack: () => void;
}

const ACTION_LABELS: Record<ChartModerationAction, string> = {
  warning: "厳重注意",
  set_r18: "R18譜面に再設定",
  private: "非公開",
  delete: "削除",
};

const STATUS_LABELS: Record<NotificationStatus, { label: string; className: string }> = {
  pending: { label: "送信待ち", className: "text-amber-300" },
  sent: { label: "送信済み", className: "text-emerald-300" },
  failed: { label: "送信失敗", className: "text-red-300" },
};

export default function ModerationHistory({ onBack }: Props) {
  const { user } = useAuth();
  const [cases, setCases] = useState<ChartModerationCase[]>([]);
  const [chartId, setChartId] = useState("");
  const [filter, setFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [offset, setOffset] = useState(0);
  const [nextOffset, setNextOffset] = useState<number | null>(null);

  const reload = useCallback(async (selectedChartId = filter, selectedOffset = offset) => {
    setLoading(true);
    setError(null);
    try {
      const page = await fetchChartModerationCases(selectedChartId || undefined, selectedOffset);
      setCases(page.cases);
      setNextOffset(page.nextOffset);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "不明なエラー");
    } finally {
      setLoading(false);
    }
  }, [filter, offset]);

  useEffect(() => {
    void reload();
  }, [reload]);

  async function retry(caseId: string) {
    setRetryingId(caseId);
    setNotice(null);
    try {
      await retryChartModerationNotifications(caseId);
      setNotice("通知の再送を受け付けました。状態は更新ボタンで確認できます。");
      await reload();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "通知の再送に失敗しました");
    } finally {
      setRetryingId(null);
    }
  }

  function applyFilter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFilter(chartId.trim());
    setOffset(0);
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={onBack}
          className="rounded-lg border border-border bg-surface px-3 py-2 text-sm text-muted transition-colors hover:text-text"
        >
          ← 戻る
        </button>
        <h1 className="text-2xl font-extrabold tracking-tight">違反譜面対処履歴</h1>
        {isMockApiEnabled() && (
          <span className="rounded-full bg-amber-400/15 px-2.5 py-1 text-xs font-semibold text-amber-300">
            モックデータ
          </span>
        )}
        <button
          type="button"
          onClick={() => void reload()}
          disabled={loading}
          className="ml-auto rounded-lg border border-border bg-surface px-3 py-2 text-sm text-muted transition-colors hover:text-text disabled:opacity-50"
        >
          更新
        </button>
      </div>

      <form onSubmit={applyFilter} className="flex gap-2 rounded-2xl border border-border bg-surface p-3">
        <label htmlFor="moderation-chart-filter" className="sr-only">譜面IDで絞り込む</label>
        <input
          id="moderation-chart-filter"
          value={chartId}
          onChange={(event) => setChartId(event.target.value)}
          placeholder="譜面IDで絞り込み（任意）"
          className="min-w-0 flex-1 rounded-lg border border-border bg-bg px-3 py-2 text-sm"
        />
        <button
          type="submit"
          disabled={loading}
          className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
        >
          検索
        </button>
      </form>

      {notice && <p role="status" className="text-sm text-emerald-300">{notice}</p>}

      {loading ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }).map((_, index) => (
            <div key={index} className="h-40 animate-pulse rounded-2xl border border-border bg-surface" />
          ))}
        </div>
      ) : error ? (
        <div className="rounded-2xl border border-red-500/30 bg-red-500/5 p-5">
          <p role="alert" className="font-semibold">対処履歴の読み込みに失敗しました</p>
          <p className="mt-1 text-sm text-muted">{error}</p>
          <button
            type="button"
            onClick={() => void reload()}
            className="mt-4 rounded-lg border border-border px-3 py-2 text-sm hover:bg-surface-2"
          >
            再試行
          </button>
        </div>
      ) : cases.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-border py-16 text-center">
          <p className="font-semibold">該当する対処履歴はありません</p>
        </div>
      ) : (
        <ul className="space-y-3">
          {cases.map((record) => (
            <li key={record.id} className="space-y-3 rounded-2xl border border-border bg-surface p-4 sm:p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="font-bold">{record.chartTitle}</p>
                  <p className="mt-1 text-xs text-muted">譜面ID: {record.chartId} ・ 履歴ID: {record.id}</p>
                </div>
                <span className="rounded-lg bg-prism-4/15 px-3 py-1.5 text-sm font-bold text-prism-4">
                  {ACTION_LABELS[record.action]}
                </span>
              </div>
              <dl className="grid gap-x-5 gap-y-2 text-sm sm:grid-cols-2">
                <div><dt className="text-xs text-muted">違反者</dt><dd>{record.offenderName} <span className="text-xs text-muted">({record.offenderUserId})</span></dd></div>
                <div><dt className="text-xs text-muted">対処者</dt><dd>{record.operatorName} <span className="text-xs text-muted">({record.operatorUserId})</span></dd></div>
                <div><dt className="text-xs text-muted">違反条項</dt><dd>{record.articleClauses.join("、")}</dd></div>
                <div><dt className="text-xs text-muted">対処日時</dt><dd>{formatDateTime(record.createdAt)}</dd></div>
              </dl>
              <div className="flex flex-wrap items-center gap-x-5 gap-y-2 border-t border-border/70 pt-3 text-xs">
                <span>投稿者DM: <strong className={STATUS_LABELS[record.dmStatus].className}>{STATUS_LABELS[record.dmStatus].label}</strong></span>
                <span>運営チャンネル: <strong className={STATUS_LABELS[record.channelStatus].className}>{STATUS_LABELS[record.channelStatus].label}</strong></span>
                {(record.dmStatus === "failed" || record.channelStatus === "failed") && (
                  <button
                    type="button"
                    onClick={() => void retry(record.id)}
                    disabled={retryingId === record.id || (user?.permission ?? 0) < PERMISSION.MODERATOR}
                    className="rounded-lg border border-border px-3 py-1.5 text-xs font-semibold hover:bg-surface-2 disabled:opacity-50"
                  >
                    {retryingId === record.id ? "再送中…" : "失敗した通知を再送"}
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}

      {!loading && !error && (offset > 0 || nextOffset !== null) && (
        <div className="flex items-center justify-between">
          <button
            type="button"
            onClick={() => setOffset((current) => Math.max(0, current - 100))}
            disabled={offset === 0}
            className="rounded-lg border border-border px-3 py-2 text-sm disabled:opacity-40"
          >
            新しい履歴
          </button>
          <button
            type="button"
            onClick={() => {
              if (nextOffset !== null) setOffset(nextOffset);
            }}
            disabled={nextOffset === null}
            className="rounded-lg border border-border px-3 py-2 text-sm disabled:opacity-40"
          >
            古い履歴
          </button>
        </div>
      )}
    </div>
  );
}
