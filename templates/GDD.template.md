# Game Design Document (GDD) Template

- **Game Title:** `<Working Title>`
- **Genre & Sub-Genre:** `<e.g., Portrait Grid Puzzle / Desktop Idle ARPG / 3D Bridge Puzzle>`
- **Primary Engine & Renderer:** `Godot 4.8 (GL Compatibility)` | `Web HTML5 / Three.js` | `Other`
- **Target Platforms & Aspect Ratios:** `<e.g., Mobile Portrait 1080x1920, Desktop 1280x720>`
- **Target Languages:** `<e.g., en, vi>`
- **Target Session Length:** `<e.g., 2-5 min per run>`

## 1. High-Concept Pitch (1 Sentence)
> `<Player role> <core verb> <interesting constraint> to <clear win stake>.`

## 2. Core Loop (30s / 5m / 30d)
- **Micro Loop (5–30s):** `<Input -> Immediate Feedback -> World Consequence>`
- **Session Loop (2–10m):** `<Goal -> Escalation -> Climax -> Settlement -> Retry>`
- **Meta Loop (Days/Weeks):** `<Unlocks / Progression / Mastery / Endless Score>`

## 3. Player Verbs & Skill Atoms
| Verb | Input (Desktop / Touch) | World Feedback | Decision Trade-off |
|---|---|---|---|
| `<Primary verb>` | `<Click / Tap>` | `<Visual + Audio>` | `<Cost / Risk>` |

## 4. Failure Modes & Non-Goals
- **Explicit Non-Goals (Out of Scope for MVP):** `<List 3-5 features deliberately cut>`
- **Genre Anti-Patterns Avoided:** `<e.g., Unwinnable soft-locks, dominant single strategy, unskippable text tutorials>`

## 5. Chapter 01 Exit Gate Checklist
- [ ] Single unambiguous core verb playable within 30 seconds
- [ ] Platform, resolution, and engine locked
- [ ] Regional AI/asset licensing constraints recorded
- [ ] `docs/SYSTEMS.md`, `docs/ART_BIBLE.md`, `docs/BALANCE_LEDGER.md`, `docs/ROADMAP.md` created
