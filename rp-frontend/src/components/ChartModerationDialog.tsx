import { useMemo, useState } from "react";
import type { ChartModerationAction } from "../types/moderation";
import type { ChartDetailInfo } from "../types/chart";
import { submitChartModeration } from "../lib/moderationApi";
import { TERMS_CLAUSES } from "./Terms";

interface Props {
  chart: ChartDetailInfo;
  canDelete: boolean;
  onClose: () => void;
  onDone: () => void;
}

const ACTION_OPTIONS: Array<{
  value: ChartModerationAction;
  label: string;
  detail: string;
}> = [
  { value: "warning", label: "厳重注意", detail: "譜面の状態は変更せず、注意を通知します。" },
  { value: "set_r18", label: "R18譜面に再設定", detail: "譜面をR18として扱います。" },
  { value: "private", label: "非公開", detail: "譜面を非公開にします。" },
  { value: "delete", label: "削除", detail: "譜面を論理削除します（管理者のみ）。" },
];

function getDmPreview(chartTitle: string, clauses: string[], action: ChartModerationAction): string {
  const actionText: Record<ChartModerationAction, string> = {
    warning: "運営から厳重注意を行います。",
    set_r18: "譜面をR18に再設定しました。",
    private: "譜面を非公開にしました。",
    delete: "譜面を削除しました。",
  };
  const followUp = action === "private"
    ? "再度公開する場合は、違反箇所を修正したうえで投稿してください。"
    : action === "set_r18"
      ? "再公開する場合は、譜面の内容に合わせてR18設定を維持してください。"
      : action === "delete"
        ? "ご不明な点がある場合は運営までお問い合わせください。"
        : "該当箇所を確認し、今後同様の規約違反がないようご対応ください。";

  return [
    "【お知らせと厳重注意】",
    `譜面「${chartTitle}」において規約違反が確認されたため、${actionText[action]}`,
    "",
    "違反した規約",
    ...clauses.map((clause) => `・${clause}`),
    "",
    followUp,
  ].join("\n");
}

export default function ChartModerationDialog({ chart, canDelete, onClose, onDone }: Props) {
  const [selectedClause, setSelectedClause] = useState(TERMS_CLAUSES[0]?.value ?? "");
  const [clauses, setClauses] = useState<string[]>([]);
  const [action, setAction] = useState<ChartModerationAction>("warning");
  const [confirming, setConfirming] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const dmPreview = useMemo(
    () => getDmPreview(chart.title, clauses, action),
    [action, chart.title, clauses],
  );

  const addClause = () => {
    if (selectedClause && !clauses.includes(selectedClause)) {
      setClauses((current) => [...current, selectedClause]);
    }
  };

  async function submit() {
    if (submitting || clauses.length === 0) return;
    setSubmitting(true);
    setError(null);
    try {
      await submitChartModeration({
        chartId: chart.id,
        articleClauses: clauses,
        action,
      });
      onDone();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "対処の登録に失敗しました");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-black/70 p-4"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !submitting) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="chart-moderation-title"
        className="my-auto max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-border bg-surface p-5 shadow-2xl sm:p-7"
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id="chart-moderation-title" className="text-xl font-bold">違反譜面の処罰</h2>
            <p className="mt-1 text-sm text-muted">{chart.title} ・ ID: {chart.id}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            aria-label="閉じる"
            className="rounded-lg border border-border px-3 py-1.5 text-sm text-muted hover:text-text"
          >
            閉じる
          </button>
        </div>

        <div className="mt-6 space-y-5">
          <div className="space-y-2">
            <label htmlFor="violation-clause" className="block text-sm font-semibold">違反した規約条項</label>
            <div className="flex gap-2">
              <select
                id="violation-clause"
                value={selectedClause}
                onChange={(event) => setSelectedClause(event.target.value)}
                className="min-w-0 flex-1 rounded-lg border border-border bg-bg px-3 py-2 text-sm"
              >
                {TERMS_CLAUSES.map((clause) => (
                  <option key={clause.value} value={clause.value}>
                    {clause.value} — {clause.summary}
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={addClause}
                disabled={!selectedClause || clauses.includes(selectedClause)}
                className="shrink-0 rounded-lg border border-border px-3 py-2 text-sm hover:bg-surface-2 disabled:opacity-40"
              >
                追加
              </button>
            </div>
            {clauses.length > 0 ? (
              <ul className="flex flex-wrap gap-2">
                {clauses.map((clause) => (
                  <li key={clause}>
                    <button
                      type="button"
                      onClick={() => setClauses((current) => current.filter((item) => item !== clause))}
                      className="rounded-full border border-prism-2/40 bg-prism-2/10 px-3 py-1 text-xs text-prism-2"
                      aria-label={`${clause} を削除`}
                    >
                      {clause} ×
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-muted">条項を1つ以上追加してください。</p>
            )}
          </div>

          <div className="space-y-2">
            <label htmlFor="violation-action" className="block text-sm font-semibold">譜面への対処</label>
            <select
              id="violation-action"
              value={action}
              onChange={(event) => setAction(event.target.value as ChartModerationAction)}
              className="w-full rounded-lg border border-border bg-bg px-3 py-2 text-sm"
            >
              {ACTION_OPTIONS.map((option) => (
                <option
                  key={option.value}
                  value={option.value}
                  disabled={option.value === "delete" && !canDelete}
                >
                  {option.label}{option.value === "delete" && !canDelete ? "（管理者のみ）" : ""}
                </option>
              ))}
            </select>
            <p className="text-xs text-muted">
              {ACTION_OPTIONS.find((option) => option.value === action)?.detail}
            </p>
          </div>

          <div className="space-y-2">
            <p className="text-sm font-semibold">投稿者へのDMプレビュー</p>
            <pre className="whitespace-pre-wrap rounded-xl border border-border bg-bg p-4 text-xs leading-relaxed text-muted">
              {clauses.length > 0 ? dmPreview : "条項を選ぶと通知文をプレビューできます。"}
            </pre>
          </div>
        </div>

        {error && <p role="alert" className="mt-4 text-sm text-red-300">{error}</p>}

        <div className="mt-6 flex justify-end gap-2">
          {confirming ? (
            <>
              <button
                type="button"
                onClick={() => setConfirming(false)}
                disabled={submitting}
                className="rounded-lg border border-border px-4 py-2 text-sm hover:bg-surface-2"
              >
                修正する
              </button>
              <button
                type="button"
                onClick={() => void submit()}
                disabled={submitting || clauses.length === 0}
                className={`rounded-lg px-4 py-2 text-sm font-semibold text-white transition-opacity hover:opacity-90 disabled:opacity-50 ${
                  action === "delete" ? "bg-red-500" : "bg-emerald-500"
                }`}
              >
                {submitting ? "処置を登録中…" : `${ACTION_OPTIONS.find((option) => option.value === action)?.label}を確定`}
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={() => setConfirming(true)}
              disabled={clauses.length === 0}
              className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
            >
              内容を確認
            </button>
          )}
        </div>
      </section>
    </div>
  );
}
