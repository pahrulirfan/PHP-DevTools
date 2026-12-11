"""Steps and download progress of long jobs."""
import http.server
import threading

import pytest

from pipanel.core import progress
from pipanel.core.runner import Result

MB = 1024 * 1024


def test_download_reports_and_estimates_the_time_left():
    clock, seen = [0.0], []
    with progress.listen(seen.append, clock=lambda: clock[0]):
        progress.plan(2)
        progress.step("Downloading MariaDB")
        progress.download(0, 100 * MB)
        clock[0] = 0.1
        progress.download(1 * MB, 100 * MB)    # too soon after the last report
        clock[0] = 10.0
        progress.download(20 * MB, 100 * MB)   # 2 MB/s: 80 MB take 40 s
        progress.working("Unpacking")
        progress.step("Starting")
    assert [(p.step, p.done // MB) for p in seen] == [(1, 0), (1, 0), (1, 20), (1, 0), (2, 0)]
    assert seen[2].seconds_left == pytest.approx(40) and seen[2].steps == 2
    assert seen[3].detail == "Unpacking" and not seen[3].size and seen[3].title == "Downloading MariaDB"


def test_nobody_listening_costs_nothing():
    progress.plan(3), progress.step("x"), progress.download(1, 2), progress.working("y")


def test_http_fetch_reports_how_far_it_is():
    from pipanel.core.php import http_fetch
    payload = b"x" * (3 * MB)

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    seen = []
    try:
        with progress.listen(seen.append):
            assert http_fetch(f"http://127.0.0.1:{server.server_port}/f") == payload
    finally:
        server.shutdown()
    assert seen[-1].done == seen[-1].size == len(payload)


@pytest.mark.parametrize("system", ["windows", "macos", "linux"])
def test_setup_counts_its_steps(monkeypatch, paths, tmp_path, system):
    """"Step x of y" must end at y of y, with the database and without."""
    monkeypatch.setenv("PIPANEL_PLATFORM", system)
    from pipanel.core import php_win
    from pipanel.core.controller import Controller
    from tests.conftest import FakeRunner

    for database in (None, "mariadb"):
        ctl = Controller(paths, FakeRunner(), home=tmp_path / "home", fetch=lambda u: b"")
        ok = lambda *a, **k: Result(0)   # noqa: E731
        monkeypatch.setattr(php_win, "missing_vc_runtime", lambda: [])
        for obj, names in ((ctl.priv, ("setup", "setup_dns", "trust_ca", "install_database")),
                           (ctl.certs, ("install_ca_user",)), (ctl.stack, ("install_base", "install_database")),
                           (ctl, ("start_all", "start_service", "_get_php"))):
            for name in names:
                monkeypatch.setattr(obj, name, ok, raising=False)
        monkeypatch.setattr(ctl, "_make_mysql", lambda engine: type("DB", (), dict(
            mysqld=str(tmp_path / "none"), label="MariaDB", initialized=lambda self: True,
            write_config=lambda self: False, unit_spec=lambda self: {}, wait_ready=lambda self: False))())
        ctl.mysql = ctl._make_mysql(ctl.cfg.db_engine)
        (tmp_path / "rootCA.pem").write_text("")
        monkeypatch.setattr(ctl.certs, "caroot", lambda: tmp_path)
        monkeypatch.setattr(ctl.certs, "mark_trusted", lambda: None)
        monkeypatch.setattr(ctl.php, "installed", lambda: [])
        monkeypatch.setattr(ctl.php, "ensure_conf_d", lambda *a: None, raising=False)
        for obj, name in ((ctl.php, "write_cli_wrapper"), (ctl.php, "install_composer"), (ctl.shell, "install"),
                          (ctl, "apply"), (ctl, "_write_db_tools"), (ctl.services, "write_extra_unit")):
            monkeypatch.setattr(obj, name, lambda *a, **k: None)
        ctl.cfg.db_engine = "mysql"   # choosing MariaDB switches the engine, which needs no step of its own
        monkeypatch.setattr(ctl.services, "status", lambda names: {})
        seen = []
        with progress.listen(seen.append):
            ctl.setup(None, database)
        steps = [p.step for p in seen]
        assert steps == list(range(1, seen[-1].steps + 1)), [p.title for p in seen]
        if database:
            assert seen[-1].title == "Starting MariaDB"
