---
name: gsk-ad-vault-multiplatform-pub
chapter: "08_marketing_ads_social"
description: >-
  Archives finished game ad creatives in a Git-light campaign vault backed by
  GitHub Releases and automates multi-platform publishing, SEO metadata
  optimization, and Safe Video Replace across TikTok, Facebook Reels, YouTube
  Shorts, Instagram Reels, and X. Activates after creative QC passes in
  gsk-ad-trailer-director-qc. Does not edit or render raw video timelines
  (see gsk-ad-trailer-director-qc).
---

# Campaign Vault & 5-Platform Automated Video Publisher

## Chapter & Gate Contract

- **Chapter:** `08_marketing_ads_social`
- **Upstream Prerequisites:**
  - QC-approved `.mp4` creatives (`qc.html` zero red errors) plus untouched full-resolution poster art and contact sheets.
  - Target campaign brief containing live store URLs, UTM parameters, and geo-targeting tags.
  - Authenticated local browser profiles stored strictly inside a gitignored `profiles/` directory.
- **Mandatory Outputs (Gate Artifacts):**
  - Lightweight Git catalog entries (`catalog/<campaign_id>.json`, untouched full-size poster PNGs, contact sheets) with `0` `.mp4` binaries in Git history.
  - Heavy `.mp4` assets vaulted to GitHub Releases (`<= 2 GB` per clip, zero Git LFS bandwidth cost) with SHA-256 digests logged in `catalog/`.
  - Per-platform publication ledger (`published_log.json`) containing verified live URLs, tailored SEO copy, UTM links, first-comment pins, and replace/rollback status.

## 3-Tier Execution Adapter

Resolve the active publishing and vault backend before uploading or scheduling posts:

```bash
python adapters/detect_env.py --capability ad_publish --json
```

- **Tier A (Configured Studio Publisher):** Uses the `ad_publish` Python module resolved from `detect_env.py --capability ad_publish --json` for automated GitHub Releases vaulting, 5-platform isolated-profile publishing, Safe Video Replace workflows, and cooldown queue orchestration.
- **Tier B (GitHub CLI + Platform APIs / Playwright):** Uses `gh release create` / `gh release upload` for zero-LFS binary hosting combined with official YouTube Data API v3, Meta Graph API (Reels), X API v2, or controlled Playwright automation using isolated gitignored profiles.
- **Tier C (Zero-Automation Fallback):** Generates the structured `catalog/` metadata bundle, platform-specific SEO caption/hashtag/UTM Markdown sheets, and a local SHA-256 release manifest ready for manual creator upload.

## Step-by-Step Procedure

### 1. Maintain the Split Vault Architecture (Git Metadata vs GitHub Releases Video)
Keep the campaign repository fast, cloneable, and permanently free of Git LFS overage fees:
- **In Git (`catalog/`):** Commit ONLY lightweight JSON manifests, `edl.json` references, SEO copy variants, `qc.html` summaries, contact sheets, and **untouched full-size key-art posters** (never downscale original master art).
- **In GitHub Releases (`gh release`):** Store every heavy `.mp4` clip (up to `2 GB` per release asset) under tag `<game-slug>-<campaign>-v<N>`:

```bash
gh release create "game-launch-v1" ./exports/*_hook*.mp4 --title "Launch Campaign v1" --notes "QC verified creatives"
```

- Record each asset's release URL, byte size, duration, hook ID, and SHA-256 checksum inside `catalog/<campaign_id>.json`:

```json
{
  "campaign_id": "launch_v1",
  "release_tag": "game-launch-v1",
  "clips": [
    {
      "hook": "_hookA",
      "aspect": "9:16",
      "sha256": "<64-hex-digest>",
      "release_asset": "trailer_9x16_hookA.mp4"
    }
  ]
}
```

- Enforce `.gitignore` blocking `*.mp4`, `*.mov`, `*.avi`, `profiles/`, `cookies/`, and `*.session`.

### 2. AI SEO Metadata, UTM Tracking & First-Comment Packaging
Generate distinct, platform-native metadata per creative variant—never blast identical copy-pasted captions across all 5 networks:

| Platform | Title / Hook Cap | Hashtag Budget | Store Link Placement | UTM `utm_source` / `utm_medium` |
|---|---|---|---|---|
| YouTube Shorts | `<= 60` chars search-indexed | 3–5 targeted tags | Pinned first comment + description | `youtube` / `shorts` |
| TikTok | `<= 150` chars native hook | 3–5 niche gaming tags | Bio link CTA (avoid dead URLs) | `tiktok` / `short_video` |
| Facebook Reels | 1-line punchy hook above fold | 2–4 clean tags | Pinned first comment with UTM | `facebook` / `reels` |
| Instagram Reels | 1-line visual hook + spacing | 3–5 genre tags | Bio / sticker CTA (no raw links) | `instagram` / `reels` |
| X (Twitter) | 1–2 crisp sentences + native clip | 0–2 tags max | **First self-reply** (protects reach) | `x` / `video_post` |

