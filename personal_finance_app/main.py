"""Kişisel Finans Merkezi - Ana giriş noktası."""

import os
import sys
import traceback


def _setup_paths() -> None:
    if getattr(sys, "frozen", False):
        os.chdir(os.path.dirname(sys.executable))
    else:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    _setup_paths()

    try:
        from PyQt5.QtWidgets import QApplication, QMessageBox

        from database.db import get_db
        from ui.main_window import MainWindow
        from ui.theme import DARK_STYLESHEET

        get_db().initialize()

        def _global_exception_hook(exctype, value, tb):
            traceback.print_exception(exctype, value, tb)
            try:
                QMessageBox.critical(
                    None,
                    "Beklenmeyen Hata",
                    f"{exctype.__name__}: {value}",
                )
            except Exception:
                pass

        sys.excepthook = _global_exception_hook

        app = QApplication(sys.argv)
        app.setStyle("Fusion")
        app.setStyleSheet(DARK_STYLESHEET)

        window = MainWindow()
        window.show()

        return app.exec_()
    except Exception as exc:
        traceback.print_exc()
        try:
            from PyQt5.QtWidgets import QApplication, QMessageBox

            app = QApplication.instance() or QApplication(sys.argv)
            QMessageBox.critical(
                None,
                "Başlatma Hatası",
                f"Uygulama başlatılamadı:\n\n{exc}",
            )
            app.exec_()
        except Exception:
            pass
        return 1


if __name__ == "__main__":
    sys.exit(main())
