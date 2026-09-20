"""「数据与卸载」卡片：内置数据与示例数据的位置、恢复与清理。

首页与「设置与环境检测」共用同一张卡片，保证两处的说明与行为一致。
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QMessageBox, QWidget

from ..core import datastore
from ..core.utils import human_size, reveal_in_file_manager
from ..i18n import tr
from .components import Banner, Card, ghost_button, hbox, secondary_button
from .icons import pixmap
from .theme import COLORS


class DataCard(Card):
    """内置数据 / 示例数据管理。"""

    def __init__(self, window, parent: QWidget | None = None, title: str = "数据与卸载",
                 subtitle: str = "内置数据与示例数据都放在安装目录里的数据文件夹中，可直接修改或删除") -> None:
        super().__init__(title, subtitle, parent, icon="package")
        self.window_ref = window

        self.banner = Banner("", "info", self)

        self.rows: dict[str, QLabel] = {}
        for key, label_text in (
            ("install", "安装目录"),
            ("data", "数据目录"),
            ("builtin", "内置数据"),
            ("demo", "示例数据"),
            ("config", "配置文件"),
        ):
            row = QWidget(self)
            layout = hbox(row, spacing=12)
            icon_label = QLabel(row)
            icon_label.setFixedSize(16, 16)
            icon_label.setAlignment(Qt.AlignCenter)
            icon_label.setPixmap(pixmap("folder-tree", 16, COLORS.text_faint))
            name_label = QLabel(tr(label_text))
            name_label.setObjectName("FieldLabel")
            name_label.setFixedWidth(150)
            value = QLabel("—")
            value.setObjectName("HintText")
            value.setWordWrap(True)
            value.setTextInteractionFlags(Qt.TextSelectableByMouse)
            layout.addWidget(icon_label)
            layout.addWidget(name_label)
            layout.addWidget(value, 1)
            if key in {"data", "builtin", "demo"}:
                opener = ghost_button("在文件夹中显示", "folder-open")
                opener.clicked.connect(lambda _=False, k=key: self._reveal(k))
                layout.addWidget(opener)
            self.add_widget(row)
            self.rows[key] = value

        buttons = QWidget(self)
        buttons_layout = hbox(buttons, spacing=10)
        self.restore_button = secondary_button("恢复内置数据", "refresh-ccw")
        self.restore_button.setToolTip(
            tr("把内置数据与示例数据还原成软件自带的内容（会覆盖对数据目录的修改）")
        )
        self.restore_button.clicked.connect(self._restore)
        self.remove_button = secondary_button("删除数据目录", "eraser")
        self.remove_button.setToolTip(tr("删除整个数据目录；下次启动时会按需重新安装内置数据"))
        self.remove_button.clicked.connect(self._remove)
        buttons_layout.addWidget(self.restore_button)
        buttons_layout.addWidget(self.remove_button)
        buttons_layout.addStretch(1)
        self.add_widget(buttons)

        hint = QLabel("")
        hint.setObjectName("FaintText")
        hint.setWordWrap(True)
        hint.setText(
            tr("删除「{install}」与「{data}」即可完全卸载；项目文件夹需要自己按需删除。").format(
                install=datastore.install_dir(), data=datastore.data_root()
            )
        )
        self.add_widget(hint)

        self.refresh()

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        root = datastore.data_root()
        self.rows["install"].setText(str(datastore.install_dir()))
        self.rows["data"].setText(f"{root} · {human_size(datastore.data_size())}")
        builtin = datastore.builtin_dir()
        demo = datastore.demo_images_dir()
        self.rows["builtin"].setText(
            f"{builtin} · " + tr("{count} 项内置数据").format(count=len(datastore.installed_keys()))
        )
        self.rows["demo"].setText(
            f"{demo} · "
            + (tr("{count} 张示例照片").format(count=_count_png(demo))
               if demo.is_dir() else tr("尚未安装"))
        )
        self.rows["config"].setText(str(self.window_ref.settings.config_path))

    def _reveal(self, key: str) -> None:
        targets = {
            "data": datastore.data_root(),
            "builtin": datastore.builtin_dir(),
            "demo": datastore.demo_images_dir(),
        }
        target = targets.get(key)
        if target is None:
            return
        target.mkdir(parents=True, exist_ok=True)
        reveal_in_file_manager(str(target))

    def _restore(self) -> None:
        confirm = QMessageBox.question(
            self.window_ref,
            tr("恢复内置数据"),
            tr("将用软件自带的内容覆盖数据目录里的同名文件（自己替换过的模型或色卡会被覆盖）。\n"
               "项目文件夹与其中的结果不受影响。确定继续吗？"),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if confirm != QMessageBox.Yes:
            return
        report = datastore.restore_data()
        self.refresh()
        if report.errors:
            self.banner.set_state("error", tr("恢复失败：{detail}").format(detail=report.summary()))
        else:
            self.banner.set_state(
                "ok",
                tr("内置数据已恢复：{path}（{count} 个文件）").format(
                    path=datastore.data_root(), count=len(report.created)
                ),
            )
        self.window_ref.append_log(tr("内置数据已恢复：{path}").format(path=datastore.data_root()))

    def _remove(self) -> None:
        confirm = QMessageBox.question(
            self.window_ref,
            tr("删除数据目录"),
            tr("将删除：{path}\n\n"
               "内置数据会在下次需要时重新安装；项目文件夹和里面的结果不会被删除。").format(
                   path=datastore.data_root()
            ),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if confirm != QMessageBox.Yes:
            return
        ok, detail = datastore.remove_data()
        self.refresh()
        if ok:
            self.banner.set_state("ok", tr("数据目录已删除：{detail}").format(detail=detail))
        else:
            self.banner.set_state("error", tr("删除失败：{detail}").format(detail=detail))
        self.window_ref.append_log(tr("数据目录已删除：{detail}").format(detail=detail))


def _count_png(folder: Path) -> int:
    try:
        return sum(1 for item in folder.glob("*.png"))
    except OSError:
        return 0
