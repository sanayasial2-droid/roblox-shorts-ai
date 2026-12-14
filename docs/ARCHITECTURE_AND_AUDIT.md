# Phase 1 & Phase 2: Zero-Cost Service Audit & Cloud-First Architecture

> **Budget Guarantee:** **₹0 / $0** across compute, AI inference, TTS, rendering, storage, database, scheduling, and dashboard hosting. No credit card, trial billing, or paid upgrades required.

---

## 1. Phase 1: Free-Tier Service Audit & Exact Limits

All quotas below are documented honestly with their actual free-tier ceilings and operational trade-offs.

### 1.1 AI Inference (Text / Reasoning / Script & Editing Plan Generation)

| Provider | Free Models | Observed Free-Tier Limits | Credit Card? | Trade-offs & Mitigations |
| :--- | :--- | :--- | :--- | :--- |
| **Google Gemini API (AI Studio)** | `gemini-3.8-flash`, `gemini-4-hydrogen`, `gemini-3.6-flash`, `gemini-3.5-flash-lite` (Pro models require billing) | Per-project (not per-key): typically **5–15 RPM**, **~250,000 TPM**, **~500 RPD** (varies by model; resets midnight PT). | **No** | Prompts/responses on the free tier may be reviewed/used by Google to improve products. Exceeding any single meter triggers `429 RESOURCE_EXHAUSTED`. **Mitigation:** Never send secrets in prompts; track usage locally in `quota_usage` table; fall back to Groq. |
| **Groq API** | `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `qwen/qwen3.8-27b`, `whisper-large-v3-turbo` | Org-wide: **10 RPM**, **100 RPD**, **8,000 TPM** (text), **200,000 TPD** (`whisper-large-v3`: 30 min/hr, 2 hr/day). | **No** | Strict 8,000 TPM ceiling can trigger `429` or `413` on huge prompts. **Mitigation:** Compact JSON prompts (<2,500 tokens) + automatic fallback chain (`Gemini -> Groq -> Deterministic Local Heuristic Engine`). |

### 1.2 Speech Synthesis (TTS) & Word-Level Caption Alignment

| Tool | Execution | Limits | Cost | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Edge-TTS (`edge-tts`)** | Cloud neural TTS endpoint via Python | Unmetered standard usage; requires outbound internet; unofficial Microsoft Edge read-aloud protocol (can experience transient throttling). | **₹0** | Emits native `WordBoundary` / `SentenceBoundary` events with millisecond offsets—eliminating heavy Whisper inference on low-CPU runners. |
| **Kokoro ONNX + faster-whisper (`int8`)** | CPU-only inside GitHub Actions (`ubuntu-latest`) | Bound only by runner CPU/RAM (2-core x64, 7 GB RAM). ~300–400 MB RAM for Kokoro 82M. | **₹0** | 100% offline fallback if Edge-TTS is unreachable; requires downloading open-weights once (cached in GitHub Actions cache, 10 GB limit/repo). |
| **Procedural Audio Fallback** | Local Python (`numpy` + `ffmpeg`) | Unlimited | **₹0** | Guarantees pipeline never fails hard if network TTS is blocked; flagged by QC so low-value robotic fallback isn't auto-published. |

### 1.3 Cloud Execution, Workflow Scheduling & Video Rendering

| Service | Free Allowance | Hard Limits | Credit Card? | Bottlenecks & Honest Assessment |
| :--- | :--- | :--- | :--- | :--- |
| **GitHub Actions (`ubuntu-latest`)** | **Public repo:** Unlimited standard 2-core Linux minutes.<br>**Private repo:** **$12/mo credit (~2,000 standard 2-core Linux minutes)** + **500 MB** artifact storage + **10 GB** cache. | Max **6 hours/job**; short jobs round up to nearest whole minute; **no GPU** on free hosted runners. | **No** | **Honest Rendering Assessment:** Heavy 3D GPU rendering (Blender Cycles, Unreal, heavy browser WebGL Remotion) is **not sustainable** on free CPU-only runners. However, **FFmpeg + Pillow + libass + NumPy** compositing at `1080x1920` (30–60s) renders in ~45–150 seconds per Short on a 2-core CPU (~3–6 min/day = ~90–180 min/month), fitting easily inside even a **private** repo's 2,000 min/month cap. |

### 1.4 Database & Persistent State

| Service | Free Allowance | Hard Limits | Credit Card? | Why Chosen / Rejected |
| :--- | :--- | :--- | :--- | :--- |
| **Neon Serverless Postgres** | **1 GB** storage/project, **100 CU-hours/month**, up to 100 projects | Compute scales to zero after **5 min** inactivity (1–2s cold start). If CU-hours are exhausted, DB pauses until next month (data preserved). | **No** | **Selected Primary DB.** Permanent free tier, no credit card, no 30-day deletion. |
| **Render Free Postgres** | 1 GB storage | **Expires & is deleted 30 days after creation.** | No | **Rejected** for persistent production state. |
| **Supabase Free** | 500 MB DB, 1 GB storage, 5 GB egress/mo | **Auto-pauses after 7 days** of inactivity. | No | Backup option only; Neon's 1 GB + 100 CU-h + 5-min auto-suspend is safer for daily cron jobs. |
| **SQLite (Local / CI Test)** | Unlimited local disk | Ephemeral in GitHub Actions unless committed/backed up. | No | Used for fast automated unit/integration tests and local development. |

### 1.5 File & Media Storage

| Service | Free Allowance | Hard Limits | Credit Card? | Role in System |
| :--- | :--- | :--- | :--- | :--- |
| **Cloudinary Free** | **25 GB** managed storage + **25 GB/month** bandwidth | Monthly bandwidth & transformation credits cap. | **No** | **Primary Media CDN** for reusable permitted raw clips, thumbnails, and finished Shorts previews. |
| **Google Drive API** | **15 GB** free per Google account (shared with Gmail/Photos) | Standard Google Drive API rate limits. | **No** | **Secondary / Backup Storage** for raw gameplay uploads from the user and metadata/MP4 archive. |
| **Cloudflare R2** | 10 GB storage | **Requires credit card / payment method on file.** | **Yes (Rejected)** | **Excluded** to strictly satisfy zero-payment-details rule. |

### 1.6 Dashboard & Control Plane Hosting

| Component | Free Host | Free Limits | Credit Card? | Role |
| :--- | :--- | :--- | :--- | :--- |
| **Frontend (Next.js)** | **Vercel (Hobby)** | **100 GB** bandwidth/month, unlimited deployments | **No** | Hosts the White/Dark Dashboard UI. |
| **Backend API (FastAPI)** | **Render (Free Web Service)** or **Hugging Face Spaces (Docker)** | **Render:** 750 instance hrs/mo; sleeps after 15m inactivity (30–60s cold start).<br>**HF Spaces:** 2 vCPU, 16 GB RAM, public logs/code if public Space. | **No** | Hosts the REST API, OAuth callbacks, schedule views, and triggers GitHub Actions `workflow_dispatch` remotely. |

### 1.7 YouTube Data API v3 & YouTube Analytics API

| API | Free Quota | Actual Constraints & Reality Check |
| :--- | :--- | :--- |
| **YouTube Data API v3** | **10,000 units/day** general pool + dedicated **`videos.insert` bucket of 100 uploads/day** (`1 unit` per upload from bucket; resets midnight PT). `videos.update` = 50 units, `thumbnails.set` = 50 units. | **CRITICAL REALITY CHECK:** Unverified Google Cloud OAuth projects (that have not passed Google's API Compliance Audit) can upload via `videos.insert`, **but uploaded videos may be restricted to `private` visibility** until the app completes YouTube's free API audit or runs in Personal/Testing mode per Google policy. Scheduled publishing uses `status.privacyStatus = "private"` + `status.publishAt = "<UTC ISO-8601>"`. |
| **YouTube Analytics API** | Included inside Google Cloud **10,000 units/day** allocation | **CRITICAL REALITY CHECK:** Metrics like *"Shown in Feed"* and *"Viewed vs. Swiped Away"* shown in YouTube Studio UI are **not directly exposed** as standalone fields in the public Analytics API. We use official `views`, `engagedViews`, `estimatedMinutesWatched`, `averageViewDuration`, `averageViewPercentage`, `likes`, `comments`, `subscribersGained`, and `audienceRetention` proxies—and allow manual Studio swipe-rate entry in the Dashboard if desired. Analytics also carry a **2–3 day processing lag**, so polling is capped at once daily and cached in Neon Postgres. |

---

## 2. Phase 2: Multi-Agent Architecture & Data Flow

```
                   +------------------------------------+
                   |   GitHub Actions Cron (2x / day)   |
                   |   or Dashboard workflow_dispatch   |
                   +-----------------+------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
