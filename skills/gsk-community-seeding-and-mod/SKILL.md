---
name: gsk-community-seeding-and-mod
chapter: "08_marketing_ads_social"
description: >-
  Runs the organic community growth engine covering long and short devlogs,
  presskits, 16:9 lore videos, 9:16 vertical pixel promos, rule-compliant
  group variant posting with human-safe cooldowns, and 3-channel community
  Q&A and moderation synced to GM dashboards. Activates during wishlist drives,
  playtest recruitment, and post-launch community ops. Does not run paid UA
  trailer QC or GitHub Releases ad vaulting (see gsk-ad-trailer-director-qc
  and gsk-ad-vault-multiplatform-pub).
---

# Organic Community Seeding, Devlogs & 3-Channel Moderation

## Chapter & Gate Contract

- **Chapter:** `08_marketing_ads_social`
- **Upstream Prerequisites:**
  - Verified playable milestone or vertical slice with fresh lossless gameplay screenshots, GIFs, and sprint changelog notes.
  - Brand tone and forbidden-term list from the project lexicon / Art Bible.
  - Community rules manifest (`community_rules.json`) listing target groups/subreddits, promo windows, required flairs, and link policies.
- **Mandatory Outputs (Gate Artifacts):**
  - Complete presskit (`presskit/`) plus multi-format devlog pack (long Steam/itch.io devlog, short community post, bullet changelog).
  - Organic video assets: `16:9` lore/devlog video and `9:16` vertical pixel/gameplay promo clips.
  - Rule-compliant group seeding queue with unique per-community copy variants and human-safe cooldown logs.
  - Unified 3-channel moderation & Q&A triage log (Fanpage, chat groups, Discord) synced with GM support tickets.

## 3-Tier Execution Adapter

Probe available studio community and media automation tools before dispatching jobs:

```bash
python adapters/detect_env.py --capability community_ops --json
python adapters/detect_env.py --capability ad_video --json
```

- **Tier A (Configured Studio Suite):** Uses the resolved `community_ops` capabilities (`idea2post` for long/short devlog & presskit drafting, `groupposter_dir` for rule-aware group variant posting/commenting with human-safe cooldown queues, `anypage_dir` for 3-channel Fanpage/group/Discord Q&A & moderation synced to GM dashboards) alongside local `16:9` lore video / `9:16` vertical pixel-promo studios or DaVinci Resolve MCP.
- **Tier B (Open APIs & MCP Bridges):** Uses Discord Bot API/webhooks, Meta Graph API for Page inbox triage, DaVinci Resolve MCP or FFmpeg for `16:9` lore and `9:16` pixel promos, and static `presskit.html` generators.
- **Tier C (Zero-Automation Fallback):** Produces ready-to-publish Markdown devlog bundles, `presskit.md` + asset directory, per-group variant CSV with manual schedule, and structured Discord/Fanpage FAQ + bug-report macros.

## Step-by-Step Procedure

### 1. Author Long/Short Devlogs & Presskits
Transform engineering milestones into authentic, story-driven updates players genuinely want to share (via `idea2post` in Tier A or structured templates in Tier B/C):
- **Presskit (`presskit/`):** Organize a drop-in media directory journalists and creators can download in one click:

```text
presskit/
├── fact_sheet.md          # Genre, platforms, release window, price, studio bio, press email
├── elevator_pitch.md      # 1-sentence hook + 1-paragraph synopsis + 5 key differentiators
├── logos/                 # Untouched full-res PNGs (light, dark, transparent icon)
├── screenshots/           # 6–10 crisp lossless gameplay screenshots (zero debug HUD)
└── trailers/              # Links to Store-safe 16:9 trailer & 9:16 vertical reel
```

- **Long Devlog (`600–1,200` words — Steam News / itch.io / Studio Blog):** Open with a striking before/after GIF, break down *one* concrete design or tech problem solved this sprint with real numbers, and finish with a single wishlist or playtest CTA.
- **Short Devlog (`80–160` words — Discord / Reddit / Facebook Groups):** 1 punchy hook + 3 crisp bullets + 1 genuine open question inviting community feedback.

### 2. Produce `16:9` Lore Videos & `9:16` Vertical Pixel Promos
Pair written devlogs with high-retention organic video formats:
- **`16:9` Lore / Behind-the-Scenes Video (`2–5` min):**
  - Combine voiceover or subtitled worldbuilding with captured gameplay loops and subtle BGM (`-14 LUFS`, `-1.0 dBTP`).
  - Include YouTube chapter timestamps (`00:00`, `00:35`, `01:40`, ...) and a high-contrast readable thumbnail (`1280x720`, untouched master key-art derivative).
  - Render via configured local studio video tools, DaVinci Resolve MCP, or pure FFmpeg filtergraphs.
- **`9:16` Vertical Pixel / Gameplay Promos (`15–30` sec):** Preserve razor-sharp integer scaling on pixel art so sprites never blur on mobile screens:

```bash
ffmpeg -i pixel_capture_320x180.mp4 -vf "scale=1080:1920:force_original_aspect_ratio=increase:flags=neighbor,crop=1080:1920" -c:v libx264 -crf 18 -pix_fmt yuv420p vertical_pixel_promo.mp4
```

