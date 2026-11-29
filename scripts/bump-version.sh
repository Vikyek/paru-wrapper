#!/usr/bin/env bash
set -euo pipefail

usage() {
    cat <<'EOF'
Usage: bump-version.sh [--dry-run] [--repo-dir <dir>] [auto|patch|minor|major]

Determine and apply the next semantic version across paru-wrapper metadata files.

Modes:
  auto    Determine bump from conventional commits since the last v* tag (default)
          - feat!: / <type>!: / BREAKING CHANGE: -> major
          - feat: -> minor
          - fix: / perf: / refactor: -> patch
          - Skips if HEAD is already tagged (v*) or is a chore(release): / skip commit
  patch   Increment patch version (X.Y.Z -> X.Y.(Z+1))
  minor   Increment minor version (X.Y.Z -> X.(Y+1).0)
  major   Increment major version (X.Y.Z -> (X+1).0.0)

Options:
  --dry-run         Print the planned version bump without modifying any files
  --repo-dir <dir>  Operate on the specified repository directory
  -h, --help        Show this help message and exit
EOF
}

DRY_RUN=false
REPO_DIR=""
MODE=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --dry-run)
            DRY_RUN=true
            shift
            ;;
        --repo-dir)
            if [[ $# -lt 2 || -z "${2:-}" ]]; then
                echo "ERROR: --repo-dir requires a directory argument." >&2
                exit 2
            fi
            REPO_DIR="$2"
            shift 2
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        auto|patch|minor|major)
            if [[ -n "$MODE" ]]; then
                echo "ERROR: Multiple bump modes specified ('$MODE' and '$1')." >&2
                exit 2
            fi
            MODE="$1"
            shift
            ;;
        *)
            echo "ERROR: Unknown argument '$1'." >&2
            usage >&2
            exit 2
            ;;
    esac
done

MODE="${MODE:-auto}"

if [[ -z "$REPO_DIR" ]]; then
    if [[ -f "$PWD/PKGBUILD" ]]; then
        REPO_DIR="$PWD"
    else
        REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
    fi
else
    REPO_DIR="$(cd "$REPO_DIR" && pwd)"
fi

PKGBUILD_PATH="$REPO_DIR/PKGBUILD"
if [[ ! -f "$PKGBUILD_PATH" ]]; then
    echo "ERROR: PKGBUILD not found in '$REPO_DIR'." >&2
    exit 1
fi

