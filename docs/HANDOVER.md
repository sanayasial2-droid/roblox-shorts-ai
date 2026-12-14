# Phase 6: System Handover, Cost Breakdown & Known Limitations

## 1. Total Cost Breakdown: ₹0 / $0

| Layer | Service Used | Monthly Cost | Free Quota / Hard Limits |
| :--- | :--- | :--- | :--- |
| **Execution & Video Rendering** | GitHub Actions (`ubuntu-latest`) | **₹0** | Public repo: unlimited 2-core Linux minutes. Private repo: 2,000 min/mo + 500 MB artifacts + 10 GB cache. |
| **Database** | Neon Serverless Postgres | **₹0** | 1 GB storage, 100 CU-hours/month, scales to zero after 5 min inactivity. |
| **AI Inference (Primary)** | Google Gemini Free (`gemini-3.8-flash`, `gemini-4-hydrogen`, `gemini-3.5-flash-lite`) | **₹0** | ~5–15 RPM, ~250k TPM, ~500 RPD (resets midnight PT; prompts may be reviewed by Google). |
| **AI Inference (Fallback)** | Groq Free (`openai/gpt-oss-120b`, `qwen/qwen3.8-27b`) | **₹0** | 10 RPM, 100 RPD, 8,000 TPM, 200,000 TPD. |
| **TTS & Captions** | `edge-tts` (`WordBoundary` sync) | **₹0** | Neural voices + millisecond word offsets via free Microsoft Edge read-aloud endpoint. |
| **BGM & SFX** | Built-in `audio_synth.py` (NumPy procedural) | **₹0** | Unlimited, 100% original CC0 audio, zero copyright claims. |
| **Media Storage** | Cloudinary Free / Google Drive API | **₹0** | Cloudinary: 25 GB storage + 25 GB/mo bandwidth. Google Drive: 15 GB shared. |
| **Dashboard Frontend** | Vercel Hobby | **₹0** | 100 GB bandwidth/month. |
| **Backend API** | Render Free Web Service | **₹0** | 750 instance hours/month; sleeps after 15 min inactivity (30–60s cold start). |
| **YouTube Publishing & Analytics** | YouTube Data API v3 & Analytics API | **₹0** | 10,000 general units/day + 100 `videos.insert` uploads/day (system hard-capped at 2/day). |

---

## 2. Known Limitations & Honest Engineering Caveats
1. **Unverified YouTube OAuth App Restriction:** Newly created Google Cloud OAuth projects that have not completed Google's free API Compliance Audit can upload Shorts via `videos.insert`, **but YouTube may restrict uploaded videos to `private` visibility** until the project passes audit verification.
2. **"Viewed vs. Swiped Away" API Absence:** YouTube does not expose the Shorts feed *Shown in feed / Viewed vs. Swiped Away* metric in the public Analytics API. Agent G uses official retention & engagement proxies (`views`, `engagedViews`, `averageViewDuration`, `averageViewPercentage`, `subscribersGained`), and the Dashboard provides an optional Studio CSV/manual import box.
3. **YouTube Analytics Processing Delay:** Official Analytics data lags by 2–3 days.
4. **CPU-Only Cloud Rendering:** GitHub Actions free runners have no GPU, so the editing engine uses optimized FFmpeg + Pillow + `libass` 2.5D motion compositing (~1–2 minutes per Short) rather than heavy 3D GPU rendering.
5. **Render Free Cold Starts:** The Dashboard backend sleeps after 15 minutes of inactivity (~30s wake-up). Scheduled daily production runs via GitHub Actions independently of Render's sleep state.
6. **Roblox Footage Authenticity:** Out of the box, Agent C synthesizes smooth 30fps 2.5D Roblox-style obby/chase scenes with live official Roblox thumbnails so zero third-party creator videos are ever scraped. For maximum channel authenticity, record original Roblox gameplay clips into the permitted footage library.

---

## 3. Required Account Connections & Credentials Checklist
- `DATABASE_URL` (Neon Postgres connection string)
- `GEMINI_API_KEY` (Google AI Studio free key)
- `GROQ_API_KEY` (Optional Groq free key)
- `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN` (Google Cloud OAuth2)
- `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET` (if using Cloudinary storage)
- `GITHUB_REPO`, `GITHUB_PAT` (optional, to trigger cloud runs directly from the web dashboard)
