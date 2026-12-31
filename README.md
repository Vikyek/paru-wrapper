# paru-wrapper (v1.3.1)

[![AUR Package CI/CD](https://github.com/Vikyek/paru-wrapper/actions/workflows/aur-release.yml/badge.svg)](https://github.com/Vikyek/paru-wrapper/actions/workflows/aur-release.yml)
[![CodeQL](https://github.com/Vikyek/paru-wrapper/actions/workflows/codeql.yml/badge.svg)](https://github.com/Vikyek/paru-wrapper/actions/workflows/codeql.yml)
[![AUR version](https://img.shields.io/aur/version/paru-wrapper?color=blue&logo=arch-linux)](https://aur.archlinux.org/packages/paru-wrapper)
[![GitHub release](https://img.shields.io/github/v/release/Vikyek/paru-wrapper?include_prereleases&label=release)](https://github.com/Vikyek/paru-wrapper/releases)
[![License: GPL-3.0](https://img.shields.io/badge/License-GPL_3.0-blue.svg)](LICENSE)
[![Sponsor Vikyek](https://img.shields.io/badge/Sponsor-GitHub-ea4aaa?logo=github-sponsors&logoColor=white)](https://github.com/sponsors/Vikyek)
[![Donate on Liberapay](https://img.shields.io/badge/Donate-Liberapay-f6c915?logo=liberapay&logoColor=black)](https://liberapay.com/Vikyek)

A high-performance, power-user wrapper for `paru` and `pacman` on Arch Linux. Engineered with an event-driven modular plugin hook architecture, automated local custom repository synchronization (`myrepo`), dependency-aware orphan pruning, and seamless system-wide migration to development (`-git`) packages.

> **Selected for inclusion in the XERJ Corpus Hub** for its decoupled, modular plugin hook architecture.

---

## Quickstart

Install `paru-wrapper` using your preferred method:

```bash
# Option 1: Install from AUR (recommended)
paru -S paru-wrapper

# Option 2: Run standalone installer
./install.sh

# Option 3: System build via GNU Make
sudo make install
```

Verify the installation and review wrapper capabilities:

```bash
paru-wrapper --wrapper-help
paru-wrapper --wrapper-version
```

---

## Core Features & Value Proposition

- **Modular Plugin Hook Architecture (XERJ Corpus Selection):** Extensible, event-driven lifecycle hooks execute custom tasks across transaction stages (`pre-transaction`, `post-transaction`, `package-rebuilt`, `deferred-hooks`, `post-transaction-bg`). Eliminates monolithic scripts with isolated subshell execution and prioritized override tiers.
- **Gittinator Engine (`paru --gittinator`):** Scans all explicitly installed, non-VCS packages (`pacman -Qqe`), queries the AUR RPC API in optimized chunks of 50 packages, interactively matches `-git` development counterparts, and triggers a full upgrade with `--devel`.
- **Automated Local AUR Repository Sync (`myrepo`):** Integrates custom local repository management (`update_mkvpkg_aur.py`). Detects when newer upstream AUR versions exist, triggers automated package rebuilds, and prunes superseded non-git packages when `-git` builds take priority.
- **Dependency-Aware Orphan Pruning & Build-Dep Preservation:** Automatically tracks dependencies introduced during builds and safely prunes true orphans without removing shared libraries required by freshly compiled packages, while preserving common toolchains and build-deps (`rustup`, `cmake`, `meson`, `ghc`, etc.) and target `makedepends` by default (override with `--cleanup-builddeps` or `PARU_WRAPPER_CLEANUP_BUILDDEPS=1`).
- **Batched `FORCE_REBUILD` & PID-Locked Hook Masking:** Compiles `FORCE_REBUILD` AUR targets in one pass and installs them in a single batched `pacman -U` call (falling back per-package on error or with `--no-batch`), while protecting temporary `/dev/null` hook masks (`05-snap-pac-pre.hook`, `zz-snap-pac-post.hook`, `zz-snap-pac-postz-grub.hook`, `paru-completion-update.hook`, `rebuild-check.hook`, `list-orphans.hook`, `fnm-update.hook`) with an owner PID file against mid-transaction deletion.
- **Namcap Package-Metadata Preflight:** Runs optional `namcap` before cloned
  AUR builds; reports missing or malformed metadata before compilation. Set
  `PARU_WRAPPER_NAMCAP_MODE=strict` to block builds on any Namcap finding
  (warnings or errors) or non-zero exit status, or `off` to disable it.
- **Resilient AUR Verification, Haskell Preflight & `-git` Fallback:** Retries transient AUR RPC failures without misreporting packages as missing from AUR, respects `SAFE_LOCAL_IDIOM` / `ACCEPT` verdicts in `verify_pkg`, runs `ghc-pkg check --simple-output` diagnostics before Haskell builds, and automatically falls back to non-`-git` release packages on broken `-git` builds (recording state in `~/.local/state/paru-wrapper/git-fallbacks.tsv`, retrying when a newer commit appears, auto-pruning entries during `-Syu` if the fallback release package is no longer installed, auto-clearing entries on explicit `-S <release_pkg>` or `-R* <pkg>`, or manually via `--clear-fallback <pkg>`).
- **Transparent Dual Wrapper & Always-Color Default:** Wraps both `paru` and `pacman` seamlessly. Injects `--color=always` by default when `--color` (or `NO_COLOR`) is not set so piped/scripted output stays colored, while preserving explicit `--color` flags (such as `--color never -Qua` / `--color <opt> -Sua` from `arch-update` / `cachy-update`), passing `-U`/`--upgrade` targets and local package paths (`.pkg.tar.*`) or URLs straight through without AUR RPC lookups, and routing local/query commands (`-Q*`, `-T*`, `-h`, `-V`) directly to `/usr/bin/paru` without clone-cache scans or retry overhead.
- **Resilient Download Recovery:** Automatically detects mid-download network drops and interrupted partial downloads (`.part`), waits with exponential backoff for connectivity recovery, and re-runs `paru`/`makepkg` so `pacman` and `makepkg` (`curl -C -`) resume seamlessly from `.part` files.

---

## Modular Plugin Hook Architecture

The core of `paru-wrapper` is designed around a decoupled, event-driven plugin hook system. Optional system integrations plug in naturally without adding hardcoded bloat to core package management.

### Hook Priority & Discovery

Hooks are executed in order of precedence. Higher-priority tiers shadow lower-priority scripts with identical filenames:

```
1. User Hooks:    ~/.config/paru-wrapper/plugins.d/    (Overrides system & defaults)
2. Host Hooks:    /etc/paru-wrapper/plugins.d/           (Machine-level overrides)
3. Packaged:      /usr/lib/paru-wrapper/plugins.d/       (Standard distribution defaults)
4. Local Dev:     ./default-plugins/                     (Fallback for source checkouts)
```

### Lifecycle Events

| Event | Execution Point | Primary Use Case |
| :--- | :--- | :--- |
| `pre-transaction` | Before package downloads or compilations begin | Creating Btrfs pre-snapshots (`10-snapper.sh`), pulling git updates and rebuilding updated installed projects (`25-projects-pull.sh`) |
| `pre-build` | After AUR metadata lookup, before building AUR targets | Checking installed dependencies of AUR targets for broken libraries via `checkrebuild` (`30-rebuild-check.sh`) |
| `package-rebuilt` | Immediately after an individual package re-indexes | Unmarking completed jobs in package rebuild queues (`20-anneal.sh`) |
| `post-transaction` | Right after package manager transaction finishes | Creating matched Btrfs post-snapshots (`10-snapper.sh`) |
| `deferred-hooks` | Executed after pacman transaction completes | Scanning binaries for broken shared libraries (`30-rebuild-check.sh`) |
| `post-transaction-bg` | Asynchronously spawned in the background | Regenerating shell completion caches (`40-paru-completion.sh`), syncing configuration vaults (`50-vault-sync.sh`) |

### Bundled Plugins Catalog

- **`10-snapper.sh`**: Creates synchronized Btrfs pre/post snapshots via `snapper`.
- **`20-anneal.sh`**: Automatically marks recompiled packages as resolved in the `anneal` rebuild queue.
- **`25-projects-pull.sh`**: Pulls upstream git fast-forwards for clean local package repos in `$PARU_WRAPPER_PROJECTS_DIR` and automatically rebuilds/installs updated packages that are already installed (when `PARU_WRAPPER_AUTO_UPDATE_INSTALLED` is enabled).
- **`30-rebuild-check.sh`**: Checks installed dependencies of AUR build targets with `checkrebuild` during `pre-build`, scans installed packages for broken `.so` shared-library references (`rebuild-check-hook`) after upgrades, and automatically rebuilds flagged packages when `PARU_WRAPPER_AUTO_REBUILD` is enabled.
- **`35-sysctl-check.sh`**: Re-applies kernel sysctl settings via `systemd-sysctl` after package transactions to catch transient procfs/namespace errors.
- **`40-paru-completion.sh`**: Rebuilds cached command completions for Bash, Zsh, and Fish (`paru-completion-hook`).
- **`50-vault-sync.sh`**: Performs background synchronization for private configuration repositories.

### Authoring Custom Plugins

Create an executable shell script in `~/.config/paru-wrapper/plugins.d/` (e.g. `99-notify.sh`):

```bash
#!/usr/bin/env bash
# ~/.config/paru-wrapper/plugins.d/99-notify.sh

plugin_name="desktop-notifier"

plugin_hook() {
    local event="$1"
    shift

    case "$event" in
        pre-transaction)
            notify-send "paru-wrapper" "Package transaction started..."
            ;;
        post-transaction)
            notify-send "paru-wrapper" "Package transaction completed successfully!"
            ;;
    esac
}
```

Hooks execute inside subshells to prevent polluting parent shell environments.

---

## Repository Structure

```
paru-wrapper/
├── paru-wrapper             # Main entry point script for paru operations
├── pacman-wrapper           # Secondary wrapper for direct pacman calls
├── update_mkvpkg_aur.py     # Local AUR repo synchronization engine
├── test_update_mkvpkg_aur.py# Unit test suite for version comparison & repo sync
├── default-plugins/         # Bundled modular plugin hook scripts
│   ├── 10-snapper.sh        # Pre/post transaction Btrfs snapshots
│   ├── 20-anneal.sh         # Automatic rebuild queue unmarking
│   ├── 25-projects-pull.sh  # Pre-transaction upstream git updates
│   ├── 30-rebuild-check.sh  # Pre-build dep & post-upgrade shared library rebuild detector & auto-rebuilder
│   ├── 35-sysctl-check.sh   # Post-upgrade systemd-sysctl verification
│   ├── 40-paru-completion.sh# Post-transaction shell completion cache builder
│   └── 50-vault-sync.sh     # Background configuration synchronization
├── man1/                    # Manual page documentation (man 1 paru-wrapper)
│   └── paru-wrapper.1
├── scripts/                 # Maintenance & CI pre-flight verification scripts
│   ├── agent-preflight-check.sh
│   ├── run-tests.sh         # Unified test runner (--trigger quick|preflight|ci|all)
│   └── fnm-makepkg          # Optional fnm-aware makepkg wrapper (see docs/fnm-integration.md)
├── install.sh               # Standalone shell installer
├── Makefile                 # GNU Make build & installation targets
├── PKGBUILD                 # Arch Linux package build recipe
└── .SRCINFO                 # Generated package metadata
```

---

## Dependencies

### Runtime Dependencies

- `paru` – Upstream AUR helper
- `pacman` – Arch Linux package manager
- `python` – For running `update_mkvpkg_aur.py`
- `curl` – AUR RPC API queries
- `jq` – JSON parsing for API responses
- `bash` – Shell script execution environment
- `git` – Source control management
- `sudo` – Privilege escalation for package operations
- `coreutils` – Essential system utilities

### Optional Plugin Dependencies

- `snapper` – Automatic Btrfs snapshots (`10-snapper.sh`)
- `anneal` – Automatic rebuild queue unmarking (`20-anneal.sh`)
- `rebuild-check` – Broken shared library detection & auto-rebuild (`30-rebuild-check.sh`)
- `sysctl-check` – Post-transaction `systemd-sysctl` verification (`35-sysctl-check.sh`)
- `paru-completion-hook` – Shell tab-completion caching (`40-paru-completion.sh`)

---

## Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `PARU_WRAPPER_REPO` | `""` | Name of the custom local pacman repository database. |
| `PARU_WRAPPER_REPO_DIR` | `""` | Directory containing the custom repository `.db` file. |
| `PARU_WRAPPER_PROJECTS_DIR` | `~/Projects` | Root path to local development project source checkouts. |
| `PARU_WRAPPER_AUTO_UPDATE_INSTALLED` | `1` | Automatically upgrades local custom repository packages when a newer AUR version is found and rebuilds/installs updated installed projects in `$PARU_WRAPPER_PROJECTS_DIR`. Set to `0`/`false` to disable. |
| `PARU_WRAPPER_AUTO_REBUILD` | `1` | Automatically rebuilds packages flagged by `checkrebuild` after `rebuild-check` runs. Set to `0`/`false` to disable. |
| `PARU_WRAPPER_LOW_PRIORITY` | `true` | Runs `paru` and `makepkg` builds with reduced CPU/I/O priority (`systemd-run --user --scope` with `CPUWeight=20`, `IOWeight=20`, `nice -n 15`, `ionice -c 3`, falling back to `nice`/`ionice`). Override per invocation with `--low-priority` or `--no-low-priority`. |
| `PARU_WRAPPER_CLEANUP_BUILDDEPS` | `0` | When `0` (default), orphan cleanup preserves common build-deps/toolchains (such as `rustup`, `cmake`, `meson`, `ninja`, `go`, `ghc`) and `makedepends` of explicit/`FORCE_REBUILD` targets. Set to `1` (or pass `--cleanup-builddeps`) to prune them as orphans. |
| `PARU_WRAPPER_BATCH_INSTALL` | `1` | When `1` (default), `FORCE_REBUILD` AUR builds run `makepkg -Csf --noconfirm` and install all built packages in one batched `pacman -U` transaction (disable with `--no-batch`). |
| `PARU_WRAPPER_NAMCAP_MODE` | `warn` | Cloned PKGBUILD Namcap mode: `warn`, `strict` (blocks on findings), or `off`. Requires `namcap`. |
| `PARU_WRAPPER_PKGSCAN_AUTO_ACCEPT_DANGER` | `0` | When `1`/`true` (or numeric score threshold > 1), auto-accepts non-critical `verify_pkg` warnings; by default (`0`), accepts `CLEAN`, `SAFE_LOCAL_IDIOM`, and `recommended_action: "ACCEPT"` verdicts while blocking `SUSPICIOUS` and `CRITICAL_RISK`. |
| `PARU_WRAPPER_DRY_RUN` | `false` | Simulates actions without making changes to filesystem or databases. |
| `PARU_WRAPPER_NET_RETRY_MAX` | `5` | Maximum automatic resume retries after mid-download network drops or interrupted `.part` transfers. |
| `PARU_WRAPPER_NET_WAIT_TIMEOUT` | `1800` | Maximum seconds to wait for network connectivity recovery before aborting (`0` disables waiting). |
| `PARU_WRAPPER_NET_CHECK_URL` | `https://archlinux.org` | HTTPS endpoint probed when verifying connectivity recovery. |
| `PARU_WRAPPER_BUILD_USER` | *(auto-detected)* | Non-root build user to drop privileges to when invoked as root. |
| `PARU_WRAPPER_SRCDEST` | *(from `makepkg.conf`)* | Override `SRCDEST` path used to verify and recover stale `makepkg` git source clones. |
| `PARU_WRAPPER_FNM_INTEGRATION` | `true` | Virtual fnm `--assume-installed`. |
| `FORCE_REBUILD` | `0` | When set to `1`, forces recompilation of target packages from source. |

---

## Installation & Setup

### 1. Arch User Repository (AUR)

Install via your preferred AUR helper:

```bash
paru -S paru-wrapper
```

### 2. Standalone Installer Script

The bundled `install.sh` builds and validates release archives with checksums:

```bash
./install.sh
```

### 3. GNU Make Target

Install to `/usr/local` (default) or a custom prefix:

```bash
# System install
sudo make install

# User home directory install
make PREFIX=$HOME/.local install
```

### 4. Manual Package Build

Build directly with `makepkg`:

```bash
makepkg -si
```

---

## Usage Examples

### Migrate Installed Packages to `-git` (Gittinator)

Scan installed packages, match them against AUR `-git` counterparts, and upgrade:

```bash
paru --gittinator
```

### Manage Custom Local Repositories

Initialize or connect a custom local repository:

```bash
# Initialize a new custom repository
paru-wrapper --init-repo myrepo /var/cache/pacman/myrepo ~/Projects

# Connect to an existing custom repository
paru-wrapper --connect-repo myrepo /var/cache/pacman/myrepo ~/Projects
```

### Inspect Wrapper Diagnostics

```bash
# Display extended wrapper help and environment flags
paru-wrapper --wrapper-help

# Display wrapper version
paru-wrapper --wrapper-version

# Manually clear a recorded -git fallback entry (accepts either -git or release package name)
paru-wrapper --clear-fallback package-name
```

### Transparent Daily Operations

Standard `paru` and `pacman` subcommands operate normally, triggering plugin hooks transparently:

```bash
# Full system upgrade with local repository synchronization
paru -Syu

# Install or build packages
paru -S package-name

# Interactive search-and-install (defers project updates & LOCALREPO sync until packages are selected)
paru search-term

# Remove packages with dependency-aware orphan pruning (preserving build-deps by default)
paru -R package-name

# Full upgrade including build-dep/toolchain orphan cleanup
paru -Syu --cleanup-builddeps

# Force rebuild without batched pacman -U installation
paru -S --rebuild --no-batch pkg-a pkg-b
```

---

## Support & Sponsorship

`paru-wrapper` is authored and maintained by **[Vikyek](https://github.com/Vikyek)** as an independent open-source project. Everything is 100% open-source, telemetry-free, and public.

<div align="center">

[![Sponsor Vikyek](https://img.shields.io/badge/Sponsor-%E2%9D%A4-ea4aaa?logo=github&style=for-the-badge)](https://github.com/sponsors/Vikyek)
[![Donate on Liberapay](https://img.shields.io/badge/Donate-Liberapay-f6c915?style=for-the-badge&logo=liberapay&logoColor=black)](https://liberapay.com/Vikyek)
[![Sponsor on Polar](https://img.shields.io/badge/Sponsor-Polar-0062FF?style=for-the-badge&logo=polar&logoColor=white)](https://polar.sh/vikyek)
[![Donate with Stripe](https://img.shields.io/badge/Donate-Stripe-635BFF?style=for-the-badge&logo=stripe&logoColor=white)](https://profile.stripe.com/@vikyek)

</div>

> ### 🎯 Active Sponsorship Goal: Monthly Living Essentials
> **Target:** **2,710 PLN / ~$680 USD per month** (`630 PLN / week`) — Rent & Essential Utilities  
> Covering basic living essentials directly unlocks dedicated, sustainable full-time independent open-source engineering across `paru-wrapper` and related Arch Linux tooling.

If `paru-wrapper` accelerates your workflow, secures your system with automatic snapshots, or simplifies local package builds, consider supporting my work:

- **GitHub Sponsors**: [github.com/sponsors/Vikyek](https://github.com/sponsors/Vikyek) *(Monthly tiers and one-time tips)*
- **Liberapay**: [liberapay.com/Vikyek](https://liberapay.com/Vikyek) *(0% platform fee recurrent patronage in EUR/USD/PLN)*
- **Polar**: [polar.sh/vikyek](https://polar.sh/vikyek) *(Developer subscriptions & commercial passes)*
- **Direct Stripe Profile**: [profile.stripe.com/@vikyek](https://profile.stripe.com/@vikyek) *(Direct one-time tips & sponsorship)*

Every contribution—monthly or one-time—directly supports active maintenance, hardware testbeds, and new feature development!

---

## 🌐 Ecosystem

Part of the **[Vikyek](https://github.com/Vikyek)** developer tooling and AI agent middleware ecosystem:

| Project | Description |
|---|---|
| **[toon-mcp](https://github.com/Vikyek/toon-mcp)** | FastMCP server & CLI for token-efficient TOON format serialization |
| **[vorchestrator](https://github.com/Vikyek/vorchestrator)** | Multi-agent orchestration, dynamic tiering & dual-provider quota optimizer |
| **[agy-input-wrap](https://github.com/Vikyek/agy-input-wrap)** | Clean PTY terminal input interceptor & prompt optimizer for AI CLIs |
| **[destructive-action-guard](https://github.com/Vikyek/destructive-action-guard)** | Blast-radius guard & safety interception engine for autonomous agents |
| **[paru-wrapper](https://github.com/Vikyek/paru-wrapper)** | Enhanced Arch Linux pacman/paru wrapper with plugins & hook lifecycle |
| **[vlfstatus](https://github.com/Vikyek/vlfstatus)** | Ultra-lightweight, modular status bar generator for Linux desktops |

---

## Contributing & Testing

Contributions, bug reports, and plugin enhancements are welcome! Please review [CONTRIBUTING.md](CONTRIBUTING.md) for contribution guidelines.

### Running Tests

```bash
# Run the full unified test suite (syntax, shellcheck, unit tests, pre-flight)
bash scripts/run-tests.sh --trigger all

# Run quick checks or unit tests only
bash scripts/run-tests.sh --trigger quick
make test

# Run pre-flight check (also invokes run-tests.sh --trigger preflight)
bash scripts/agent-preflight-check.sh
```

---

## License

This project is licensed under the [GNU General Public License v3.0](LICENSE).