|                        CENTRAL ORCHESTRATOR                             |
|  - Loads settings, quota_usage & past analytics from Neon Postgres      |
|  - Enforces ₹0 budget & daily upload cap (max 2/day, min 1 if quality)  |
|  - Checkpoint/Resume state machine + bounded retries                    |
+---+--------+---------+---------+---------+---------+---------+----------+
    |        |         |         |         |         |         |
    v        v         v         v         v         v         v
[Agent A] [Agent B] [Agent C] [Agent D] [Agent E] [Agent F] [Agent G]
Research  Creative  Footage   Video     Quality   YouTube   Analytics
Agent     Director  Agent     Editor    Control   Publisher Agent
    |        |         |         |         |         |         |
    +--------+---------+---------+---------+---------+---------+
                                     |
                                     v
           +-----------------------------------------------+
           |  Neon Postgres (State, Logs, Schedule, Jobs)  |
           |  Cloudinary / GDrive (Clips, MP4, Thumbnails) |
           +-----------------------------------------------+
                                     ^
                                     |
           +-----------------------------------------------+
           |  FastAPI Control Plane (Render)               |
           |  Next.js White/Dark Dashboard (Vercel)        |
           +-----------------------------------------------+
```

### 2.1 Agent Contracts & Communication
Every agent communicates through structured **Pydantic models** persisted to Neon Postgres at every stage boundary (`job_runs` & `videos` tables), guaranteeing crash-recovery without losing completed assets or duplicating YouTube uploads:

1. **Agent A (`ResearchAgent`)**:
   - Queries free Roblox public endpoints (`games.roblox.com`, `thumbnails.roblox.com`) + YouTube Data API public trending/search signals (budget-capped to preserve quota) + past channel analytics.
   - Outputs `TrendBrief`: viral meme archetypes (e.g., *0.1s reaction twist*, *secret mechanic reveal*, *obby clutch fail-to-win*, *Brookhaven mystery*, *noob-to-pro escalation*), pacing targets (1.4–2.2s average cut length), hook archetypes, and anti-duplication fingerprints (`similarity_hash`).
2. **Agent B (`CreativeDirector`)**:
   - Generates **4–6 original concepts**, scores them on originality, hook strength, loop potential, and production feasibility (`0–100`), rejects anything too similar to prior concepts, and selects the **top 2** (or 1 if only 1 clears threshold).
   - Outputs a strict `ProductionPlan`: hook text (first 1.8s), scene-by-scene visual beats (`VisualBeat[]`), camera motion (`punch_in`, `ken_burns`, `shake`, `whip_pan`), HUD/chat/overlay directives, SFX cues (`whoosh`, `pop`, `boom`, `chime`, `riser`), music mood, loop-bridge ending, and synthetic-content disclosure flag.
3. **Agent C (`FootageAgent`)**:
   - Queries `footage_assets` in DB (synced from permitted user uploads in `raw clips/`, Cloudinary, or Google Drive).
   - Verifies `license_type` (`original_creator`, `written_permission`, `cc0`, `roblox_official_thumb_overlay`) — **hard-rejects** any unverified/scraped third-party creator videos.
   - Builds a `MediaManifest` pairing gameplay segments + official Roblox game icons/thumbnails + dynamic motion cards so Agent D never produces a static slideshow.
4. **Agent D (`VideoEditor`)**:
   - Synthesizes voiceover (`edge-tts` with `WordBoundary` millisecond timings -> `kokoro-onnx` -> procedural fallback).
   - Generates 100% original CC0 procedural BGM + SFX stems (`audio_synth.py`) matched to beat BPM and scene cues.
   - Compiles an `.ass` karaoke-animated subtitle track (2–3 word bursts, active-word color pop, bounce scale, thick outline, safe vertical zone avoiding Shorts UI chrome).
   - Builds a complex **FFmpeg filtergraph** (`1080x1920`, `30fps` or `60fps` configurable, `yuv420p`, `H.264` + `AAC 48kHz`): multi-clip beat-synced cuts, dynamic zoom punch-ins, impact screen-shakes, animated Roblox-style HUD banners & progress bar, cross-zoom/flash transitions, SFX triggers mixed cleanly, and automatic sidechain-style BGM ducking under narration (`-14 dB` bed during speech, `-6 dB` during pauses) + EBU R128 loudness normalization (`-14 LUFS`).
   - Also renders a sharp `1080x1920` cover frame thumbnail (`thumb.jpg`).
5. **Agent E (`QualityControl`)**:
   - Inspects rendered MP4 with `ffprobe`, `ffmpeg blackdetect`, `ffmpeg ebur128` / `volumedetect`:
     - Exact resolution `1080x1920`, aspect ratio `9:16`.
     - Duration `30.0s–60.0s` (configurable target range).
     - Audio stream present, not silent (`mean_volume > -35 dBFS`), no clipping (`max_volume <= -0.3 dBFS`).
     - Zero black frames (`blackdetect` > 0.25s fails).
     - Caption spelling & timing coverage (no overlapping/negative timestamps, >= 85% narration covered, no profane/hallucinated tokens).
     - Copyright & licensing manifest verification + anti-repetition check against recent scripts.
   - If a fixable issue occurs (e.g., audio too quiet, duration 28.5s -> pad loop outro, missing caption cue), Agent E issues a structured `RepairDirective` back to Agent D (up to 2 repair attempts). Otherwise rejects rather than publishing low-quality output.
6. **Agent F (`PublisherAgent`)**:
   - Generates SEO title (`<= 100` chars, `#Shorts` tag), description (with transparent AI/synthetic disclosure when applicable), and curated hashtags.
   - Checks `idempotency_key` (`sha256` of concept + date slot) and `videos.youtube_video_id` before any upload—**zero duplicate uploads** even across workflow crashes/restarts.
   - Calls `USScheduler` to pick the next optimal US slot (ET/PT DST-aware, minimum 4-hour spacing between daily Shorts).
   - Uploads to YouTube Data API v3 (`videos.insert` with `privacyStatus="private"`, `publishAt=<UTC ISO-8601>`, `containsSyntheticMedia=True` where applicable).
