"use client";

import { KeyRound, Lock, Save, Youtube } from "lucide-react";
import { useEffect, useState } from "react";
import { apiFetch, SettingsData } from "@/lib/api";

interface Props {
  data: SettingsData | null;
  onRefresh: () => void;
}

export function SettingsTab({ data, onRefresh }: Props) {
  const [automationEnabled, setAutomationEnabled] = useState(true);
  const [dailyLimit, setDailyLimit] = useState(2);
  const [frequency, setFrequency] = useState("2_per_day");
  const [timezone, setTimezone] = useState("America/New_York");
  const [minHours, setMinHours] = useState(4);
  const [storageProvider, setStorageProvider] = useState<"local" | "cloudinary" | "gdrive">("local");
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  useEffect(() => {
    if (data) {
      setAutomationEnabled(data.automation_enabled);
      setDailyLimit(data.daily_upload_limit);
      setFrequency(data.publishing_frequency);
      setTimezone(data.primary_timezone);
      setMinHours(data.min_hours_apart);
      setStorageProvider(data.storage_provider);
    }
  }, [data]);

  const saveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setStatusMsg(null);
    try {
      await apiFetch("/api/settings", {
        method: "PATCH",
        body: JSON.stringify({
          automation_enabled: automationEnabled,
          daily_upload_limit: dailyLimit,
          publishing_frequency: frequency,
          primary_timezone: timezone,
          min_hours_apart: minHours,
          storage_provider: storageProvider,
        }),
      });
      setStatusMsg("Settings saved to persistent database.");
      onRefresh();
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Failed to update settings.");
    }
  };

  const connectYouTube = async () => {
    setStatusMsg(null);
    try {
      const res = await apiFetch<{ authorize_url: string }>("/api/auth/youtube/url");
      if (res.authorize_url) {
        window.open(res.authorize_url, "_blank", "noopener,noreferrer");
      }
    } catch (err) {
      setStatusMsg(err instanceof Error ? err.message : "Configure YouTube OAuth client env vars first.");
    }
  };

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <form
        onSubmit={saveSettings}
        className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
      >
        <h3 className="text-sm font-semibold">Automation & Scheduling Controls</h3>

        <label className="flex items-center justify-between rounded-xl border border-slate-200 p-3 text-xs dark:border-slate-800">
          <span className="font-medium">Daily Autonomous Production Enabled</span>
          <input
            type="checkbox"
            checked={automationEnabled}
            onChange={(e) => setAutomationEnabled(e.target.checked)}
            className="h-4 w-4 accent-indigo-600"
          />
        </label>

        <div className="grid gap-3 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-medium text-slate-500">Publishing Frequency</label>
            <select
              value={frequency}
              onChange={(e) => setFrequency(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-200 bg-transparent px-3 py-2 text-xs dark:border-slate-700"
            >
              <option value="2_per_day">2 Shorts / Day (Recommended)</option>
              <option value="1_per_day">1 Short / Day</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-500">Daily Upload Limit</label>
            <select
              value={dailyLimit}
              onChange={(e) => setDailyLimit(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-200 bg-transparent px-3 py-2 text-xs dark:border-slate-700"
            >
              <option value={1}>1 Short max / day</option>
              <option value={2}>2 Shorts max / day</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-500">Primary US Time Zone</label>
            <select
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-200 bg-transparent px-3 py-2 text-xs dark:border-slate-700"
            >
              <option value="America/New_York">Eastern Time (America/New_York)</option>
              <option value="America/Chicago">Central Time (America/Chicago)</option>
              <option value="America/Los_Angeles">Pacific Time (America/Los_Angeles)</option>
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-500">Min Hours Between Shorts</label>
            <input
              type="number"
              min={2}
              max={12}
              value={minHours}
              onChange={(e) => setMinHours(Number(e.target.value))}
              className="mt-1 w-full rounded-lg border border-slate-200 bg-transparent px-3 py-2 text-xs dark:border-slate-700"
            />
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-500">Remote Media Storage (₹0 Free Tier)</label>
          <select
            value={storageProvider}
            onChange={(e) => setStorageProvider(e.target.value as "local" | "cloudinary" | "gdrive")}
            className="mt-1 w-full rounded-lg border border-slate-200 bg-transparent px-3 py-2 text-xs dark:border-slate-700"
          >
            <option value="local">Local / CI Workspace</option>
            <option value="cloudinary">Cloudinary (25 GB Free, No Card)</option>
            <option value="gdrive">Google Drive API (15 GB Free)</option>
          </select>
        </div>

        <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800 dark:border-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-300">
          <Lock className="h-4 w-4 shrink-0" />
          <span>
            Budget Restriction Locked at <strong>₹0</strong> — Paid APIs, paid rendering, and auto-upgrades are blocked in code.
          </span>
        </div>

        <button
          type="submit"
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-500"
        >
          <Save className="h-3.5 w-3.5" />
          Save Configuration
        </button>

        {statusMsg && <p className="text-xs text-indigo-600 dark:text-indigo-400">{statusMsg}</p>}
      </form>

      {/* Account Connections & Credentials Status */}
      <div className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h3 className="flex items-center gap-2 text-sm font-semibold">
          <KeyRound className="h-4 w-4 text-amber-500" />
          Connected Cloud Services & OAuth2
        </h3>

        <div className="space-y-2 text-xs">
          <div className="flex items-center justify-between rounded-xl border border-slate-200 p-3 dark:border-slate-800">
            <span className="flex items-center gap-2 font-medium">
              <Youtube className="h-4 w-4 text-rose-500" /> YouTube Data & Analytics OAuth2
            </span>
            <span className={data?.youtube_connected ? "font-semibold text-emerald-600" : "text-amber-600"}>
              {data?.youtube_connected ? "Connected" : "Not Connected"}
            </span>
          </div>
          <div className="flex items-center justify-between rounded-xl border border-slate-200 p-3 dark:border-slate-800">
            <span>Google Gemini Free Tier</span>
            <span className={data?.gemini_configured ? "font-semibold text-emerald-600" : "text-slate-500"}>
              {data?.gemini_configured ? "Configured" : "Fallback Mode"}
            </span>
          </div>
          <div className="flex items-center justify-between rounded-xl border border-slate-200 p-3 dark:border-slate-800">
            <span>Groq Free Tier</span>
            <span className={data?.groq_configured ? "font-semibold text-emerald-600" : "text-slate-500"}>
              {data?.groq_configured ? "Configured" : "Standby"}
            </span>
          </div>
          <div className="flex items-center justify-between rounded-xl border border-slate-200 p-3 dark:border-slate-800">
            <span>GitHub Actions Cloud Dispatch</span>
            <span className={data?.github_dispatch_configured ? "font-semibold text-emerald-600" : "text-slate-500"}>
              {data?.github_dispatch_configured ? "Connected" : "Cron-Only / Local"}
            </span>
          </div>
        </div>

        <button
          type="button"
          onClick={connectYouTube}
          className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-4 py-2 text-xs font-semibold text-white hover:bg-rose-500"
        >
          <Youtube className="h-4 w-4" />
          Authorize YouTube Channel (OAuth2)
        </button>
        <p className="text-[11px] text-slate-500 dark:text-slate-400">
          Tokens are never stored in browser localStorage or frontend source code; OAuth refresh tokens live exclusively in server/GitHub encrypted secrets.
        </p>
      </div>
    </div>
  );
}
