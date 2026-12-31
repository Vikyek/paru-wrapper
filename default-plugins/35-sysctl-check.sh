#!/bin/bash
# Plugin: Sysctl verification for paru-wrapper
# Re-applies kernel sysctl settings after package transactions to catch
# transient procfs/namespace errors during pacman's 30-systemd-sysctl.hook.

plugin_name="sysctl-check"

plugin_check() {
    [ -x /usr/lib/systemd/systemd-sysctl ]
}

plugin_hook() {
    local hook_event="$1"
    shift

    case "$hook_event" in
        deferred-hooks)
            if plugin_check; then
                if [ "${DRY_RUN:-false}" = true ]; then
                    msg_info "DRY RUN: [sysctl-check] would verify kernel sysctl settings"
                    return 0
                fi
                local sysctl_out
                if [ "$(id -u)" -eq 0 ]; then
                    sysctl_out=$(/usr/lib/systemd/systemd-sysctl 2>&1) || true
                else
                    sysctl_out=$(sudo /usr/lib/systemd/systemd-sysctl 2>&1) || true
                fi
                if [ -n "$sysctl_out" ]; then
                    msg_warn "[sysctl-check] systemd-sysctl reported: $sysctl_out"
                fi
            fi
            ;;
    esac
}