7. **Agent G (`AnalyticsAgent`)**:
   - Pulls channel & video performance from YouTube Data + Analytics APIs (respecting quota & 2–3 day lag caching).
   - Computes engagement/retention score by hook style, Roblox game topic, duration bucket, and US publishing hour.
   - Updates `schedule_windows` weights and feeds top-performing pattern insights back to Agent A & Agent B.

### 2.2 Identified Bottlenecks & Mitigations
1. **Low-end local PC:** All rendering & scheduling execute in GitHub Actions + Neon + Render + Vercel; local PC is only needed for optional browser dashboard viewing.
2. **GitHub Actions CPU-only rendering time:** FFmpeg filtergraphs with heavy blur/zoompan at 60fps can slow down 2-core CPUs. **Mitigation:** Pre-scale clips once to `1080x1920` (`30fps`, `ultrafast`/`veryfast` intermediate, `medium` final encode), use vectorized NumPy/Pillow overlays for HUD elements, keeping render time ~60–120s per Short.
3. **LLM Free-Tier 429 Rate Limits:** Multi-agent loops can burst RPM/TPM. **Mitigation:** Compact structured JSON prompts, single-call concept batching, token-bucket rate limiter, `Gemini -> Groq -> Deterministic Engine` fallback.
4. **Render Free Web Service Cold Starts (15m sleep):** Dashboard API might pause when idle. **Mitigation:** Heavy daily pipeline does NOT depend on Render staying awake—GitHub Actions runs directly on cron and writes to Neon Postgres; the Next.js dashboard handles 30s wakeups gracefully with loading states.
5. **Unverified YouTube API Project Privacy Lock:** Documented clearly in UI & Handover—until YouTube grants compliance audit approval (which is free to apply for), uploaded Shorts remain `private` unless set/flipped in YouTube Studio or tested with an approved project.
