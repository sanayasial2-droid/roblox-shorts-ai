"use client";

import {
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  Eye,
  Film,
  Play,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";
import { useState } from "react";
import { apiFetch, OverviewData } from "@/lib/api";

interface Props {
  data: OverviewData | null;
  onRefresh: () => void;
}

export function OverviewTab({ data, onRefresh }: Props) {
  const [running, setRunning] = useState(false);
  const [runMsg, setRunMsg] = useState<string | null>(null);

  const triggerRun = async (dryRun: boolean) => {
    setRunning(true);
    setRunMsg(null);
    try {
      const res = await apiFetch<{ mode: string; status: string }>("/api/runs/trigger", {
        method: "POST",
        body: JSON.stringify({ target_count: 2, dry_run: dryRun }),
      });
      setRunMsg(`Production cycle ${res.status} via ${res.mode}.`);
      setTimeout(onRefresh, 1500);
    } catch (err) {
      setRunMsg(err instanceof Error ? err.message : "Failed to trigger production run.");
    } finally {
      setRunning(false);
    }
  };

  const cards = [
    {
      label: "Produced Today",
      value: data?.videos_produced_today ?? 0,
      icon: Film,
      accent: "text-indigo-600 dark:text-indigo-400",
    },
    {
      label: "Published Videos",
      value: data?.videos_published_total ?? 0,
      icon: CheckCircle2,
      accent: "text-emerald-600 dark:text-emerald-400",
    },
    {
      label: "Scheduled Queue",
      value: data?.scheduled_videos ?? 0,
      icon: CalendarClock,
      accent: "text-sky-600 dark:text-sky-400",
    },
    {
      label: "Failed Jobs",
      value: data?.failed_jobs ?? 0,
      icon: AlertTriangle,
      accent: "text-rose-600 dark:text-rose-400",
    },
    {
      label: "Total Views",
      value: (data?.total_views ?? 0).toLocaleString(),
      icon: Eye,
      accent: "text-amber-600 dark:text-amber-400",
    },
    {
      label: "Subscriber Growth",
      value: `+${(data?.subscriber_growth ?? 0).toLocaleString()}`,
      icon: TrendingUp,
      accent: "text-violet-600 dark:text-violet-400",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div>
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-5 w-5 text-emerald-500" />
            <span className="text-sm font-semibold">
              ₹0 Strict Budget Guard: {data?.zero_budget_enforced ? "ACTIVE" : "CHECKING"}
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            Daily target: 1–2 original 1080x1920 Roblox Shorts scheduled around US ET/PT windows.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            disabled={running}
            onClick={() => triggerRun(true)}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-xs font-semibold text-slate-800 transition hover:bg-slate-100 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 dark:hover:bg-slate-700"
          >
            <Play className="h-3.5 w-3.5" />
            Run Dry-Run Cycle
          </button>
          <button
            disabled={running}
            onClick={() => triggerRun(false)}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-indigo-500 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {running ? "Dispatching..." : "Trigger Daily Production"}
          </button>
        </div>
      </div>

      {runMsg && (
        <div className="rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-3 text-xs font-medium text-indigo-800 dark:border-indigo-900/60 dark:bg-indigo-950/50 dark:text-indigo-200">
          {runMsg}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div
              key={c.label}
              className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
                  {c.label}
                </span>
                <Icon className={`h-5 w-5 ${c.accent}`} />
              </div>
              <div className="mt-3 text-3xl font-bold tracking-tight">{c.value}</div>
            </div>
          );
        })}
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h3 className="text-sm font-semibold">Free-Tier Quota Monitor (Today PT)</h3>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                <th className="py-2 pr-4">Service</th>
                <th className="py-2 pr-4">Date (PT)</th>
                <th className="py-2 pr-4">Used / Limit</th>
                <th className="py-2">Requests</th>
              </tr>
            </thead>
            <tbody>
              {data?.quota_summary && data.quota_summary.length > 0 ? (
                data.quota_summary.map((q, i) => (
                  <tr key={`${q.service}-${i}`} className="border-b border-slate-100 dark:border-slate-800/60">
                    <td className="py-2 pr-4 font-medium">{q.service}</td>
                    <td className="py-2 pr-4 text-slate-500">{q.date}</td>
                    <td className="py-2 pr-4">
                      {q.used} / {q.limit}
                    </td>
                    <td className="py-2">{q.requests}</td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={4} className="py-4 text-slate-500">
                    No quota consumed today yet. All free buckets at 100% capacity.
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
