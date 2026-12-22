#!/usr/bin/env bash
# Games Academy (gsk-*) Multi-AI Skill Installer for Linux / macOS / Git Bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_SRC="${REPO_ROOT}/skills"
GATEWAY_SKILLS=("gsk-router" "gsk-wave-orchestrator" "gsk-qa-autofix-gate")

ACTION=""
TARGET=""
INSTALL_MODE=""
STANDALONE=0
UNINSTALL=0

usage() {
  cat <<'EOF'
Usage:
  ./install.sh --list [--mode router|full]
  ./install.sh --global [--mode router|full] [--uninstall]
  ./install.sh --target <game_dir> [--mode router|full] [--standalone] [--uninstall]

Modes:
  router  (default for --global and --target): installs only the 3 gateway skills
          (gsk-router, gsk-wave-orchestrator, gsk-qa-autofix-gate) and writes
          .gsk_root / .gsk_academy_root discovery markers.
  full    installs all 41 gsk-* skills (automatic when --standalone is set).
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --list) ACTION="list"; shift ;;
    --global) ACTION="global"; shift ;;
    --target) ACTION="target"; TARGET="$2"; shift 2 ;;
    --mode) INSTALL_MODE="$2"; shift 2 ;;
    --standalone) STANDALONE=1; shift ;;
    --uninstall) UNINSTALL=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown arg: $1" >&2; usage; exit 1 ;;
  esac
done

if [[ -n "${INSTALL_MODE}" && "${INSTALL_MODE}" != "router" && "${INSTALL_MODE}" != "full" ]]; then
  echo "Invalid --mode: ${INSTALL_MODE} (expected 'router' or 'full')" >&2
  exit 1
fi

EFFECTIVE_MODE="${INSTALL_MODE}"
if [[ -z "${EFFECTIVE_MODE}" ]]; then
  if [[ "${STANDALONE}" -eq 1 ]]; then
    EFFECTIVE_MODE="full"
  else
    EFFECTIVE_MODE="router"
  fi
fi

mapfile -t ALL_SKILLS < <(find "${SKILLS_SRC}" -mindepth 1 -maxdepth 1 -type d -name 'gsk-*' | sort)

is_gateway() {
  local name="$1"
  for g in "${GATEWAY_SKILLS[@]}"; do
    if [[ "${name}" == "${g}" ]]; then return 0; fi
  done
  return 1
}

SELECTED=()
for s in "${ALL_SKILLS[@]}"; do
  name="$(basename "${s}")"
  if [[ "${ACTION}" == "list" ]]; then
    if [[ "${INSTALL_MODE}" != "router" ]] || is_gateway "${name}"; then
      SELECTED+=("${s}")
    fi
  elif [[ "${UNINSTALL}" -eq 1 && "${INSTALL_MODE}" != "router" ]]; then
    SELECTED+=("${s}")
  elif [[ "${EFFECTIVE_MODE}" == "router" ]]; then
    if is_gateway "${name}"; then
      SELECTED+=("${s}")
    fi
  else
    SELECTED+=("${s}")
  fi
done

if [[ "${ACTION}" == "list" ]]; then
  echo "Games Academy Skills (${#SELECTED[@]}):"
  for s in "${SELECTED[@]}"; do
    name="$(basename "${s}")"
    if is_gateway "${name}"; then
      echo "  - ${name} [gateway]"
    else
      echo "  - ${name}"
    fi
  done
  exit 0
fi

if [[ "${ACTION}" == "global" ]]; then
  # Single canonical global root shared by Antigravity & OpenAI Codex (never duplicated to ~/.gemini/config/skills)
  AGENTS_ROOT="${HOME}/.agents/skills"
  CLAUDE_ROOT="${HOME}/.claude/skills"
  MARKER="${AGENTS_ROOT}/.gsk_academy_root"

  if [[ "${UNINSTALL}" -eq 1 ]]; then
    for s in "${SELECTED[@]}"; do
      name="$(basename "${s}")"
      rm -rf "${CLAUDE_ROOT:?}/${name}"
      rm -rf "${AGENTS_ROOT:?}/${name}"
    done
    if [[ "${INSTALL_MODE}" != "router" ]]; then
      rm -f "${MARKER}"
    fi
    echo "Removed ${#SELECTED[@]} gsk-* skills from ${AGENTS_ROOT} and ${CLAUDE_ROOT}"
    exit 0
  fi

  mkdir -p "${AGENTS_ROOT}" "${CLAUDE_ROOT}"
  for s in "${SELECTED[@]}"; do
    name="$(basename "${s}")"
    rm -rf "${AGENTS_ROOT:?}/${name}"
    cp -R "${s}" "${AGENTS_ROOT}/${name}"
    printf '%s' "${REPO_ROOT}" > "${AGENTS_ROOT}/${name}/.gsk_root"

    rm -rf "${CLAUDE_ROOT:?}/${name}"
    ln -s "${AGENTS_ROOT}/${name}" "${CLAUDE_ROOT}/${name}" 2>/dev/null || cp -R "${AGENTS_ROOT}/${name}" "${CLAUDE_ROOT}/${name}"
  done
  printf '%s' "${REPO_ROOT}" > "${MARKER}"
  echo "Installed ${#SELECTED[@]} gsk-* skills (mode=${EFFECTIVE_MODE}) to ${AGENTS_ROOT}"
  echo "Mirrored to ${CLAUDE_ROOT} and wrote marker ${MARKER} -> ${REPO_ROOT}"
  exit 0
