# Autonomous Roblox Shorts AI Media System (₹0 Cost)

A cloud-first, zero-budget multi-agent YouTube Shorts production, editing, quality control, US-audience scheduling, and analytics platform.

## Architecture Highlights
- **Central Orchestrator + 7 Specialized Agents**:
  - **Agent A (`ResearchAgent`)**: Live Roblox player signals (`games.roblox.com`) + meme format & hook synthesis.
  - **Agent B (`CreativeDirector`)**: Originality scoring, deduplication, loopable scripts & frame-timed `VisualBeat` editing plans.
  - **Agent C (`FootageAgent`)**: Permitted gameplay library indexer + original procedural 2.5D Roblox-style motion sequence generator (strict license verification; zero creator reuploads).
  - **Agent D (`VideoEditorAgent`)**: FFmpeg + Pillow + ASS karaoke engine (`1080x1920`, dynamic camera motion, HUD cards, chat bubbles, retention progress bar, smooth transitions, procedural CC0 BGM + SFX, sidechain ducking, `-14 LUFS` loudness).
  - **Agent E (`QualityControlAgent`)**: `ffprobe`, `blackdetect`, `volumedetect`, caption timing coverage, license check, anti-repetition check + bounded repair loop.
  - **Agent F (`PublisherAgent`)**: OAuth2 YouTube Data API v3 scheduled uploads (`privacyStatus=private` + `publishAt` UTC), synthetic-media disclosure, duplicate prevention.
  - **Agent G (`AnalyticsAgent`)**: Tracks views, retention proxies, US share, and adaptively rebalances US ET/PT publishing windows.
- **White/Dark Next.js Dashboard**: Overview, Content Library (with video preview & script/QC inspector), Analytics, Agent Activity logs, and Settings.

## Quick Documentation
- [Phase 1 & 2: Free-Tier Audit & System Architecture](docs/ARCHITECTURE_AND_AUDIT.md)
- [Cloud Deployment & Credentials Setup](docs/DEPLOYMENT.md)
- [Handover, Cost Breakdown & Limitations](docs/HANDOVER.md)
