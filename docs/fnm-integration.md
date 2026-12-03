# fnm-aware package builds

`fnm-makepkg` is a helper for building a package from a directory containing a
`.node-version` or `.nvmrc` file. It selects that version with `fnm`, installs
it if necessary, and runs `makepkg` under it. `.node-version` takes precedence
when both files are present. Directories with no version file behave like a
normal `makepkg` invocation.

Install `fnm` separately; it is an optional dependency. To use the helper for a
build, invoke it in place of `makepkg` from the package directory:

```sh
cd /path/to/package
fnm-makepkg -sfi --noconfirm
```

The helper does not evaluate version files as shell code. Empty files fail
with an error, and a required version file without `fnm` fails rather than
silently building with a different Node.js version.
