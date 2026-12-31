#!/bin/bash
# Plugin: Rebuild-Check integration for paru-wrapper
# Runs deferred rebuild-check analysis after package upgrades.

plugin_name="rebuild-check"

plugin_check() {
    command -v rebuild-check >/dev/null 2>&1
}

_rebuild_check_run_paru_wrapper() {
    local _pw_bin="${BASH_SOURCE[0]%/*}/../paru-wrapper"
    if [ ! -x "$_pw_bin" ]; then
        _pw_bin="$(command -v paru-wrapper 2>/dev/null || echo /usr/bin/paru-wrapper)"
    fi
    REBUILD_CHECK_ACTIVE=1 PARU_WRAPPER_AUTO_REBUILD=0 FORCE_REBUILD=1 \
        "$_pw_bin" -S --noconfirm "$@"
}

_rebuild_check_pre_build() {
    _is_truthy "${PARU_WRAPPER_AUTO_REBUILD:-1}" || return 0
    command -v checkrebuild >/dev/null 2>&1 || return 0
    if [ "${is_anneal:-false}" = true ] || [ "${REBUILD_CHECK_ACTIVE:-0}" = "1" ]; then
        return 0
    fi
    [ "$#" -gt 0 ] || return 0

    if [ "${DRY_RUN:-false}" = true ]; then
        msg_info "DRY RUN: [rebuild-check] would check installed dependencies of AUR build targets with checkrebuild"
        return 0
    fi

    local -A _dep_candidates=()
    local -A _target_set=()
    local _t _tname _d _qi_deps
    for _t in "$@"; do
        _tname="${_t#*/}"
        _target_set["$_tname"]=1
        if [ -n "${_aur_makedepends_cache["$_tname"]:-}" ]; then
            for _d in ${_aur_makedepends_cache["$_tname"]}; do
                _dep_candidates["$_d"]=1
            done
        fi
        _qi_deps=$(LC_ALL=C pacman -Qi "$_tname" 2>/dev/null | awk -F '[ \t]*:[ \t]*' '/^Depends On/{print $2}' || true)
        if [ -n "$_qi_deps" ] && [ "$_qi_deps" != "None" ]; then
            for _d in $_qi_deps; do
                _d="${_d%%[<>=:]*}"
                [ -n "$_d" ] && _dep_candidates["$_d"]=1
            done
        fi
    done

    [ "${#_dep_candidates[@]}" -gt 0 ] || return 0

    local -a _installed_deps=()
    mapfile -t _installed_deps < <(pacman -Qq "${!_dep_candidates[@]}" 2>/dev/null || true)
    [ "${#_installed_deps[@]}" -gt 0 ] || return 0

    local -A _installed_dep_map=()
    for _d in "${_installed_deps[@]}"; do
        [ -z "${_target_set["$_d"]+x}" ] && _installed_dep_map["$_d"]=1
    done

    local -a _broken_deps=()
    local _cb_pkg
    while IFS= read -r _cb_pkg; do
        if [ -n "$_cb_pkg" ] && [ -n "${_installed_dep_map["$_cb_pkg"]+x}" ]; then
            _broken_deps+=("$_cb_pkg")
        fi
    done < <(checkrebuild 2>/dev/null | awk 'NF {print $1}' | sort -u)

    if [ "${#_broken_deps[@]}" -gt 0 ]; then
        msg_info "[rebuild-check] Rebuilding ${#_broken_deps[@]} broken dependency package(s) before AUR build: ${_broken_deps[*]}"
        _rebuild_check_run_paru_wrapper "${_broken_deps[@]}" || \
            msg_warn "[rebuild-check] Pre-build dependency rebuild encountered errors for: ${_broken_deps[*]}"
    fi
}

plugin_hook() {
    local hook_event="$1"
    shift

    case "$hook_event" in
        pre-build)
            _rebuild_check_pre_build "$@"
            ;;
        deferred-hooks)
            if plugin_check; then
                if [ "${is_anneal:-false}" = true ] || [ "${REBUILD_CHECK_ACTIVE:-0}" = "1" ]; then
                    msg_info "[rebuild-check] Skipping deferred check while running inside anneal/rebuild-check."
                    return 0
                fi
                if [ "${DRY_RUN:-false}" = true ]; then
                    msg_info "DRY RUN: [rebuild-check] would analyze packages needing rebuild"
                else
                    msg_info "[rebuild-check] Checking for packages requiring rebuild..."
                    if [ "$(id -u)" -eq 0 ]; then
                        if [ "$#" -gt 0 ]; then
                            printf '%s\n' "$@" | /usr/bin/rebuild-check || true
                        else
                            /usr/bin/rebuild-check || true
                        fi
                    else
                        if [ "$#" -gt 0 ]; then
                            printf '%s\n' "$@" | sudo /usr/bin/rebuild-check || true
                        else
                            sudo /usr/bin/rebuild-check || true
                        fi
                    fi

                    if _is_truthy "${PARU_WRAPPER_AUTO_REBUILD:-1}" && command -v checkrebuild >/dev/null 2>&1; then
                        local -a _rebuild_pkgs=()
                        mapfile -t _rebuild_pkgs < <(checkrebuild 2>/dev/null | awk 'NF {print $1}' | sort -u)
                        if [ "${#_rebuild_pkgs[@]}" -gt 0 ]; then
                            msg_info "[rebuild-check] Auto-rebuilding ${#_rebuild_pkgs[@]} package(s): ${_rebuild_pkgs[*]}"
                            _rebuild_check_run_paru_wrapper "${_rebuild_pkgs[@]}" || \
                                msg_warn "[rebuild-check] Auto-rebuild encountered errors for: ${_rebuild_pkgs[*]}"
                        fi
                    fi
                fi
            fi
            ;;
    esac
}