Standardized UTM template recorded in `published_log.json`:

```text
https://<store-or-landing-url>?utm_source=<platform>&utm_medium=<format>&utm_campaign=<campaign_id>&utm_content=<hookA..E>
```

### 3. Isolated Gitignored Browser Profiles & Anti-Spam Cooldown Queues
- Bind each platform account to its own dedicated, gitignored profile directory (`profiles/<platform>_<account>/`) so session cookies and storage never bleed across accounts or enter Git.
- Configure explicit `.gitignore` guardrails in the vault root:

```gitignore
*.mp4
*.mov
*.avi
profiles/
cookies/
*.session
```

- Enforce strict **anti-spam cooldown queues**:
  - Minimum `4–6` hours spacing between posts on the same platform account (`1–2` high-value posts/day max).
  - Randomized jitter (`+-15–40` minutes) on queued slots to maintain natural cadence and avoid automated shadowbans.
  - Halt the queue immediately if any platform displays a login prompt, CAPTCHA, or security challenge—escalate to a human operator rather than retrying or attempting to bypass challenges.

### 4. Execute Safe Video Replace Workflows
When a published clip needs a hotfix (caption typo, audio glitch, or upgraded hook), choose the strategy matching platform duplicate-detection behavior:
1. **`safe_upload_first` (With Automatic Rollback — Default for YouTube, X, Facebook):**
   - Upload the fixed `.mp4` first as `Unlisted`/`Draft` and confirm transcoding, audio sync, and playback URL.
   - Switch the verified upload to `Public`, then archive/remove the superseded post.
   - If the replacement fails at any stage, abort and leave the original live post untouched (`0` downtime).
2. **`anti_duplicate_delete_first` (Lossless Container Remux — For Duplicate-Sensitive Feeds like TikTok & IG Reels):**
   - Re-mux losslessly to generate a fresh container hash and metadata atoms with zero re-encoding quality loss:

```bash
ffmpeg -i fixed_clip.mp4 -c copy -map_metadata -1 -movflags +faststart fixed_clip_remux.mp4
```

   - Delete the broken post, wait the platform cooldown (`>= 15–30` minutes), upload the remuxed file, and verify live rendering.

### 5. Post-Publish Verification & Hook A/B Attribution
- Confirm every published post renders at the intended aspect ratio (`9:16` / `16:9`), plays audio cleanly, and points to a `HTTP 200` UTM store destination.
- Record each live URL alongside its hook ID (`_hookA..E`) in `published_log.json` so 48-hour 3-second hold rate, completion rate, and CTR loop directly into the next `gsk-ad-trailer-director-qc` batch.

## Safety Boundaries

- Never commit `.mp4` binaries, browser `profiles/`, cookies, or platform API tokens to Git.
- Never attempt to solve or bypass platform CAPTCHAs or anti-bot gates automatically; pause and request human intervention.
- Never post fake engagement, scripted mass likes, or duplicate-spam uploads across multiple accounts.

## Verification Gate

1. **Git Cleanliness Check:** `git ls-files` and `scripts/build_hygiene_audit.py` confirm `0` `.mp4` files, `0` profile/cookie directories, and `0` secrets tracked in Git.
2. **Release Integrity Check:** Every clip in `catalog/<campaign_id>.json` resolves to an active GitHub Release asset with matching SHA-256 digest.
3. **Live Publication Check:** Every targeted platform in `published_log.json` records a verified live URL, platform-tailored SEO metadata, valid UTM query string, and zero unresolved rollback errors.
4. **Cooldown Audit:** Queue timestamps verify zero posts violated the per-account anti-spam cooldown window.

## Lessons

| Date | Failure Mode Observed | Prevention Rule | Enforcing Mechanism |
|---|---|---|---|
| Baseline | Committing raw `.mp4` trailers into Git bloated the repo over 4 GB and broke CI clones. | Keep Git strictly for lightweight `catalog/` JSON + untouched posters; upload `.mp4` clips to GitHub Releases. | `.gitignore` + Gate #1 check |
| Baseline | Deleting a broken TikTok video and re-uploading the identical file triggered silent 0-view duplicate suppression. | Use `anti_duplicate_delete_first` with lossless FFmpeg container remux (`-c copy -map_metadata -1`) and cooldown wait. | Step 4 Safe Video Replace |
| Baseline | Placing raw store URLs in the primary X post body cut organic reach by >60%. | Keep the primary X post native video + hook only; post the UTM store link in the automated first self-reply. | Step 2 Platform SEO rules |
| Baseline | Browser profile directory committed to Git leaked active social login cookies. | Isolate all browser profiles strictly in gitignored `profiles/` and run `scripts/build_hygiene_audit.py` before push. | `.gitignore` + Hygiene Gate |
