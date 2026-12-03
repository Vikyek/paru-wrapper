# Accessibility

`paru-wrapper` is a command-line wrapper around `paru` and `pacman` for Arch
Linux. Because package management happens in terminals, virtual consoles, and
remote SSH sessions, this project aims to keep all wrapper output, flags, and
documentation usable with keyboard-only input, plain-text pipes, screen readers,
and braille displays.

## Priorities

- **Plain-text output and `NO_COLOR` support**: Wrapper status and warning
  messages on `stderr` honor the `NO_COLOR` environment variable and TTY
  detection (`-t 2`), omitting ANSI escape sequences when color is disabled
  or output is redirected.
- **Keyboard-only operation**: All wrapper workflows operate strictly through
  standard CLI flags and terminal prompts without mouse-only interfaces.
- **Readable documentation**: Plain-text documentation is available via
  `--wrapper-help`, `man paru-wrapper`, and `README.md`. Because individual
  guides cover different subsets of flags and settings, consult all three
  references when looking up configuration options (`paru-wrapper` also honors
  `NO_COLOR`).
- **Stream preservation**: Upstream `paru` and `pacman` output streams and
  interactive commands pass through during standard package operations (see
  Known limitations for automated `stdin` paths).

Because `paru-wrapper` is a terminal CLI tool rather than a web or graphical
interface, no formal WCAG or third-party accessibility audit has been
performed.

## Contributor expectations

- Keep CLI messages, warnings, and plugin output clear as plain text without
  relying solely on color or symbols to convey required actions or errors.
- Guard any new ANSI escape sequences behind `NO_COLOR` and TTY checks.
- Keep `--wrapper-help`, `man1/paru-wrapper.1`, and `README.md` synchronized
  whenever flags, environment variables, or plugins change.
- Verify changes with `bash scripts/agent-preflight-check.sh` and `make test`.

## Reporting accessibility issues

To report an accessibility barrier or request help, open an issue on
[GitHub Issues](https://github.com/Vikyek/paru-wrapper/issues) or email
[vika.jedr@gmail.com](mailto:vika.jedr@gmail.com). Always redact secrets,
tokens, and private endpoints before sharing commands or terminal output on any
channel, and never send credentials by email.

Sharing any of the following details helps reproduce the barrier (all fields
are optional, screenshots are never required, and no disability disclosure is
needed):

- The exact command run (for example, `paru -Syu` or
  `paru-wrapper --gittinator`)
- Observed terminal output or prompt behavior
- Terminal emulator, Linux virtual console (TTY), or SSH setup
- Active shell and assistive technology (such as a screen reader or braille
  display)

### Response process

The project maintainer ([Vikyek](https://github.com/Vikyek)) reviews
accessibility reports alongside functional bugs, shares immediate workarounds
such as `NO_COLOR=1` when available, prioritizes fixes that restore plain-text
usability, and invites reporters to verify fixes once merged.

## Ownership and maintenance

Accessibility for `paru-wrapper` is maintained by solo developer
[Vikyek](https://github.com/Vikyek) and reviewed whenever CLI output, flags,
plugin hooks, or documentation change.

## Supported environments

`paru-wrapper` scripts target Arch Linux `bash` environments across standard
terminal emulators, Linux virtual consoles (TTY), and SSH sessions. Support for
`zsh` and `fish` is limited to optional shell completion integration via
`paru-completion-hook`. Standard terminal text streams are compatible with
terminal screen readers and braille displays, though specific assistive
software combinations have not been individually audited.

## Known limitations

- Invoking `paru-wrapper-gittinator` with `--noconfirm`, as well as
  `FORCE_REBUILD` `-git` fallback paths (`_attempt_git_fallback`) and
  `-git` fallback retries during system upgrades or `FORCE_REBUILD=1`
  runs outside direct `-U` / `--upgrade` operations
  (`_process_git_fallbacks_retry`), pipes automatic confirmation (`yes`)
  instead of forwarding caller `stdin`, so interactive prompts are accepted
  automatically in those modes.
- Interactive package menus, PKGBUILD diffs, build logs, and elevation prompts
  are passed directly from upstream `paru`, `pacman`, `makepkg`, and `sudo`, so
  formatting during those phases depends on upstream tools.
- Optional bundled plugins (`default-plugins/*.sh`) invoke external utilities
  such as `snapper`, `anneal`, and `rebuild-check`, whose output format is
  controlled upstream.

## Feedback and improvements

Suggestions to improve this statement or the accessibility of `paru-wrapper`
are welcome via [GitHub Issues](https://github.com/Vikyek/paru-wrapper/issues)
or pull requests. For active accessibility barriers, please use the reporting
process above.
