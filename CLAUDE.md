@AGENTS.md

## Claude Code Bridge Notes
- **Shared Skill Mirror:** `.claude/skills/` is junctioned/symlinked to `.agents/skills/` by `install.ps1`/`install.sh` (default `-Mode router` installs only the 3 gateway skills to keep context lean).
- **Root Resolution:** Resolve `<ACADEMY_ROOT>` via `$GSK_ACADEMY_ROOT`, `.gsk_root`, or `~/.agents/skills/.gsk_academy_root`, and read downstream `skills/gsk-*/SKILL.md` files strictly on demand.
- **Parallel Execution:** Dispatch independent Wave lanes concurrently via the `Agent` tool in a single turn using the disjoint glob table in `docs/CONTRACT.md` (max 1–2 skills per worker).
- **Mandatory Gates:** Run `python "$GSK_ACADEMY_ROOT/scripts/wave_gate.py"` between every Wave and `python "$GSK_ACADEMY_ROOT/scripts/qa_pipeline.py"` before claiming completion.
- **Open-Source Safety:** Never commit personal paths, usernames, secrets, or `adapters/work_suite.local.json`; verify with `python tests/verify_academy.py` before pushing changes to Games Academy.
