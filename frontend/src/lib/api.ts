const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://localhost:8000";

export function resolveMediaUrl(pathOrUrl: string | null | undefined): string | null {
  if (!pathOrUrl) return null;
  if (pathOrUrl.startsWith("http://") || pathOrUrl.startsWith("https://")) {
    return pathOrUrl;
  }
  if (pathOrUrl.startsWith("/")) {
    return `${API_BASE}${pathOrUrl}`;
  }
  return null;
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export interface OverviewData {
  videos_produced_today: number;
  videos_published_total: number;
  scheduled_videos: number;
  failed_jobs: number;
  total_views: number;
  subscriber_growth: number;
  automation_enabled: boolean;
  zero_budget_enforced: boolean;
  youtube_connected: boolean;
  quota_summary: Array<{
    date: string;
    service: string;
    used: number;
    limit: number;
    requests: number;
  }>;
}

export interface ContentLibraryData {
  concepts: Array<{
    id: number;
    title: string;
    roblox_game: string;
    format_archetype: string;
    hook_text: string;
    originality_score: number;
    entertainment_score: number;
    total_score: number;
    status: string;
    created_at: string | null;
  }>;
  videos: Array<{
    id: number;
    concept_id: number | null;
    youtube_title: string;
    script_text: string;
    duration_sec: number;
    resolution: string;
    qc_status: string;
    qc_report: Record<string, unknown>;
    publish_status: string;
    scheduled_local_label: string;
    scheduled_publish_at_utc: string | null;
    youtube_video_id: string | null;
    youtube_url: string | null;
    video_url: string | null;
    thumbnail_url: string | null;
    last_error: string | null;
    created_at: string | null;
  }>;
  footage: Array<{
    id: number;
    roblox_game: string;
    scene_category: string;
    license_type: string;
    duration_sec: number;
    times_used: number;
    permitted: boolean;
  }>;
}

export interface AnalyticsData {
  insights: Record<string, unknown>;
  schedule_windows: Array<{
    slot_name: string;
    timezone_name: string;
    local_time: string;
    priority_weight: number;
    sample_count: number;
    avg_views: number;
    avg_retention_pct: number;
    rationale: string;
  }>;
  snapshots: Array<{
    id: number;
    video_id: number;
    views: number;
    engaged_views: number;
    likes: number;
    comments: number;
    subscribers_gained: number;
    avg_view_duration_sec: number;
    avg_view_percentage: number;
    viewed_vs_swiped_pct: number | null;
    us_audience_share_pct: number | null;
    publish_hour_et: number | null;
    captured_at: string | null;
  }>;
}

export interface AgentActivityData {
  active_job: {
    id: number;
    run_uuid: string;
    current_agent: string;
    current_stage: string;
    started_at: string | null;
  } | null;
  jobs: Array<{
    id: number;
    run_uuid: string;
    job_type: string;
    status: string;
    current_agent: string;
    current_stage: string;
    produced_count: number;
    scheduled_count: number;
    error_message: string | null;
    started_at: string | null;
    finished_at: string | null;
  }>;
  logs: Array<{
    id: number;
    job_run_id: number | null;
    agent_name: string;
    level: string;
    task_name: string;
    message: string;
    created_at: string | null;
  }>;
}

export interface SettingsData {
  automation_enabled: boolean;
  daily_upload_limit: number;
  publishing_frequency: string;
  primary_timezone: string;
  min_hours_apart: number;
  zero_budget_locked: boolean;
  storage_provider: "local" | "cloudinary" | "gdrive";
  youtube_connected: boolean;
  github_dispatch_configured: boolean;
  gemini_configured: boolean;
  groq_configured: boolean;
}
