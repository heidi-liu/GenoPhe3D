"""Offline documentation in an embedded browser."""

from pathlib import Path

from PySide6.QtCore import Qt, QUrl, QUrlQuery
from PySide6.QtGui import QDesktopServices
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QWidget

from ...core import runtime
from ...i18n import current_language, tr
from ..components import hbox, secondary_button, vbox


class LocalDocumentation(QWebEnginePage):
    def __init__(self, root: Path, parent: QWidget) -> None:
        super().__init__(parent)
        self.root = root.resolve()
        self.newWindowRequested.connect(self._open_new_window)

    def _is_local_document(self, url: QUrl) -> bool:
        return url.isLocalFile() and Path(url.toLocalFile()).resolve().is_relative_to(self.root)

    def acceptNavigationRequest(self, url, navigation_type, is_main_frame):  # noqa: N802
        if self._is_local_document(url):
            return True
        if is_main_frame and navigation_type == self.NavigationType.NavigationTypeLinkClicked:
            self._open_external(url)
        return False

    def _open_new_window(self, request) -> None:
        url = request.requestedUrl()
        if self._is_local_document(url):
            request.openIn(self)
        elif request.isUserInitiated():
            self._open_external(url)

    @staticmethod
    def _open_external(url: QUrl) -> None:
        if url.scheme() == "https":
            QDesktopServices.openUrl(url)


class DocumentationPage(QWidget):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setObjectName("Page")
        self._home = QUrl.fromLocalFile(str(runtime.bundle_dir() / "docs" / "index.html"))
        query = QUrlQuery()
        query.addQueryItem("lang", current_language())
        self._home.setQuery(query)
        self._layout = vbox(self)
        self.toolbar: QWidget | None = None
        self.view = None

    def _sync_toolbar_geometry(self) -> None:
        if self.toolbar is None:
            return
        toolbar_h = max(self.toolbar.sizeHint().height(), 46)
        self.toolbar.setGeometry(0, 0, max(0, self.width()), toolbar_h)
        self.toolbar.raise_()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._sync_toolbar_geometry()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._sync_toolbar_geometry()

    def activate(self) -> None:
        if self.view is not None:
            return
        self.view = QWebEngineView(self)
        self.view.setAccessibleName(tr("软件文档"))
        self.view.setPage(LocalDocumentation(runtime.bundle_dir() / "docs", self.view))
        self.view.renderProcessTerminated.connect(self._on_render_process_terminated)
        self.view.loadFinished.connect(self._on_load_finished)
        self._layout.addWidget(self.view, 1)

        toolbar = QWidget(self)
        toolbar.setObjectName("DocumentationToolbar")
        toolbar.setAttribute(Qt.WA_StyledBackground, True)
        controls = hbox(toolbar, margins=(14, 7, 14, 7), spacing=8)
        back = secondary_button("后退", "arrow-left")
        forward = secondary_button("前进", "arrow-right")
        home = secondary_button("文档首页", "book-open")
        for button in (back, forward, home):
            controls.addWidget(button)
        controls.addStretch(1)
        self.toolbar = toolbar

        back.clicked.connect(self.view.back)
        forward.clicked.connect(self.view.forward)
        home.clicked.connect(lambda: self.view.setUrl(self._home))
        back.setEnabled(False)
        forward.setEnabled(False)
        self.view.urlChanged.connect(lambda: back.setEnabled(self.view.history().canGoBack()))
        self.view.urlChanged.connect(lambda: forward.setEnabled(self.view.history().canGoForward()))
        self._sync_toolbar_geometry()
        self.view.setUrl(self._home)

    def _on_load_finished(self, ok: bool) -> None:
        if not ok:
            self._show_error(tr("文档页面加载失败，请检查程序安装文件是否完整。"))
            return
        if self.view is None or self.toolbar is None:
            return
        toolbar_h = max(self.toolbar.height(), self.toolbar.sizeHint().height(), 46)
        self.view.page().runJavaScript(
            f"""
            (function() {{
                var id = 'genophe3d-desktop-toolbar-offset';
                var el = document.getElementById(id);
                if (!el) {{
                    el = document.createElement('style');
                    el.id = id;
                    document.head.appendChild(el);
                }}
                var hasHero = !!document.querySelector('.hero');
                el.textContent = hasHero
                    ? ('.site-header {{ position: absolute !important; top: {toolbar_h}px !important; }} '
                       + '.hero {{ padding-top: calc(var(--header-h) + {toolbar_h}px + 32px) !important; }}')
                    : ('body {{ padding-top: {toolbar_h}px !important; }} '
                       + '.site-header {{ position: relative !important; top: 0 !important; }}');
            }})();
            """
        )

    def _on_render_process_terminated(self, status, exit_code: int) -> None:
        self._show_error(
            tr("文档渲染进程异常退出（状态 {status}，代码 {code}）。")
            .format(status=status, code=exit_code)
        )

    def _show_error(self, message: str) -> None:
        if self.view is None:
            return
        self.view.setHtml(
            "<!doctype html><html><meta charset='utf-8'><body "
            "style='font:16px sans-serif;color:#435466;background:#f2f6fa;padding:32px'>"
            f"<h2>{message}</h2></body></html>"
        )
