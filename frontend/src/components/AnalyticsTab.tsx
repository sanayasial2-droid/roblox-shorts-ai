"use client";

import { BarChart3, Clock, Globe2, TrendingUp } from "lucide-react";
import { useState } from "react";
import { AnalyticsData, apiFetch } from "@/lib/api";

interface Props {
  data: AnalyticsData | null;
  onRefresh: () => void;
}

export function AnalyticsTab({ data, onRefresh }: Props) {
  const [videoId, setVideoId] = useState("");
  const [viewedPct, setViewedPct] = useState("");
  const [usPct, setUsPct] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  const submitStudioMetrics = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg(null);
    try {
      await apiFetch("/api/analytics/studio-swipe", {
        method: "POST",
        body: JSON.stringify({
          video_id: Number(videoId),
          viewed_vs_swiped_pct: Number(viewedPct),
          us_audience_share_pct: usPct ? Number(usPct) : null,
        }),
      });
      setMsg("Saved YouTube Studio swipe & US share metrics.");
      setVideoId("");
      setViewedPct("");
      setUsPct("");
      onRefresh();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Failed to save Studio metric.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="grid gap-4 lg:grid-cols-2">
        {/* Adaptive US Audience Windows */}
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <h3 className="flex items-center gap-2 text-sm font-semibold">
            <Clock className="h-4 w-4 text-sky-500" />
            US Publishing Windows (ET/PT DST-Aware)
          </h3>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Initial US audience test windows adapt automatically based on accumulated view & retention weights.
          </p>
          <div className="mt-4 space-y-3">
            {data?.schedule_windows.map((w) => (
              <div
                key={w.slot_name}
                className="rounded-xl border border-slate-200 p-3 dark:border-slate-800"
              >
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span>{w.slot_name}</span>
                  <span className="rounded-md bg-sky-100 px-2 py-0.5 text-sky-800 dark:bg-sky-950 dark:text-sky-300">
                    {w.local_time} ({w.timezone_name})
                  </span>
                </div>
                <div className="mt-2 flex items-center gap-4 text-[11px] text-slate-500 dark:text-slate-400">
                  <span>Weight: {w.priority_weight}</span>
                  <span>Samples: {w.sample_count}</span>
                  <span>Avg Views: {w.avg_views}</span>
                  <span>Avg Retention: {w.avg_retention_pct}%</span>
                </div>
                <p className="mt-1 text-[11px] text-slate-500">{w.rationale}</p>
              </div>
            ))}
          </div>
        </div>

        {/* Optimization Insights + Studio Swipe Import */}
        <div className="space-y-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h3 className="flex items-center gap-2 text-sm font-semibold">
              <TrendingUp className="h-4 w-4 text-emerald-500" />
              Retention & Strategy Feedback (Agent G)
            </h3>
            <pre className="mt-3 overflow-x-auto rounded-xl bg-slate-100 p-3 text-xs dark:bg-slate-950">
              {JSON.stringify(data?.insights || {}, null, 2)}
            </pre>
          </div>

          <form
            onSubmit={submitStudioMetrics}
            className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
          >
            <h3 className="flex items-center gap-2 text-sm font-semibold">
              <Globe2 className="h-4 w-4 text-violet-500" />
              Optional: Import Studio &ldquo;Viewed vs. Swiped Away&rdquo;
            </h3>
            <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
              Because Google does not expose Shorts swipe-away ratios in the public Analytics API, you can optionally log them from YouTube Studio here.
            </p>
            <div className="mt-3 grid gap-2 sm:grid-cols-3">
              <input
                required
                type="number"
                placeholder="Video ID #"
                value={videoId}
                onChange={(e) => setVideoId(e.target.value)}
                className="rounded-lg border border-slate-200 bg-transparent px-3 py-2 text-xs dark:border-slate-700"
              />
              <input
                required
                type="number"
                step="0.1"
                placeholder="Viewed %"
                value={viewedPct}
                onChange={(e) => setViewedPct(e.target.value)}
                className="rounded-lg border border-slate-200 bg-transparent px-3 py-2 text-xs dark:border-slate-700"
              />
              <input
                type="number"
                step="0.1"
                placeholder="US Audience %"
                value={usPct}
                onChange={(e) => setUsPct(e.target.value)}
                className="rounded-lg border border-slate-200 bg-transparent px-3 py-2 text-xs dark:border-slate-700"
              />
            </div>
            <button
              type="submit"
              className="mt-3 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white dark:bg-slate-100 dark:text-slate-900"
            >
              Save Studio Snapshot
            </button>
            {msg && <p className="mt-2 text-xs text-indigo-600 dark:text-indigo-400">{msg}</p>}
          </form>
        </div>
      </div>

      {/* Video Performance Snapshots Table */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h3 className="flex items-center gap-2 text-sm font-semibold">
          <BarChart3 className="h-4 w-4 text-indigo-500" />
          Captured Video Performance Snapshots
        </h3>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                <th className="py-2 pr-4">Video #</th>
                <th className="py-2 pr-4">Views</th>
                <th className="py-2 pr-4">Avg Duration</th>
                <th className="py-2 pr-4">Retention %</th>
                <th className="py-2 pr-4">Viewed vs Swiped %</th>
                <th className="py-2 pr-4">US Share %</th>
                <th className="py-2">Hour (ET)</th>
              </tr>
            </thead>
            <tbody>
              {data?.snapshots.length ? (
                data.snapshots.map((s) => (
                  <tr key={s.id} className="border-b border-slate-100 dark:border-slate-800/60">
                    <td className="py-2 pr-4 font-semibold">#{s.video_id}</td>
                    <td className="py-2 pr-4">{s.views}</td>
                    <td className="py-2 pr-4">{s.avg_view_duration_sec}s</td>
                    <td className="py-2 pr-4">{s.avg_view_percentage}%</td>
                    <td className="py-2 pr-4">{s.viewed_vs_swiped_pct ?? "—"}</td>
                    <td className="py-2 pr-4">{s.us_audience_share_pct ?? "—"}</td>
                    <td className="py-2">{s.publish_hour_et ?? "—"}</td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={7} className="py-4 text-slate-500">
                    No YouTube Analytics snapshots recorded yet. Once Shorts go live, Agent G polls daily (with YouTube&apos;s 2–3 day reporting lag).
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