### 3. Rule-Aware Group Variant Posting & Human-Safe Cooldowns
Never fire identical link-spam posts across multiple groups or subreddits:
1. **Enforce `community_rules.json` Before Queuing:**

```json
{
  "group_id": "indie_pixel_showcase",
  "allowed_days": ["Sat"],
  "require_flair": "Screenshot Saturday",
  "external_link_in_post": false,
  "min_repeat_days": 7,
  "max_posts_per_month": 3
}
```

   Skip or reschedule any group whose rule window is closed or whose repeat cooldown has not elapsed.
2. **Per-Group Unique Copy Variants:** Tailor hook, tone, and discussion question to each community's focus:
   - **Art & Pixel Communities:** Highlight palette choices, silhouette iteration, shader breakdown, or before/after animation frames.
   - **Mechanics & Strategy Groups:** Share exact balance math, AI behavior edge cases, or level-solver trade-offs.
   - **General Indie Player Groups:** Lead with a relatable 5-second gameplay clip and ask a direct player-choice question.
3. **Human-Safe Cooldowns & Genuine Replies:**
   - Space cross-group posts with randomized delays (`>= 20–45` minutes between distinct groups; `>= 7` days per same group).
   - Prioritize thoughtful, specific replies to real player comments asking about mechanics, accessibility, or demo availability.

### 4. 3-Channel Community Q&A & Moderation Synced to GM Dashboards
Operate one unified triage pipeline across **Fanpage comments/DMs, Community Chat Groups, and Discord** (via `anypage_dir` in Tier A or webhook routing in Tier B/C):

| Triage Category | Auto-Action Permitted | Escalation Target | SLA / Closure Rule |
|---|---|---|---|
| `FAQ / Gameplay Help` | Draft grounded reply from wiki/changelog | Community lead approval if ambiguous | Link verified guide section |
| `Bug Report` | Extract build version, OS, repro steps | GM dashboard bug ticket + thread ID | Reply with patch version when fixed |
| `Balance Feedback` | Tag topic & aggregate weekly sentiment | Game design ledger (Chapter 03) | Summarize top changes in next devlog |
| `Account / Payment` | Collect non-sensitive ticket ID only | Private GM support queue (never public) | Verify server ledger before resolution |
| `Abuse / Spam` | Auto-hide phishing/slurs + log audit row | Moderator review queue | Preserve append-only mod log |

- **Grounded FAQ Discipline:** Never fabricate unannounced launch dates, gift codes, or refund promises; every factual claim must cite a versioned changelog or FAQ entry.
- **GM Dashboard Payload Schema:**

```json
{
  "source_channel": "discord",
  "thread_id": "1234567890",
  "category": "bug_report",
  "build_version": "1.0.4",
  "platform": "android",
  "summary": "Pause overlay fails to resume after rewarded ad dismiss",
  "status": "open"
}
```

## Safety Boundaries

- Never run scripted mass-liking, fake accounts, vote manipulation, or incentivized review schemes.
- Never ignore a group's self-promotion policy or post banned external links in link-restricted communities.
- Never auto-publish unverified promises (release dates, discounts, compensation) from Q&A bots without human sign-off.

## Verification Gate

1. **Presskit & Devlog Check:** `presskit/` contains `fact_sheet.md`, untouched full-res logos, and `>= 6` clean gameplay screenshots; devlog copy passes spelling and brand-lexicon checks.
2. **Video Integrity Check:** `ffprobe` verifies `16:9` lore and `9:16` promo videos match target resolution/FPS/LUFS, and visual inspection confirms crisp pixel edges (`0` bilinear blur).
3. **Rule & Cooldown Audit:** `100%` of queued posts satisfy `community_rules.json`, contain distinct per-group copy variants, and obey minimum cooldown spacing.
4. **3-Channel Moderation Sync Test:** Submit 1 synthetic FAQ query and 1 synthetic bug report in a staging channel; confirm accurate triage classification, grounded draft reply, and GM ticket creation with `0` leaked credentials.

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcing Mechanism |
|---|---|---|---|
| Baseline | Posting identical link-heavy copy across 10 groups in 5 minutes caused instant group bans and domain throttling. | Require unique per-group copy variants, enforce each group's promo-day rule, and apply randomized human-safe cooldowns. | `community_rules.json` + cooldown validator |
| Baseline | Scaling 320x180 pixel-art clips to 1080x1920 with default bicubic filtering smeared sprites into blurry gradients. | Force nearest-neighbor scaling (`flags=neighbor`) on every pixel-art vertical promo render. | Step 2 FFmpeg profile check |
| Baseline | Community Q&A bot hallucinated an unreleased launch date and fake gift code in reply to a player comment. | Ground all FAQ drafts strictly in versioned changelog/wiki facts and require human approval for dates, pricing, or rewards. | Step 4 grounded-FAQ policy |
| Baseline | Playtester bug reports sent to Fanpage DMs never reached engineering, causing avoidable launch-day crashes. | Route Fanpage, chat groups, and Discord into one GM triage queue tagged by build version and thread URL. | Verification Gate #4 |