fi

if [[ "${ACTION}" == "target" && -n "${TARGET}" ]]; then
  if [[ "${UNINSTALL}" -eq 1 ]]; then
    if [[ -L "${TARGET}/.claude/skills" ]]; then
      rm -f "${TARGET}/.claude/skills"
    else
      for s in "${SELECTED[@]}"; do
        rm -rf "${TARGET}/.claude/skills/$(basename "${s}")"
      done
    fi
    for s in "${SELECTED[@]}"; do
      rm -rf "${TARGET}/.agents/skills/$(basename "${s}")"
    done
    if [[ "${INSTALL_MODE}" != "router" ]]; then
      rm -f "${TARGET}/.gsk_root"
      rm -rf "${TARGET}/.gsk_academy"
    fi
    echo "Uninstalled gsk-* skills from ${TARGET}"
    exit 0
  fi

  mkdir -p "${TARGET}/.agents/skills"
  TARGET_ABS="$(cd "${TARGET}" && pwd)"
  RESOLVED_ROOT="${REPO_ROOT}"

  if [[ "${STANDALONE}" -eq 1 ]]; then
    STANDALONE_DIR="${TARGET_ABS}/.gsk_academy"
    rm -rf "${STANDALONE_DIR}"
    mkdir -p "${STANDALONE_DIR}"
    for sub in adapters scripts templates; do
      if [[ -d "${REPO_ROOT}/${sub}" ]]; then
        cp -R "${REPO_ROOT}/${sub}" "${STANDALONE_DIR}/${sub}"
      fi
    done
    for f in manifest.json profiles.json FAST_DISPATCH.md AGENTS.md CLAUDE.md; do
      if [[ -f "${REPO_ROOT}/${f}" ]]; then
        cp "${REPO_ROOT}/${f}" "${STANDALONE_DIR}/${f}"
      fi
    done
    RESOLVED_ROOT="${STANDALONE_DIR}"
  fi

  for s in "${SELECTED[@]}"; do
    name="$(basename "${s}")"
    rm -rf "${TARGET_ABS}/.agents/skills/${name}"
    cp -R "${s}" "${TARGET_ABS}/.agents/skills/${name}"
    printf '%s' "${RESOLVED_ROOT}" > "${TARGET_ABS}/.agents/skills/${name}/.gsk_root"
  done
  printf '%s' "${RESOLVED_ROOT}" > "${TARGET_ABS}/.gsk_root"

  mkdir -p "${TARGET_ABS}/.claude"
  if [[ ! -e "${TARGET_ABS}/.claude/skills" || -L "${TARGET_ABS}/.claude/skills" ]]; then
    rm -f "${TARGET_ABS}/.claude/skills"
    ln -s "../.agents/skills" "${TARGET_ABS}/.claude/skills" 2>/dev/null || cp -R "${TARGET_ABS}/.agents/skills" "${TARGET_ABS}/.claude/skills"
  else
    for s in "${SELECTED[@]}"; do
      name="$(basename "${s}")"
      rm -rf "${TARGET_ABS}/.claude/skills/${name}"
      ln -s "${TARGET_ABS}/.agents/skills/${name}" "${TARGET_ABS}/.claude/skills/${name}" 2>/dev/null || cp -R "${TARGET_ABS}/.agents/skills/${name}" "${TARGET_ABS}/.claude/skills/${name}"
    done
  fi

  echo "Installed ${#SELECTED[@]} gsk-* skills (mode=${EFFECTIVE_MODE}, standalone=${STANDALONE}) to ${TARGET_ABS}/.agents/skills"
  echo "Recorded root marker: ${TARGET_ABS}/.gsk_root -> ${RESOLVED_ROOT}"
  exit 0
fi

usage
exit 1
