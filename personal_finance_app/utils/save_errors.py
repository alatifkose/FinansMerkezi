"""Kayıt hatalarını kullanıcıya ve konsola raporlar."""

import traceback
from typing import Optional

from PyQt5.QtWidgets import QMessageBox, QWidget


def report_save_error(
    parent: Optional[QWidget],
    exc: BaseException,
    title: str = "Kayıt Hatası",
) -> None:
    traceback.print_exc()
    message = f"{type(exc).__name__}: {exc}"
    if parent is not None:
        QMessageBox.critical(parent, title, message)
    else:
        print(f"[{title}] {message}")
