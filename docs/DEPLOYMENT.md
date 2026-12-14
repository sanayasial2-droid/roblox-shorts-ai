# Zero-Cost Cloud Deployment Guide (₹0 / No Credit Card)

Because your local computer is low-end, **all AI inference, video rendering, database persistence, and scheduling run remotely on free cloud services**.

---

## 1. Create Free Accounts (No Credit Card Required)
1. **GitHub** (Execution & Cron Scheduling): Push `roblox-shorts-ai` to a GitHub repository.
   - Public repo: Unlimited free standard Linux runner minutes.
   - Private repo: 2,000 free Linux minutes/month ($12 credit), 500 MB artifact storage.
2. **Neon** (Persistent Serverless Postgres): Create a free project at `neon.tech` (1 GB storage, 100 CU-hours/month, scales to zero, permanent free tier). Copy your `DATABASE_URL` (`postgresql://...`).
3. **Google AI Studio** (Free Gemini API): Create an API key at `aistudio.google.com` without linking billing (`GEMINI_API_KEY`).
4. **Groq Console** (Free Backup LLM): Optional free key at `console.groq.com` (`GROQ_API_KEY`).
5. **Cloudinary** (Optional 25 GB Free Media Storage) or **Google Drive API** (15 GB Free): Create a free Cloudinary account (`CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, `CLOUDINARY_API_SECRET`) or set `STORAGE_PROVIDER=gdrive`.
6. **Google Cloud Project** (YouTube Data API v3 + YouTube Analytics API):
   - Enable **YouTube Data API v3** and **YouTube Analytics API** (free).
   - Configure OAuth Consent Screen (External -> Testing mode, add your Google account as a Test User, or submit for verification for full public publishing).
   - Create **OAuth 2.0 Web Client** credentials (`YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`) and add your Render backend callback URL: `https://<your-render-service>.onrender.com/api/auth/youtube/callback`.

---

## 2. Deploy Control Plane API (Render Free Tier)
1. Log into `render.com` with GitHub (no credit card).
2. Click **New + -> Blueprint** (or Web Service) and select your `roblox-shorts-ai` repo (`render.yaml` is included).
3. Add environment variables in Render (`DATABASE_URL`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REDIRECT_URI`, `FRONTEND_ORIGIN`, `GITHUB_REPO`, `GITHUB_PAT`).
4. Deploy and copy your live API URL (e.g. `https://roblox-shorts-api.onrender.com`).

---

## 3. Deploy Dashboard UI (Vercel Hobby Tier)
1. Log into `vercel.com` with GitHub (no credit card).
2. Import the repository and set **Root Directory** to `frontend`.
3. Add Environment Variable:
   - `NEXT_PUBLIC_API_URL=https://roblox-shorts-api.onrender.com`
4. Deploy! Open your Vercel URL and update `FRONTEND_ORIGIN` on Render to match your Vercel domain.

---

## 4. Connect YouTube OAuth2 & Enable GitHub Secrets
1. Open your Dashboard -> **Settings** -> click **Authorize YouTube Channel (OAuth2)**.
2. Complete Google consent and copy the returned `youtube_refresh_token`.
3. Add `YOUTUBE_REFRESH_TOKEN` to **Render Environment Variables** AND **GitHub Repository Secrets** (`Settings -> Secrets and variables -> Actions`), alongside `DATABASE_URL`, `GEMINI_API_KEY`, `GROQ_API_KEY`, and Cloudinary secrets.
4. GitHub Actions (`daily-production.yml` at 13:30 UTC and `analytics-sync.yml` at 09:00 UTC) will now run daily with zero local compute!

---

## 5. Adding Permitted Original Roblox Gameplay Footage
- Upload your own recorded 30–60s Roblox gameplay clips into `backend/data/footage/<GameName>/<category>/clip.mp4` (categories: `obby`, `chase`, `fail`, `victory`, `showcase`, `reaction`) or store them in Cloudinary/Google Drive.
- Agent C automatically indexes them with `original_creator` license status; any clips without verified permission are blocked.