OLD_VER=$(grep -Po '^[[:space:]]*pkgver=\K[^\s#]+' "$PKGBUILD_PATH" | head -n 1 | tr -d '"'\''')
if [[ ! "$OLD_VER" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "ERROR: Invalid or non-semver pkgver '$OLD_VER' in $PKGBUILD_PATH." >&2
    exit 1
fi

LAST_TAG=""
if [[ "$MODE" == "auto" ]]; then
    if ! git -C "$REPO_DIR" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
        echo "ERROR: '$REPO_DIR' is not a git repository (required for auto mode)." >&2
        exit 1
    fi

    head_subject=$(git -C "$REPO_DIR" log -1 --format=%s HEAD 2>/dev/null || true)
    head_body=$(git -C "$REPO_DIR" log -1 --format=%B HEAD 2>/dev/null || true)

    if [[ "$head_subject" =~ ^chore\(release\): ]] || [[ "$head_body" == *"[skip bump]"* ]] || [[ "$head_body" == *"[skip ci]"* ]]; then
        echo "Skipping auto-bump: HEAD commit ('$head_subject') is a release/skip commit."
        exit 0
    fi

    head_tags=$(git -C "$REPO_DIR" tag --points-at HEAD 'v*' 2>/dev/null || true)
    if [[ -n "$head_tags" ]]; then
        head_tags_oneline=$(printf '%s' "$head_tags" | tr '\n' ' ' | sed 's/[[:space:]]*$//')
        echo "Skipping auto-bump: HEAD is already tagged ($head_tags_oneline)."
        exit 0
    fi

    LAST_TAG=$(git -C "$REPO_DIR" describe --tags --abbrev=0 --match 'v*' HEAD 2>/dev/null || true)
    if [[ -n "$LAST_TAG" ]]; then
        commit_range="${LAST_TAG}..HEAD"
    else
        commit_range="HEAD"
    fi

    subjects=$(git -C "$REPO_DIR" log "$commit_range" --format=%s 2>/dev/null || true)
    bodies=$(git -C "$REPO_DIR" log "$commit_range" --format=%B 2>/dev/null || true)

    if printf '%s\n' "$subjects" | grep -qE '^[[:alnum:]_-]+(\([^)]+\))?!:' || \
       printf '%s\n' "$bodies" | grep -qE '^BREAKING[ -]CHANGE:'; then
        BUMP_KIND="major"
    elif printf '%s\n' "$subjects" | grep -qE '^feat(\([^)]+\))?:'; then
        BUMP_KIND="minor"
    elif printf '%s\n' "$subjects" | grep -qE '^(fix|perf|refactor)(\([^)]+\))?:'; then
        BUMP_KIND="patch"
    else
        echo "Skipping auto-bump: no bump-worthy commits since ${LAST_TAG:-repository start}."
        exit 0
    fi
else
    BUMP_KIND="$MODE"
fi

IFS='.' read -r cur_major cur_minor cur_patch <<< "$OLD_VER"
case "$BUMP_KIND" in
    major)
        NEW_VER="$((cur_major + 1)).0.0"
        ;;
    minor)
        NEW_VER="${cur_major}.$((cur_minor + 1)).0"
        ;;
    patch)
        NEW_VER="${cur_major}.${cur_minor}.$((cur_patch + 1))"
        ;;
esac

echo "Current version: ${OLD_VER}"
if [[ "$MODE" == "auto" ]]; then
    echo "Last tag: ${LAST_TAG:-<none>}"
    echo "Detected bump: ${BUMP_KIND}"
else
    echo "Requested bump: ${BUMP_KIND}"
fi
echo "Target version: ${NEW_VER}"

candidate_files=(
    "PKGBUILD"
    ".SRCINFO"
    "Makefile"
    "paru-wrapper"
    "man1/paru-wrapper.1"
    "README.md"
)

if [[ "$DRY_RUN" == true ]]; then
    echo "Dry-run enabled; files that would be updated:"
    for rel in "${candidate_files[@]}"; do
        if [[ -f "$REPO_DIR/$rel" ]]; then
            echo "  - $rel"
        fi
    done
    exit 0
fi

python3 - "$REPO_DIR" "$OLD_VER" "$NEW_VER" <<'PY'
import os
import re
import sys

repo_dir, old_ver, new_ver = sys.argv[1], sys.argv[2], sys.argv[3]

def update_file(rel_path, transform):
    full_path = os.path.join(repo_dir, rel_path)
    if not os.path.isfile(full_path):
        return False
    with open(full_path, "r", encoding="utf-8") as f:
        orig = f.read()
    updated = transform(orig)
    if updated != orig:
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(updated)
    return True

# 1. PKGBUILD: update pkgver and reset pkgrel=1
update_file(
    "PKGBUILD",
    lambda text: re.sub(
        r"^([ \t]*pkgrel=).*$",
        r"\g<1>1",
        re.sub(r"^([ \t]*pkgver=).*$", rf"\g<1>{new_ver}", text, count=1, flags=re.M),
        count=1,
        flags=re.M,
    ),
)

# 2. Makefile: VERSION = X.Y.Z
update_file(
    "Makefile",
    lambda text: re.sub(
        r"^(VERSION[ \t]*=[ \t]*).*$",
        rf"\g<1>{new_ver}",
        text,
        count=1,
        flags=re.M,
    ),
)

# 3. paru-wrapper: echo "paru-wrapper X.Y.Z"
update_file(
    "paru-wrapper",
    lambda text: re.sub(
        r'^([ \t]*echo[ \t]+"paru-wrapper )[0-9]+\.[0-9]+\.[0-9]+(".*)$',
        rf"\g<1>{new_ver}\g<2>",
        text,
        count=1,
        flags=re.M,
    ),
)

# 4. man1/paru-wrapper.1: .TH PARU-WRAPPER 1 "..." "paru-wrapper X.Y.Z" "User Commands"
update_file(
    "man1/paru-wrapper.1",
    lambda text: re.sub(
        r'^(\.TH[ \t]+PARU-WRAPPER[ \t]+1[ \t]+"[^"]*"[ \t]+"paru-wrapper )[0-9]+\.[0-9]+\.[0-9]+(".*)$',
        rf"\g<1>{new_ver}\g<2>",
        text,
        count=1,
        flags=re.M,
    ),
)

# 5. README.md: # paru-wrapper (vX.Y.Z)
update_file(
    "README.md",
    lambda text: re.sub(
        r"^(# paru-wrapper \(v)[0-9]+\.[0-9]+\.[0-9]+(\).*)$",
        rf"\g<1>{new_ver}\g<2>",
        text,
        count=1,
        flags=re.M,
    ),
)
PY

# 6. Update .SRCINFO via makepkg --printsrcinfo if available, else fallback directly
if [[ -f "$REPO_DIR/.SRCINFO" ]]; then
    srcinfo_generated=false
    if command -v makepkg >/dev/null 2>&1 && [[ "${EUID:-$(id -u)}" -ne 0 ]]; then
        if (cd "$REPO_DIR" && makepkg --printsrcinfo > .SRCINFO.tmp 2>/dev/null); then
            mv "$REPO_DIR/.SRCINFO.tmp" "$REPO_DIR/.SRCINFO"
            srcinfo_generated=true
        else
            rm -f "$REPO_DIR/.SRCINFO.tmp"
        fi
    fi

    if [[ "$srcinfo_generated" == false ]]; then
        python3 - "$REPO_DIR/.SRCINFO" "$OLD_VER" "$NEW_VER" <<'PY'
import re
import sys

path, old_ver, new_ver = sys.argv[1], sys.argv[2], sys.argv[3]
with open(path, "r", encoding="utf-8") as f:
    text = f.read()

text = re.sub(r"^([ \t]*pkgver = ).*$", rf"\g<1>{new_ver}", text, count=1, flags=re.M)
text = re.sub(r"^([ \t]*pkgrel = ).*$", r"\g<1>1", text, count=1, flags=re.M)
text = re.sub(
    r"^([ \t]*source = .*)$",
    lambda m: m.group(1)
    .replace(f"-{old_ver}.tar.gz", f"-{new_ver}.tar.gz")
    .replace(f"/v{old_ver}.tar.gz", f"/v{new_ver}.tar.gz"),
    text,
    flags=re.M,
)

with open(path, "w", encoding="utf-8") as f:
    f.write(text)
PY
    fi
fi

echo "Updated version from ${OLD_VER} to ${NEW_VER}."
