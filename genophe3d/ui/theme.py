"""界面配色、字体与样式表。

配色取自参考设计：深青主色 + 浅灰背景 + 白色卡片，强调色用于链接与状态。
样式表集中在此处，页面代码只使用 objectName 引用。
"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from ..core.utils import default_font_family, default_mono_family


@dataclass(frozen=True)
class Palette:
    primary: str = "#12606F"
    primary_dark: str = "#0B4753"
    primary_light: str = "#1B7C8E"
    primary_soft: str = "#E6F1F3"
    accent: str = "#1B6FA8"
    accent_soft: str = "#E8F2FA"
    success: str = "#1E9E5A"
    success_soft: str = "#E7F6EC"
    warning: str = "#C98A0A"
    warning_soft: str = "#FDF3E0"
    danger: str = "#CE4B4B"
    danger_soft: str = "#FBEAEA"
    background: str = "#F3F6F8"
    card: str = "#FFFFFF"
    border: str = "#E1E8ED"
    border_strong: str = "#C7D4DC"
    text: str = "#152330"
    text_muted: str = "#5C6B79"
    text_faint: str = "#8D9AA6"
    chip: str = "#EFF4F6"
    table_head: str = "#F1F5F7"
    sidebar_text: str = "#DCEAEE"
    sidebar_active: str = "#17707F"
    log_bg: str = "#0F1D24"
    log_text: str = "#C6D5DC"


COLORS = Palette()

FONT_SIZES = {
    "page_title": 23,
    "card_title": 15,
    "body": 13,
    "small": 12,
    "tiny": 11,
    "metric": 20,
}


def ui_font(size: int = 13, weight: int = QFont.Normal) -> QFont:
    font = QFont(default_font_family(), size)
    font.setWeight(QFont.Weight(weight))
    return font


def mono_font(size: int = 11) -> QFont:
    return QFont(default_mono_family(), size)


def resolve_ui_font() -> str:
    """选择系统上真实存在的界面字体，避免出现方块字。"""
    families = set(QFontDatabase.families())
    candidates = [
        default_font_family(),
        "PingFang SC",
        "Microsoft YaHei UI",
        "Microsoft YaHei",
        "Noto Sans CJK SC",
        "Source Han Sans SC",
        "Hiragino Sans GB",
        "Heiti SC",
        "WenQuanYi Micro Hei",
        "Arial Unicode MS",
        "Helvetica Neue",
        "DejaVu Sans",
        "Segoe UI",
    ]
    for name in candidates:
        if name in families:
            return name
    return QApplication.font().family()


def apply_theme(app: QApplication) -> None:
    family = resolve_ui_font()
    base = QFont(family, FONT_SIZES["body"])
    app.setFont(base)
    app.setStyleSheet(build_stylesheet(family))

    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(COLORS.background))
    palette.setColor(QPalette.Base, QColor(COLORS.card))
    palette.setColor(QPalette.Text, QColor(COLORS.text))
    palette.setColor(QPalette.WindowText, QColor(COLORS.text))
    palette.setColor(QPalette.Highlight, QColor(COLORS.primary))
    palette.setColor(QPalette.HighlightedText, QColor("#FFFFFF"))
    app.setPalette(palette)


def build_stylesheet(family: str) -> str:
    c = COLORS
    return f"""
    * {{
        font-family: "{family}";
        outline: none;
    }}
    QWidget {{
        color: {c.text};
        font-size: {FONT_SIZES['body']}px;
    }}
    QWidget#Page {{
        background: {c.background};
    }}
    QWidget#Sidebar {{
        background: {c.primary_dark};
    }}
    QWidget#SidebarHeader {{
        background: {c.primary_dark};
    }}
    QLabel#BrandTitle {{
        color: #FFFFFF;
        font-size: 19px;
        font-weight: 700;
    }}
    QLabel#BrandSubtitle {{
        color: {c.sidebar_text};
        font-size: {FONT_SIZES['tiny']}px;
        letter-spacing: 1px;
    }}
    QLabel#SidebarSection {{
        color: #7FA9B4;
        font-size: {FONT_SIZES['tiny']}px;
        padding-left: 6px;
    }}
    QFrame#NavItem {{
        background: transparent;
        border: none;
        border-radius: 10px;
        color: {c.sidebar_text};
        padding: 10px 12px;
    }}
    QFrame#NavItem:hover {{
        background: rgba(255, 255, 255, 0.08);
    }}
    QFrame#NavItem[active="true"] {{
        background: {c.sidebar_active};
    }}
    QLabel#NavIndex {{
        background: rgba(255, 255, 255, 0.16);
        color: #FFFFFF;
        border-radius: 11px;
        min-width: 22px;
        max-width: 22px;
        min-height: 22px;
        max-height: 22px;
        font-size: {FONT_SIZES['small']}px;
        font-weight: 600;
    }}
    QLabel#NavIndex[active="true"] {{
        background: #FFFFFF;
        color: {c.primary_dark};
    }}
    QLabel#NavIndex[done="true"] {{
        background: {c.success};
        color: #FFFFFF;
    }}
    QFrame#Card {{
        background: {c.card};
        border: 1px solid {c.border};
        border-radius: 12px;
    }}
    QFrame#SubCard {{
        background: #FBFCFD;
        border: 1px solid {c.border};
        border-radius: 10px;
    }}
    QFrame#Divider {{
        background: {c.border};
        border: none;
        max-height: 1px;
        min-height: 1px;
    }}
    QLabel#PageTitle {{
        font-size: {FONT_SIZES['page_title']}px;
        font-weight: 700;
        color: {c.text};
    }}
    QLabel#PageSubtitle {{
        font-size: {FONT_SIZES['small']}px;
        color: {c.text_muted};
    }}
    QLabel#SectionTitle {{
        font-size: {FONT_SIZES['card_title']}px;
        font-weight: 600;
        color: {c.primary_dark};
    }}
    QLabel#FieldLabel {{
        font-size: {FONT_SIZES['body']}px;
        color: {c.text};
    }}
    QLabel#FieldHint {{
        font-size: {FONT_SIZES['tiny']}px;
        color: {c.text_faint};
    }}
    QLabel#TitleHint {{
        font-size: {FONT_SIZES['tiny']}px;
        color: {c.text_faint};
    }}
    QLabel#MetricHint {{
        font-size: {FONT_SIZES['tiny']}px;
        color: {c.text_faint};
    }}
    QLabel#GroupHint {{
        font-size: {FONT_SIZES['tiny']}px;
        color: {c.text_faint};
    }}
    QLabel#HintText {{
        font-size: {FONT_SIZES['small']}px;
        color: {c.text_muted};
    }}
    QLabel#FaintText {{
        font-size: {FONT_SIZES['tiny']}px;
        color: {c.text_faint};
    }}
    QLabel#MetricLabel {{
        font-size: {FONT_SIZES['tiny']}px;
        color: {c.text_muted};
    }}
    QLabel#MetricValue {{
        font-size: {FONT_SIZES['metric']}px;
        font-weight: 700;
        color: {c.primary_dark};
    }}
    QFrame#StatusPill {{
        border-radius: 9px;
    }}
    QFrame#StatusPill QLabel {{
        font-size: {FONT_SIZES['small']}px;
        font-weight: 600;
        background: transparent;
    }}
    QFrame#StatusPill[state="ok"] {{
        background: {c.success_soft};
    }}
    QFrame#StatusPill[state="ok"] QLabel {{
        color: {c.success};
    }}
    QFrame#StatusPill[state="warn"] {{
        background: {c.warning_soft};
    }}
    QFrame#StatusPill[state="warn"] QLabel {{
        color: {c.warning};
    }}
    QFrame#StatusPill[state="error"] {{
        background: {c.danger_soft};
    }}
    QFrame#StatusPill[state="error"] QLabel {{
        color: {c.danger};
    }}
    QFrame#StatusPill[state="info"] {{
        background: {c.primary_soft};
    }}
    QFrame#StatusPill[state="info"] QLabel {{
        color: {c.primary};
    }}
    QFrame#StatusPill[state="idle"] {{
        background: {c.chip};
    }}
    QFrame#StatusPill[state="idle"] QLabel {{
        color: {c.text_muted};
    }}
    QLabel#ImageTitle {{
        font-size: {FONT_SIZES['small']}px;
        font-weight: 600;
        color: {c.text};
    }}
    QLabel#ImageCaption {{
        font-size: {FONT_SIZES['tiny']}px;
        color: {c.text_muted};
    }}
    QLabel#HexCaption {{
        font-size: {FONT_SIZES['tiny']}px;
        color: {c.text_muted};
        font-family: "{default_mono_family()}", "Menlo", "Consolas", "DejaVu Sans Mono", monospace;
    }}
    QLabel#ColorChip {{
        border: 1px solid {c.border_strong};
        border-radius: 8px;
        min-height: 62px;
        max-height: 62px;
    }}
    QFrame#Banner {{
        background: {c.accent_soft};
        border: 1px solid #CFE1F0;
        border-radius: 10px;
    }}
    QLabel#BannerText {{
        color: #17527E;
        font-size: {FONT_SIZES['small']}px;
    }}
    QFrame#Banner[state="warn"] {{
        background: {c.warning_soft};
        border: 1px solid #F0DCB4;
    }}
    QLabel#BannerText[state="warn"] {{
        color: #8A5E00;
    }}
    QFrame#Banner[state="error"] {{
        background: {c.danger_soft};
        border: 1px solid #F2CFCF;
    }}
    QLabel#BannerText[state="error"] {{
        color: #A03232;
    }}
    QFrame#Banner[state="ok"] {{
        background: {c.success_soft};
        border: 1px solid #CBEBD8;
    }}
    QLabel#BannerText[state="ok"] {{
        color: #1B7A47;
    }}
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit {{
        background: {c.card};
        border: 1px solid #D3DBE2;
        border-radius: 8px;
        padding: 6px 10px;
        selection-background-color: {c.primary};
        selection-color: #FFFFFF;
    }}
    QLineEdit#PathField {{
        background: #FAFCFD;
        color: {c.text};
    }}
    QLineEdit#PathField[missing="true"] {{
        background: #FFF7F7;
        border-color: #EFC9C9;
    }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
        border: 1px solid {c.primary};
    }}
    QLineEdit:read-only {{
        color: {c.text_muted};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 22px;
    }}
    QComboBox QAbstractItemView {{
        background: {c.card};
        border: 1px solid {c.border_strong};
        border-radius: 8px;
        padding: 4px;
        selection-background-color: {c.primary_soft};
        selection-color: {c.text};
        outline: none;
    }}
    QSpinBox::up-button, QDoubleSpinBox::up-button,
    QSpinBox::down-button, QDoubleSpinBox::down-button {{
        width: 16px;
        background: transparent;
        border: none;
    }}
    QPushButton#Primary {{
        background: {c.primary};
        color: #FFFFFF;
        border: none;
        border-radius: 9px;
        padding: 10px 20px;
        font-weight: 600;
        font-size: {FONT_SIZES['body']}px;
    }}
    QPushButton#Primary:hover {{
        background: {c.primary_light};
    }}
    QPushButton#Primary:pressed {{
        background: {c.primary_dark};
    }}
    QPushButton#Primary:disabled {{
        background: #AFC3C9;
        color: #F0F4F5;
    }}
    QPushButton#Secondary {{
        background: {c.card};
        color: {c.primary};
        border: 1px solid #B9D0D7;
        border-radius: 9px;
        padding: 9px 15px;
        font-weight: 600;
    }}
    QPushButton#Secondary:hover {{
        background: {c.primary_soft};
    }}
    QPushButton#Secondary:disabled {{
        color: {c.text_faint};
        border-color: {c.border};
    }}
    QPushButton#Ghost {{
        background: transparent;
        color: {c.accent};
        border: none;
        padding: 6px 8px;
        font-weight: 600;
    }}
    QPushButton#Ghost:hover {{
        color: {c.primary};
    }}
    QPushButton#LinkButton {{
        background: transparent;
        color: {c.accent};
        border: none;
        padding: 2px 0px;
        text-align: left;
        font-size: {FONT_SIZES['small']}px;
        font-weight: 600;
    }}
    QPushButton#LinkButton:hover {{
        color: {c.primary};
    }}
    QPushButton#Collapse {{
        background: transparent;
        color: {c.text_muted};
        border: none;
        padding: 4px 6px;
        font-size: {FONT_SIZES['small']}px;
        font-weight: 600;
        text-align: left;
    }}
    QPushButton#Collapse:hover {{
        color: {c.primary};
    }}
    QTableWidget {{
        background: {c.card};
        border: 1px solid {c.border};
        border-radius: 10px;
        gridline-color: {c.border};
        selection-background-color: {c.primary_soft};
        selection-color: {c.text};
    }}
    QTableWidget::item {{
        padding: 7px 8px;
        border-bottom: 1px solid {c.border};
    }}
    QHeaderView::section {{
        background: {c.table_head};
        color: {c.text_muted};
        border: none;
        border-bottom: 1px solid {c.border};
        padding: 8px;
        font-size: {FONT_SIZES['small']}px;
        font-weight: 600;
    }}
    QTableCornerButton::section {{
        background: {c.table_head};
        border: none;
    }}
    QProgressBar {{
        background: #E4EAEE;
        border: none;
        border-radius: 6px;
        height: 10px;
        text-align: center;
    }}
    QProgressBar::chunk {{
        background: {c.primary};
        border-radius: 6px;
    }}
    QProgressBar#Busy {{
        background: #E4EAEE;
    }}
    QScrollArea {{
        border: none;
        background: transparent;
    }}
    QScrollArea > QWidget > QWidget {{
        background: transparent;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 10px;
        margin: 2px;
    }}
    QScrollBar::handle:vertical {{
        background: #C6D2DA;
        border-radius: 5px;
        min-height: 30px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: #A9BAC5;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
        background: transparent;
        height: 0px;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 10px;
        margin: 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: #C6D2DA;
        border-radius: 5px;
        min-width: 30px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
    QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
        background: transparent;
        width: 0px;
    }}
    QWidget#LogPanel {{
        background: {c.card};
        border: 1px solid {c.border};
        border-radius: 12px;
    }}
    QPlainTextEdit#LogView {{
        background: {c.log_bg};
        color: {c.log_text};
        border: 1px solid #223D48;
        border-radius: 10px;
        font-family: "{default_mono_family()}", "Menlo", "Consolas", "DejaVu Sans Mono", monospace;
        font-size: {FONT_SIZES['tiny']}px;
        padding: 6px;
        selection-background-color: #2C5A66;
    }}
    QWidget#TaskBar {{
        background: {c.card};
        border-top: 1px solid {c.border};
    }}
    QLabel#TaskStatus {{
        font-size: {FONT_SIZES['small']}px;
        color: {c.text_muted};
    }}
    QLabel#TaskStatus[state="running"] {{
        color: {c.primary};
        font-weight: 600;
    }}
    QLabel#TaskStatus[state="error"] {{
        color: {c.danger};
        font-weight: 600;
    }}
    QLabel#TaskStatus[state="ok"] {{
        color: {c.success};
        font-weight: 600;
    }}
    QToolTip {{
        background: #1E2A33;
        color: #F2F6F8;
        border: none;
        padding: 6px 8px;
        border-radius: 6px;
    }}
    QCheckBox {{
        spacing: 8px;
        color: {c.text};
    }}
    QCheckBox::indicator {{
        width: 16px;
        height: 16px;
        border: 1px solid {c.border_strong};
        border-radius: 4px;
        background: {c.card};
    }}
    QCheckBox::indicator:checked {{
        background: {c.primary};
        border-color: {c.primary};
    }}
    QSplitter::handle {{
        background: {c.border};
    }}
    """
