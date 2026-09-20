"""首页：项目管理。

软件启动后直接进入这里，**不再弹对话框**：没有项目时四步的输入输出都是空的，
新建或打开项目之后才会自动填好——输出落到项目文件夹里，模型、色卡、参考数据
等内置数据指向安装目录下的数据文件夹。
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QGridLayout,
    QLabel,
    QLineEdit,
    QWidget,
)

from ...core import datastore, runtime
from ...core.utils import human_size, reveal_in_file_manager
from ...i18n import tr
from ..components import (
    Banner,
    Card,
    ghost_button,
    hbox,
    primary_button,
    secondary_button,
    vbox,
)
from ..data_card import DataCard
from ..icons import pixmap
from ..theme import COLORS
from .base import BasePage

#: 项目名里不允许出现的字符（Windows / macOS / Linux 通吃）
INVALID_NAME_CHARS = r'[\\/:*?"<>|]'


def recommended_root() -> Path:
    """推荐的项目保存位置：用户主目录下的 ``GenoPhe3D``。"""
    override = runtime.workspace_override()
    if override:
        return override
    return Path.home() / "GenoPhe3D"


def recommended_name() -> str:
    """推荐的项目名称（英文 + 日期，避免中文路径带来的跨平台麻烦）。"""
    return f"MTRN-Project-{date.today():%Y%m%d}"


def is_ascii_name(name: str) -> bool:
    try:
        name.encode("ascii")
        return True
    except UnicodeEncodeError:
        return False


def clear_layout(layout) -> None:
    """清空布局里的所有控件（重建卡片内容时使用）。"""
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        child = item.layout()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
        elif child is not None:
            clear_layout(child)


def labeled_row(parent: QWidget, icon_name: str, text: str, widget: QWidget,
                width: int = 150) -> QWidget:
    """统一的「图标 + 标签 + 控件」行。"""
    row = QWidget(parent)
    layout = hbox(row, spacing=12)
    icon_label = QLabel(row)
    icon_label.setFixedSize(16, 16)
    icon_label.setAlignment(Qt.AlignCenter)
    icon_label.setPixmap(pixmap(icon_name, 16, COLORS.text_faint))
    name_label = QLabel(tr(text))
    name_label.setObjectName("FieldLabel")
    name_label.setFixedWidth(width)
    layout.addWidget(icon_label)
    layout.addWidget(name_label)
    layout.addWidget(widget, 1)
    return row


class HomePage(BasePage):
    """项目管理：当前项目 / 新建项目 / 最近项目 / 数据与卸载。"""

    step = 0
    icon_name = "folder-pen"

    def __init__(self, window) -> None:
        super().__init__(window)
        self.title_label.setText(tr("项目管理"))
        self.subtitle_label.setVisible(False)
        self.header_status.set_state("idle", tr("尚未创建项目"))
        self._build_current_card()
        self._build_create_card()
        self._build_recent_card()
        self.add_card(DataCard(self.window_ref, self))
        self.refresh()

    # ------------------------------------------------------------------
    # 当前项目
    # ------------------------------------------------------------------
    def _build_current_card(self) -> None:
        card = Card("当前项目", "四步分析的所有结果都保存在项目文件夹里", self, icon="folder-check")
        self.current_card = card
        self.current_body = QWidget(card)
        self.current_layout = vbox(self.current_body, spacing=10)
        card.add_widget(self.current_body)
        self.add_card(card)

    def _fill_current_card(self) -> None:
        clear_layout(self.current_layout)
        settings = self.window_ref.settings
        root = self.window_ref.project_root()
        if not settings.project_name:
            hint = QLabel(
                tr("还没有项目。请在下面「新建项目」里填写项目名称与保存位置，"
                   "创建后四个步骤的输入与输出会自动填好。")
            )
            hint.setObjectName("HintText")
            hint.setWordWrap(True)
            self.current_layout.addWidget(hint)
            return

        grid = QWidget(self.current_body)
        grid_layout = QGridLayout(grid)
        grid_layout.setContentsMargins(0, 0, 0, 0)
        grid_layout.setHorizontalSpacing(14)
        grid_layout.setVerticalSpacing(6)
        for index, (name, value) in enumerate(
            (
                ("项目名称", settings.project_name),
                ("项目位置", str(root)),
                ("创建时间", settings.project_created_at or "—"),
                ("示例照片", str(datastore.demo_images_dir())
                 if datastore.demo_images_dir().is_dir() else tr("尚未安装")),
            )
        ):
            label = QLabel(tr(name))
            label.setObjectName("FieldLabel")
            label.setFixedWidth(150)
            value_label = QLabel(value)
            value_label.setObjectName("HintText")
            value_label.setWordWrap(True)
            value_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            grid_layout.addWidget(label, index, 0)
            grid_layout.addWidget(value_label, index, 1)
        grid_layout.setColumnStretch(1, 1)
        self.current_layout.addWidget(grid)

        buttons = QWidget(self.current_body)
        buttons_layout = hbox(buttons, spacing=10)
        start = primary_button("进入第一步分析", "arrow-right")
        start.clicked.connect(lambda: self.window_ref.go_to_step(1))
        open_folder = secondary_button("打开项目文件夹", "folder-open")
        open_folder.clicked.connect(lambda: reveal_in_file_manager(str(root)))
        close = ghost_button("关闭项目", "x")
        close.setToolTip(tr("只清空界面上的路径，不会删除项目文件"))
        close.clicked.connect(self._close_project)
        buttons_layout.addWidget(start)
        buttons_layout.addWidget(open_folder)
        buttons_layout.addWidget(close)
        buttons_layout.addStretch(1)
        self.current_layout.addWidget(buttons)

        if root.exists():
            size = _folder_size(root)
            note = QLabel(tr("项目文件夹已存在 · {size}").format(size=human_size(size)))
        else:
            note = QLabel(tr("项目文件夹尚未创建（第一次运行分析时会自动建立）"))
        note.setObjectName("FaintText")
        self.current_layout.addWidget(note)

    def _close_project(self) -> None:
        if self.window_ref.job_running():
            self.show_message("任务运行中", "请等待当前任务结束或先取消任务。", "warn")
            return
        self.window_ref.close_project()

    # ------------------------------------------------------------------
    # 新建项目
    # ------------------------------------------------------------------
    def _build_create_card(self) -> None:
        card = Card("新建项目", "填写项目名称并选择保存位置；如果文件夹已存在则直接打开它", self,
                    icon="folder-pen")
        self.create_card = card

        self.name_edit = QLineEdit(card)
        self.name_edit.setPlaceholderText(tr("例如 MTRN-Project-20260920"))
        self.name_edit.setText(recommended_name())
        self.name_edit.textChanged.connect(self._update_preview)
        card.add_widget(labeled_row(card, "folder-pen", "项目名称", self.name_edit))

        location_widget = QWidget(card)
        location_layout = hbox(location_widget, spacing=8)
        self.location_edit = QLineEdit(location_widget)
        self.location_edit.setPlaceholderText(str(recommended_root()))
        self.location_edit.setText(str(recommended_root()))
        self.location_edit.textChanged.connect(self._update_preview)
        browse = secondary_button("选择", "folder-open")
        browse.clicked.connect(self._choose_location)
        self.reset_location = ghost_button("恢复默认位置", "refresh-ccw")
        self.reset_location.setToolTip(str(recommended_root()))
        self.reset_location.clicked.connect(
            lambda: self.location_edit.setText(str(recommended_root()))
        )
        location_layout.addWidget(self.location_edit, 1)
        location_layout.addWidget(browse)
        location_layout.addWidget(self.reset_location)
        card.add_widget(labeled_row(card, "folder-tree", "保存位置", location_widget))

        self.preview_value = QLabel("—")
        self.preview_value.setObjectName("HintText")
        self.preview_value.setWordWrap(True)
        self.preview_value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        card.add_widget(labeled_row(card, "folder-check", "项目文件夹", self.preview_value))

        self.banner = Banner("", "info", card)
        self.banner.setVisible(False)
        card.add_widget(self.banner)

        buttons = QWidget(card)
        buttons_layout = hbox(buttons, spacing=10)
        self.create_button = primary_button("创建项目并开始分析", "arrow-right")
        self.create_button.clicked.connect(self._create_project)
        buttons_layout.addWidget(self.create_button)
        buttons_layout.addStretch(1)
        card.add_widget(buttons)

        hint = QLabel(
            tr("提示：项目名称推荐使用英文、数字与连字符（跨系统路径兼容更好）。"
               "创建后第 1 步的输出、后三步的结果目录，以及模型、色卡等内置数据都会自动填好。")
        )
        hint.setObjectName("FaintText")
        hint.setWordWrap(True)
        card.add_widget(hint)
        self.add_card(card)

    def _choose_location(self) -> None:
        start = self.location_edit.text().strip() or str(recommended_root())
        chosen = QFileDialog.getExistingDirectory(self, tr("选择项目保存位置"), start)
        if chosen:
            self.location_edit.setText(chosen)

    def _project_dir(self) -> Path:
        return Path(self.location_edit.text().strip()).expanduser() / self.name_edit.text().strip()

    def _update_preview(self) -> None:
        name = self.name_edit.text().strip()
        location = self.location_edit.text().strip()
        problem = ""
        if not name:
            problem = tr("请填写项目名称。")
        elif re.search(INVALID_NAME_CHARS, name):
            problem = tr(r"项目名称不能包含 \ / : * ? \" < > | 这些字符。")
        elif not location:
            problem = tr("请选择保存位置。")

        target = self._project_dir() if name and location else None
        self.preview_value.setText(str(target) if target else "—")
        self.reset_location.setVisible(location != str(recommended_root()))

        exists = bool(target and target.exists())
        if problem:
            self.banner.set_state("error", problem)
        elif exists:
            self.banner.set_state(
                "warn", tr("该文件夹已存在，将直接打开这个已有项目（不会删除里面的文件）。")
            )
        elif name and not is_ascii_name(name):
            self.banner.set_state(
                "info", tr("项目名称含非英文字符：可以继续，但推荐使用英文名称。")
            )
        else:
            self.banner.setVisible(False)
        self.create_button.setEnabled(not problem)
        self.create_button.setText(tr("打开项目") if exists else tr("创建项目并开始分析"))

    def _create_project(self) -> None:
        name = self.name_edit.text().strip()
        location = self.location_edit.text().strip()
        if not name or not location:
            self._update_preview()
            return
        try:
            root = Path(location).expanduser() / name
            root.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            self.banner.set_state("error", tr("无法创建项目文件夹：{error}").format(error=exc))
            return
        if not root.is_dir():
            self.banner.set_state(
                "error", tr("项目文件夹不可用：{path}").format(path=root)
            )
            return

        ok, message = self.window_ref.apply_project(name, location)
        if not ok:
            self.banner.set_state("error", message)
            return
        self.banner.setVisible(False)

    # ------------------------------------------------------------------
    # 最近项目
    # ------------------------------------------------------------------
    def _build_recent_card(self) -> None:
        card = Card("最近项目", "打开过的项目会记在这里，点一下即可继续", self, icon="history")
        self.recent_card = card
        self.recent_body = QWidget(card)
        self.recent_layout = vbox(self.recent_body, spacing=8)
        card.add_widget(self.recent_body)
        self.add_card(card)

    def _fill_recent_card(self) -> None:
        clear_layout(self.recent_layout)
        entries = [item for item in self.window_ref.settings.recent_projects
                   if item.get("path")]
        if not entries:
            hint = QLabel(tr("还没有打开过项目。"))
            hint.setObjectName("HintText")
            self.recent_layout.addWidget(hint)
            return

        for entry in entries:
            row = QWidget(self.recent_body)
            layout = hbox(row, spacing=10)
            icon_label = QLabel(row)
            icon_label.setFixedSize(16, 16)
            icon_label.setAlignment(Qt.AlignCenter)
            icon_label.setPixmap(pixmap("folder", 16, COLORS.text_faint))

            block = QWidget(row)
            block_layout = vbox(block, spacing=0)
            title = QLabel(str(entry.get("name", "")))
            title.setObjectName("FieldLabel")
            path_label = QLabel(str(entry.get("path", "")))
            path_label.setObjectName("FaintText")
            path_label.setWordWrap(True)
            path_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            block_layout.addWidget(title)
            block_layout.addWidget(path_label)

            missing = not Path(str(entry.get("path", ""))).exists()
            state = QLabel(tr("文件夹不存在") if missing else str(entry.get("opened_at", "")))
            state.setObjectName("FaintText")
            state.setMinimumWidth(150)

            open_button = secondary_button("打开", "folder-open")
            open_button.setEnabled(not missing)
            open_button.clicked.connect(lambda _=False, item=dict(entry): self._open_recent(item))
            reveal_button = ghost_button("定位", "share-2")
            reveal_button.setEnabled(not missing)
            reveal_button.clicked.connect(
                lambda _=False, item=dict(entry): reveal_in_file_manager(str(item.get("path", "")))
            )
            forget_button = ghost_button("移除", "x")
            forget_button.setToolTip(tr("只从列表里移除，不删除磁盘上的项目文件"))
            forget_button.clicked.connect(
                lambda _=False, item=dict(entry): self._forget_recent(item)
            )

            layout.addWidget(icon_label)
            layout.addWidget(block, 1)
            layout.addWidget(state)
            layout.addWidget(open_button)
            layout.addWidget(reveal_button)
            layout.addWidget(forget_button)
            self.recent_layout.addWidget(row)

    def _open_recent(self, entry: dict) -> None:
        name = str(entry.get("name", ""))
        location = str(entry.get("location", ""))
        if not location:
            location = str(Path(str(entry.get("path", ""))).parent)
        ok, message = self.window_ref.apply_project(name, location)
        if not ok:
            self.banner.set_state("error", message)

    def _forget_recent(self, entry: dict) -> None:
        self.window_ref.settings.forget_project(str(entry.get("path", "")))
        self.window_ref.save_settings()
        self.refresh()

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        """按当前设置重建首页内容（主窗口在项目变化后调用）。"""
        self._fill_current_card()
        self._fill_recent_card()
        has_project = bool(self.window_ref.settings.project_name)
        self.header_status.set_state("ok" if has_project else "idle",
                                     tr("项目已就绪") if has_project else tr("尚未创建项目"))
        if has_project:
            self.name_edit.setText(self.window_ref.settings.project_name)
            self.location_edit.setText(self.window_ref.settings.project_location)
        else:
            self.name_edit.setText(recommended_name())
            self.location_edit.setText(str(recommended_root()))
        self._update_preview()

    def activate(self) -> None:
        self.refresh()


def _folder_size(root: Path) -> int:
    """项目文件夹占用（为避免大项目拖慢首页，最多统计 20000 个文件）。"""
    total = 0
    seen = 0
    for item in root.rglob("*"):
        seen += 1
        if seen > 20_000:
            break
        try:
            if item.is_file():
                total += item.stat().st_size
        except OSError:
            continue
    return total
