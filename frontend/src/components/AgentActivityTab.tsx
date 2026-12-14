"use client";

import { Activity, Bot, CheckCircle, XCircle } from "lucide-react";
import { AgentActivityData } from "@/lib/api";

interface Props {
  data: AgentActivityData | null;
}

export function AgentActivityTab({ data }: Props) {
  return (
    <div className="space-y-6">
      {/* Live Agent Status */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h3 className="flex items-center gap-2 text-sm font-semibold">
          <Bot className="h-4 w-4 text-indigo-500" />
          Current Agent Status
        </h3>
        {data?.active_job ? (
          <div className="mt-3 flex items-center justify-between rounded-xl border border-indigo-200 bg-indigo-50 p-4 dark:border-indigo-900 dark:bg-indigo-950/50">
            <div>
              <div className="text-sm font-bold text-indigo-700 dark:text-indigo-300">
                {data.active_job.current_agent}
              </div>
              <div className="text-xs text-slate-600 dark:text-slate-300">
                Stage: {data.active_job.current_stage} (Run {data.active_job.run_uuid})
              </div>
            </div>
            <Activity className="h-5 w-5 animate-pulse text-indigo-500" />
          </div>
        ) : (
          <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
            All agents idle. Ready for scheduled GitHub Actions cron or manual trigger.
          </p>
        )}
      </div>

      {/* Job Queue History */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h3 className="text-sm font-semibold">Completed & Failed Production Jobs</h3>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                <th className="py-2 pr-4">Run ID</th>
                <th className="py-2 pr-4">Status</th>
                <th className="py-2 pr-4">Stage</th>
                <th className="py-2 pr-4">Produced / Scheduled</th>
                <th className="py-2">Error</th>
              </tr>
            </thead>
            <tbody>
              {data?.jobs.length ? (
                data.jobs.map((j) => (
                  <tr key={j.id} className="border-b border-slate-100 dark:border-slate-800/60">
                    <td className="py-2 pr-4 font-mono">{j.run_uuid}</td>
                    <td className="py-2 pr-4">
                      <span className="inline-flex items-center gap-1 font-semibold">
                        {j.status === "completed" ? (
                          <CheckCircle className="h-3.5 w-3.5 text-emerald-500" />
                        ) : j.status === "failed" ? (
                          <XCircle className="h-3.5 w-3.5 text-rose-500" />
                        ) : null}
                        {j.status}
                      </span>
                    </td>
                    <td className="py-2 pr-4">{j.current_stage}</td>
                    <td className="py-2 pr-4">
                      {j.produced_count} / {j.scheduled_count}
                    </td>
                    <td className="py-2 text-rose-600 dark:text-rose-400">
                      {j.error_message || "—"}
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={5} className="py-4 text-slate-500">
                    No job runs logged yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Detailed Agent & Error Logs */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h3 className="text-sm font-semibold">Agent Execution & Error Logs</h3>
        <div className="mt-3 max-h-96 space-y-2 overflow-y-auto">
          {data?.logs.length ? (
            data.logs.map((l) => (
              <div
                key={l.id}
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs dark:border-slate-800 dark:bg-slate-950"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">
                    [{l.level}] {l.agent_name} • {l.task_name}
                  </span>
                  <span className="text-[10px] text-slate-500">
                    {l.created_at ? new Date(l.created_at).toLocaleString() : ""}
                  </span>
                </div>
                <p className="mt-1 text-slate-600 dark:text-slate-300">{l.message}</p>
              </div>
            ))
          ) : (
            <p className="text-xs text-slate-500">No logs captured yet.</p>
          )}
        </div>
      </div>
    </div>
  );
}
