---
name: Bug report
about: Report a bug or unexpected behavior in paru-wrapper
title: ''
labels: ''
assignees: ''
---

**Describe the bug**
A clear and concise description of what went wrong.

**Reproduction steps**
List the exact CLI command and steps to reproduce the issue:

1. Run the failing command (for example, `paru -Syu` or
   `paru-wrapper --gittinator`).
2. Describe any interactive prompts, flags, or configuration used.
3. Describe the observed error or unexpected behavior.

**Expected behavior**
A clear and concise description of what you expected to happen.

**Terminal output**
Paste the command and relevant output below. Redact any secrets, tokens, or
private URLs before submitting:

```text
<command and output>
```

**Environment**
Provide your local Arch Linux and tool details. Redact any secrets or private
endpoints from `PARU_WRAPPER_*` values before submitting:

- Distribution (for example, Arch Linux, EndeavourOS, CachyOS):
- Shell (for example, bash, zsh, fish):
- `paru-wrapper --wrapper-version`:
- `paru --version`:
- `pacman --version`:
- Relevant `PARU_WRAPPER_*` env vars or enabled plugins:

**Additional context**
Add any other context, PKGBUILD details, or log files about the problem here.
