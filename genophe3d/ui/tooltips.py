"""Disable Qt hover tooltip popups application-wide."""

from __future__ import annotations

from PySide6.QtWidgets import QApplication, QToolTip


def disable_tooltips(app: QApplication) -> None:  # noqa: ARG001
    """Hide any active tooltip; wake-up delay suppression lives in DesktopStyle.

    Installing a Python QObject eventFilter directly on QApplication causes
    PySide6 to wrap internal C++ QWebEngineView objects via getWrapperForQObject,
    triggering recursive dynamic-property events and a SIGSEGV in PySide::typeName.
    """
    QToolTip.hideText()
