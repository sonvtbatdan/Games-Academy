#!/usr/bin/env bash
# Games Academy (gsk-*) Skill Encyclopedia Installer for Linux / macOS / Git Bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_SRC="${REPO_ROOT}/skills"
MODE=""
TARGET=""
UNINSTALL=0

usage() {
  cat <<'EOF'
Usage:
  ./install.sh --list
  ./install.sh --target <project_dir> [--uninstall]
  ./install.sh --global [--uninstall]
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --list) MODE="list"; shift ;;
    --global) MODE="global"; shift ;;
    --target) MODE="target"; TARGET="$2"; shift 2 ;;
    --uninstall) UNINSTALL=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown arg: $1" >&2; usage; exit 1 ;;
  esac
done

mapfile -t SKILLS < <(find "${SKILLS_SRC}" -mindepth 1 -maxdepth 1 -type d -name 'gsk-*' | sort)

if [[ "${MODE}" == "list" ]]; then
  echo "Games Academy Skills (${#SKILLS[@]}):"
  for s in "${SKILLS[@]}"; do
    echo "  - $(basename "${s}")"
  done
  exit 0
fi

DESTS=()
if [[ "${MODE}" == "global" ]]; then
  DESTS=("${HOME}/.gemini/config/skills" "${HOME}/.claude/skills" "${HOME}/.agents/skills")
elif [[ "${MODE}" == "target" && -n "${TARGET}" ]]; then
  DESTS=("${TARGET}/.agents/skills" "${TARGET}/.claude/skills")
else
  usage
  exit 1
fi

for root in "${DESTS[@]}"; do
  if [[ "${UNINSTALL}" -eq 1 ]]; then
    for s in "${SKILLS[@]}"; do
      rm -rf "${root}/$(basename "${s}")"
    done
    echo "Removed ${#SKILLS[@]} gsk-* skills from ${root}"
  else
    mkdir -p "${root}"
    for s in "${SKILLS[@]}"; do
      name="$(basename "${s}")"
      rm -rf "${root}/${name}"
      cp -R "${s}" "${root}/${name}"
    done
    echo "Installed ${#SKILLS[@]} gsk-* skills to ${root}"
  fi
done
