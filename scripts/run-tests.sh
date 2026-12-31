#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: run-tests.sh [--trigger quick|preflight|ci|all]

Unified test runner for paru-wrapper.

Profiles:
  quick      Run bash -n, shellcheck (if installed), and fast unit tests
  preflight  Run syntax/lint checks, full unittest suite, and bats (if present)
  ci         Run full suite plus agent-preflight-check.sh (recursion-safe)
  all        Run everything (default)
EOF
}

TRIGGER="all"
while [[ $# -gt 0 ]]; do
    case "$1" in
        --trigger)
            if [[ $# -lt 2 || -z "${2:-}" ]]; then
                echo "ERROR: --trigger requires a value (quick|preflight|ci|all)." >&2
                exit 2
            fi
            TRIGGER="$2"
            shift 2
            ;;
        --trigger=*)
            TRIGGER="${1#*=}"
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            echo "ERROR: Unknown argument '$1'." >&2
            usage >&2
            exit 2
            ;;
    esac
done

case "$TRIGGER" in
    quick|preflight|ci|all) ;;
    *)
        echo "ERROR: Invalid trigger '$TRIGGER' (expected quick|preflight|ci|all)." >&2
        exit 2
        ;;
esac

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

BASH_FILES=(
    paru-wrapper
    pacman-wrapper
    paru-wrapper-gittinator
    paru-wrapper-gittinator-impl
    default-plugins/*.sh
    scripts/*.sh
    scripts/fnm-makepkg
)

echo "==> [run-tests] Trigger profile: $TRIGGER"

echo "[1/4] Checking bash syntax (bash -n)..."
for f in "${BASH_FILES[@]}"; do
    bash -n "$f"
done

echo "[2/4] Running shellcheck (if available)..."
if command -v shellcheck >/dev/null 2>&1; then
    shellcheck -S error "${BASH_FILES[@]}"
else
    echo "shellcheck not installed; skipping."
fi

echo "[3/4] Running Python unit tests..."
if [[ "$TRIGGER" == "quick" ]]; then
    python3 -m unittest -b test_bump_version.py test_pacman_wrapper.py test_fnm_makepkg.py
else
    python3 -m unittest discover -b -s . -p "test_*.py"
fi

echo "[4/4] Running bats & preflight checks..."
shopt -s nullglob
bats_files=( *.bats tests/*.bats )
shopt -u nullglob
if [[ "$TRIGGER" != "quick" && ${#bats_files[@]} -gt 0 ]]; then
    if command -v bats >/dev/null 2>&1; then
        bats "${bats_files[@]}"
    else
        echo "bats not installed; skipping ${#bats_files[@]} .bats file(s)."
    fi
fi

if [[ ( "$TRIGGER" == "ci" || "$TRIGGER" == "all" ) && "${PARU_WRAPPER_IN_PREFLIGHT:-0}" != "1" ]]; then
    PARU_WRAPPER_SKIP_RUN_TESTS=1 bash scripts/agent-preflight-check.sh
fi

echo "==> [run-tests] All checks PASSED ($TRIGGER)."
