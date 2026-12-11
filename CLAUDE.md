# PIPanel (repository PHP-DevTools)

A desktop app (Python + PySide6) that runs a local PHP development environment without Docker: Nginx, PHP,
MySQL or MariaDB, `*.test` DNS, HTTPS with mkcert, Mailpit, Redis. Like Laravel Herd, for Linux, Windows and macOS.
The author is Pahrul Irfan (lecturer at Unram); he writes to Claude in Indonesian. Code, commits and docs are in
English. Design and decisions: `PLAN.md`. User documentation: `README.md` and `docs/` (GitHub Pages).

## Layout

- `pipanel/core/` logic with no Qt. `controller.py` is the one entry point the UI and the CLI use.
  Per-system code: `php.py` (Linux), `php_win.py`, `php_mac.py`, `stack.py` (Nginx, databases, downloads),
  `privileged.py` (the root helper through pkexec on Linux, an administrator step on Windows and macOS).
- `pipanel/ui/` Qt interface, one module per page in `ui/pages/`.
- `packaging/` the root helper for Linux (`pipanel-helper`), `build-deb.sh`, the PyInstaller spec, the Windows installer.
- `tools/` real end-to-end scripts (`e2e_*.py`), and `clean-test-machine.sh` (Linux: back to a machine without PIPanel).
- `tests/` pytest. `PIPANEL_PLATFORM=linux|windows|macos` forces the platform, so the Windows and macOS code is
  unit-tested on Linux with fakes (see `tests/test_desktop.py`).

## Commands

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[ui,dev]'
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q     # about 430 tests, a few minutes
.venv/bin/python -m pipanel                                  # the app
docker run --rm -v "$PWD:/src" -w /src ubuntu:24.04 packaging/build-deb.sh 0.2.3 dist   # a .deb
```

Data directories: Linux `~/.config/pipanel`, `~/.local/share/pipanel`, `~/.local/state/pipanel`;
Windows `%LOCALAPPDATA%\PIPanel\{config,data,state}`; macOS `~/Library/PIPanel`. `PIPANEL_HOME` overrides them.

## Rules for commits (from the author, they override any default)

- Never mention Claude or Anthropic in a commit message, and add no `Co-Authored-By` line.
- Several small logical commits, not one big one. Style: an imperative first line, then a paragraph that says
  what was wrong and why the change fixes it. Each commit should pass the tests on its own.
- Do not push, tag or publish a release unless the author asked for it in that conversation.
- A tag `v*` builds every package and publishes a GitHub release (`.github/workflows/release.yml`).
  Hand-written notes for a tag go in `.github/release-notes/<tag>.md`; GitHub's change list is added after them.

## Where things stand (11 December 2026)

Version 2.2.5 is being released: the setup shows its steps and download progress (`core/progress.py`), not yet
watched during a real setup. 2.2.4 fixed what the first run on a real Windows 11 computer found: the setup could
not run its administrator step (helper looked up in the wrong folder, path with spaces not quoted), running the
setup again damaged a running Nginx, and `pipanel doctor` crashed with redirected output.

Checked by the author: Linux Mint 22 (clean install of the .deb, setup, a Laravel project) and Windows 11 Pro
(clean install, setup with PHP 8.4 and MariaDB, `*.test` in the browser). macOS is only tested by CI.

## Known problems, not fixed yet

- Windows: PIPanel writes a PowerShell profile although the default execution policy refuses to run it.
- `agent.pid` and the process ids in `status.json` are trusted after a reboot, so a reused id can keep the agent
  from starting, or make it adopt an unrelated process (`agent.py`).
- Config files are written with the system's default encoding (cp1252 on Windows), so a projects folder with
  non-ASCII letters breaks. CI sets `PYTHONUTF8=1`, which hides this.
- The Windows uninstaller leaves the DNS rule for `.test`.
- `ports.owner` only works on Linux (`ss`).
- A connected VPN (Proton VPN) can block port 53, also on loopback; Doctor only says the server is not answering.
- The Visual C++ runtime check is still unseen on a Windows without it.
- On a Windows computer without the right to create symbolic links, nine tests fail with `OSError`, and
  `tests/test_ui.py` hung on the author's computer (cause unknown).

## Pitfalls seen in this repository

- In zsh a glob that matches nothing aborts the whole command (`rm -f dir/pipanel-*` fails): name the files, or
  use `setopt nonomatch`.
- Never `pkill -f pipanel`: it matches the shell that runs the command.
- `tests/test_misc.py::test_downloads_trust_the_system_certificates_and_certifi` needs the `certifi` package
  (a dependency in `pyproject.toml`); it fails in a virtual environment created before it was added.
- Running `build-deb.sh` in Docker leaves a root-owned `build/` folder in the repository: remove it with sudo and
  do not commit it, nor `dist/`.
