"""Open the real app, show every page and the tray menu, then quit. Checks a built package:

    QT_QPA_PLATFORM=offscreen pipanel _smoke

Exits non-zero when a page fails to build or Qt reports an error.
"""
import sys
import time


def main() -> int:
    errors = []
    sys.excepthook = lambda tp, val, tb: errors.append(f"{tp.__name__}: {val}")

    from PySide6.QtCore import QTimer

    from pipanel.app import create
    from pipanel.core.php import ssl_context

    # downloads must be able to verify HTTPS: the certificate bundle has to be inside the package
    try:
        import os

        import certifi
        if not os.path.exists(certifi.where()):
            errors.append(f"the certificate bundle of certifi is missing: {certifi.where()}")
    except ImportError:
        errors.append("certifi is not part of this package")
    if ssl_context().cert_store_stats()["x509_ca"] < 1:
        errors.append("no trusted certificates for downloads")

    # Windows: without the helper the administrator step of the setup (DNS for *.test) cannot run
    from pipanel.core import platform
    if platform.is_windows():
        from pipanel.core.privileged import WindowsPrivileged
        helper = WindowsPrivileged(None).helper
        if not helper.exists():
            errors.append(f"the administrator helper is missing: {helper}")

    app, win, tray = create()
    win.resize(1120, 720)
    win.show()
    for i, page in enumerate(win.pages):
        win.show_page(i)
        for _ in range(20):
            win.tasks.wait(20)
            app.processEvents()
            time.sleep(0.005)
        if win.grab().isNull():
            errors.append(f"page {page.title} did not render")
    if tray is not None:
        tray.about_to_show()
    QTimer.singleShot(0, app.quit)
    app.exec()
    print(f"platform={app.platformName()} pages={len(win.pages)} tray={tray is not None} errors={len(errors)}")
    for e in errors:
        print("  " + e)
    return 1 if errors else 0


def safe_main() -> int:
    """main(), with a crash printed instead of lost (packaged apps have no console to show it)."""
    import traceback
    try:
        return main()
    except BaseException:  # noqa: BLE001
        traceback.print_exc()
        sys.stdout.flush()
        return 1


if __name__ == "__main__":
    sys.exit(safe_main())
