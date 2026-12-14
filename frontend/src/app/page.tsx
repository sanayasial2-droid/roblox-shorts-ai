"use client";

import { Activity, BarChart3, FolderKanban, LayoutDashboard, RefreshCw, Settings } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { AgentActivityTab } from "@/components/AgentActivityTab";
import { AnalyticsTab } from "@/components/AnalyticsTab";
import { ContentLibraryTab } from "@/components/ContentLibraryTab";
import { OverviewTab } from "@/components/OverviewTab";
import { SettingsTab } from "@/components/SettingsTab";
import { ThemeToggle } from "@/components/ThemeToggle";
import {
  AgentActivityData,
  AnalyticsData,
  apiFetch,
  ContentLibraryData,
  OverviewData,
  SettingsData,
} from "@/lib/api";

type TabId = "overview" | "library" | "analytics" | "agents" | "settings";

export default function DashboardPage() {
  const [activeTab, setActiveTab] = useState<TabId>("overview");
  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [library, setLibrary] = useState<ContentLibraryData | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsData | null>(null);
  const [agents, setAgents] = useState<AgentActivityData | null>(null);
  const [settings, setSettings] = useState<SettingsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, lib, an, ag, st] = await Promise.all([
        apiFetch<OverviewData>("/api/overview"),
        apiFetch<ContentLibraryData>("/api/content"),
        apiFetch<AnalyticsData>("/api/analytics"),
        apiFetch<AgentActivityData>("/api/agents"),
        apiFetch<SettingsData>("/api/settings"),
      ]);
      setOverview(ov);
      setLibrary(lib);
      setAnalytics(an);
      setAgents(ag);
      setSettings(st);
    } catch (err) {
      setError(
        err instanceof Error
          ? `Backend API unreachable (${err.message}). If hosted on Render Free, wait ~30s for cold start and click Refresh.`
          : "Backend API unreachable."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const navItems: Array<{ id: TabId; label: string; icon: typeof LayoutDashboard }> = [
    { id: "overview", label: "Dashboard", icon: LayoutDashboard },
    { id: "library", label: "Content Library", icon: FolderKanban },
    { id: "analytics", label: "Analytics", icon: BarChart3 },
    { id: "agents", label: "Agent Activity", icon: Activity },
    { id: "settings", label: "Settings", icon: Settings },
  ];

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
      {/* Top Bar */}
      <header className="mb-6 flex flex-wrap items-center justify-between gap-4 border-b border-slate-200 pb-5 dark:border-slate-800">
        <div>
          <h1 className="text-xl font-bold tracking-tight">
            Roblox Shorts AI Media System
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Zero-Cost Autonomous Multi-Agent Production, QC & US Audience Scheduling
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={loadAll}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700 shadow-sm transition hover:bg-slate-100 disabled:opacity-50 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <ThemeToggle />
        </div>
      </header>

      {/* Navigation Tabs */}
      <nav className="mb-6 flex flex-wrap gap-2">
        {navItems.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => setActiveTab(item.id)}
              className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold transition ${
                active
                  ? "bg-slate-900 text-white shadow-sm dark:bg-white dark:text-slate-900"
                  : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
            >
              <Icon className="h-4 w-4" />
              {item.label}
            </button>
          );
        })}
      </nav>

      {error && (
        <div className="mb-6 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-800 dark:border-amber-900/60 dark:bg-amber-950/50 dark:text-amber-200">
          {error}
        </div>
      )}

      {/* Tab Content */}
      <main>
        {activeTab === "overview" && <OverviewTab data={overview} onRefresh={loadAll} />}
        {activeTab === "library" && <ContentLibraryTab data={library} />}
        {activeTab === "analytics" && <AnalyticsTab data={analytics} onRefresh={loadAll} />}
        {activeTab === "agents" && <AgentActivityTab data={agents} />}
        {activeTab === "settings" && <SettingsTab data={settings} onRefresh={loadAll} />}
      </main>
    </div>
  );
}
