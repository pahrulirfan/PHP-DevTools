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

## Where things stand (10 December 2026)

Version 1.2.3 is being released. Added in this round (all in `git log`):

- The first-time setup asks for the PHP version (8.1 to 8.5) and MySQL, MariaDB or no database
  (`Controller.setup(php, database)`, dialog in `ui/main_window.py`).
- The Sites page rescans a new folder until its type is known (`git clone` fills it for several seconds).
- The Windows setup stops early when the Visual C++ runtime is missing (`php_win.missing_vc_runtime`).
- The end-to-end CI job for Windows and macOS also runs with PHP 8.5 and MariaDB chosen in the setup.

Checked for real by the author on Linux Mint 22 (clean install of the .deb, setup, a Laravel project).
Windows and macOS are only tested by CI so far (unit tests plus `tools/e2e_desktop.py` on GitHub's runners).

## Continuing on a real Windows computer

The author planned to test on Windows next. What is still unproven there, in order of risk:

1. **Visual C++ runtime on a clean Windows.** CI runners already have it, so the new check can only be seen on a
   machine without it. Look for the step "Visual C++ runtime" in the setup result and in Doctor.
2. **The whole first-time setup on real hardware**: the UAC prompt for the DNS step, Windows Defender and
   SmartScreen on the downloaded binaries, the firewall prompt for nginx and php-cgi, `*.test` in the browser.
3. **Large database downloads** (MariaDB about 100 MB, MySQL about 250 MB) inside the setup: progress and dropped
   connections. The MySQL download page is scraped (`stack.py`, `install_database`) and has broken before.
4. The installer (`PIPanel-<version>-windows-x64-setup.exe`) and the portable zip from the GitHub release.

When something fails, the step list of the setup shows the error text; the service logs are under
`%LOCALAPPDATA%\PIPanel\state\logs`. Fix it in a unit test first (`tests/test_desktop.py` has Windows fixtures),
then confirm with the real run.

## Pitfalls seen in this repository

- In zsh a glob that matches nothing aborts the whole command (`rm -f dir/pipanel-*` fails): name the files, or
  use `setopt nonomatch`.
- Never `pkill -f pipanel`: it matches the shell that runs the command.
- `tests/test_misc.py::test_downloads_trust_the_system_certificates_and_certifi` needs the `certifi` package
  (a dependency in `pyproject.toml`); it fails in a virtual environment created before it was added.
- Running `build-deb.sh` in Docker leaves a root-owned `build/` folder in the repository: remove it with sudo and
  do not commit it, nor `dist/`.
