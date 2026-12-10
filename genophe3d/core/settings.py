"""用户设置的持久化。

设置保存在系统标准配置目录：

* macOS   ``~/Library/Preferences/GenoPhe3D/settings.json``
* Windows ``%APPDATA%/GenoPhe3D/settings.json``
* Linux   ``~/.config/GenoPhe3D/settings.json``

其中记录当前项目、最近打开的项目、每步的高级参数、窗口几何等。

**路径的填写规则**（界面首页「项目管理」负责）：启动时四个步骤的输入/输出
一律为空，只有在创建或打开项目之后才会自动填写——输出落在项目文件夹里，
模型、色卡、参考数据等内置数据来自 :mod:`genophe3d.core.datastore`。

打包运行时（PyInstaller）工作目录默认是 ``~/GenoPhe3D``，配置仍然写在上面的
系统配置目录中，两者都不会写进只读的应用程序包。
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from ..branding import APP_NAME
from . import datastore, discovery, runtime
from .utils import executable_python


def is_bundled_app_path(path: str | Path) -> bool:
    """该路径是否指向本程序自身（打包后的应用），而不是 Python 解释器。

    打包运行时 ``python_executable`` 会被写成应用程序自己的可执行文件，
    历史上这一项又会被存进同一个配置文件；源码运行读到它就会拿应用去当
    解释器，界面直接显示「环境检测失败」。识别出来后回退到当前解释器即可。
    """
    text = str(path or "")
    if not text:
        return False
    # 统一分隔符，Windows 路径在其它平台上也能正确取到文件名
    name = text.replace("\\", "/").rsplit("/", 1)[-1].lower()
    if name in (APP_NAME.lower(), f"{APP_NAME.lower()}.exe"):
        return True
    return ".app/contents/macos/" in text.lower() and name.startswith(APP_NAME.lower())


def _config_dir() -> Path:
    override = os.environ.get("GENOPHE3D_HOME")
    if override:
        return Path(override).expanduser()
    portable = portable_config_dir()
    if portable is not None:
        return portable
    home = Path.home()
    if sys_platform() == "darwin":
        return home / "Library" / "Preferences" / "GenoPhe3D"
    if sys_platform() == "win32":
        base = os.environ.get("APPDATA") or str(home / "AppData" / "Roaming")
        return Path(base) / "GenoPhe3D"
    base = os.environ.get("XDG_CONFIG_HOME") or str(home / ".config")
    return Path(base) / "GenoPhe3D"


def portable_config_dir() -> Path | None:
    """安装目录下的 ``config`` 文件夹（可写时优先使用，卸载即随之删除）。

    * Windows / Linux：安装目录一般可写（便携版、解压即用），优先用
      ``<安装目录>/config/settings.json``；
    * macOS：``.app`` 包经过签名，往里写文件会破坏签名，因此仍使用系统标准
      配置目录 ``~/Library/Preferences/GenoPhe3D``；
    * 安装目录不可写（例如装到 ``Program Files`` 且无管理员权限）时回退到
      系统配置目录，保证软件仍能正常保存设置。
    """
    if not runtime.is_frozen():
        return None
    if sys_platform() == "darwin":
        return None
    target = runtime.bundle_dir().parent / "config"
    try:
        target.mkdir(parents=True, exist_ok=True)
        probe = target / ".writable"
        probe.write_text("", encoding="utf-8")
        probe.unlink()
    except OSError:
        return None
    return target


def sys_platform() -> str:
    import sys

    return sys.platform


@dataclass
class Settings:
    """应用设置。所有路径均以字符串形式保存，便于 JSON 序列化。"""

    app_root: str = ""
    python_executable: str = ""
    #: 界面语言代码（zh / en），见 genophe3d/i18n.py
    language: str = "zh"
    #: 当前项目：名称、保存位置（项目目录本身记录在 app_root）
    project_name: str = ""
    project_location: str = ""
    project_created_at: str = ""
    #: 最近打开过的项目：[{"name":…, "location":…, "path":…, "opened_at":…}]
    recent_projects: list[dict[str, Any]] = field(default_factory=list)

    # Step 1
    step1_input_dir: str = ""
    step1_output_dir: str = ""
    step1_model_3parts: str = ""
    step1_model_pattern: str = ""

    # Step 2
    step2_region_data: str = ""
    step2_real: str = ""
    step2_color_card: str = ""
    step2_out: str = ""

    # Step 3
    step3_ref_snp: str = ""
    step3_ref_phe: str = ""
    step3_cand_snp: str = ""
    step3_true: str = ""
    step3_output: str = ""
    step3_models_dir: str = ""

    # Step 4
    step4_ref_snp: str = ""
    step4_ref_phe: str = ""
    step4_gwas: str = ""
    step4_output: str = ""
    step4_models_dir: str = ""
    step4_shap_table: str = ""

    # 界面状态
    last_page: int = 1
    window_geometry: str = ""
    show_log_panel: bool = False
    sidebar_compact: bool = False
    param_overrides: dict[str, dict[str, Any]] = field(default_factory=dict)
    recent_outputs: list[str] = field(default_factory=list)

    # ------------------------------------------------------------------
    def path(self, name: str) -> Path | None:
        value = getattr(self, name, "")
        return Path(value) if value else None

    def overrides(self, step: int) -> dict[str, Any]:
        return dict(self.param_overrides.get(str(step), {}))

    def set_overrides(self, step: int, values: dict[str, Any]) -> None:
        self.param_overrides[str(step)] = _jsonable(values)

    def push_recent(self, path: str) -> None:
        if not path:
            return
        items = [p for p in self.recent_outputs if p != path]
        items.insert(0, path)
        self.recent_outputs = items[:10]

    #: 四个步骤的输入 / 输出字段（启动时会被清空，建项目后再填）
    STEP_FIELDS = (
        "step1_input_dir", "step1_output_dir", "step1_model_3parts", "step1_model_pattern",
        "step2_region_data", "step2_real", "step2_color_card", "step2_out",
        "step3_ref_snp", "step3_ref_phe", "step3_cand_snp", "step3_true",
        "step3_output", "step3_models_dir",
        "step4_ref_snp", "step4_ref_phe", "step4_gwas", "step4_output",
        "step4_models_dir", "step4_shap_table",
    )

    def clear_step_paths(self) -> None:
        """清空四个步骤的输入与输出路径（启动时调用）。

        没有项目时不预填任何路径，避免上一个项目的结果与用户自己的数据看起来
        「像是当前项目的」。
        """
        for name in self.STEP_FIELDS:
            setattr(self, name, "")

    def clear_project(self) -> None:
        """关闭当前项目：项目信息与四步路径全部清空。"""
        self.project_name = ""
        self.project_location = ""
        self.project_created_at = ""
        self.app_root = ""
        self.clear_step_paths()
        # 高级参数是「当前项目」的调参结果，一并清掉
        self.param_overrides = {}

    def remember_project(self) -> None:
        """把当前项目写进「最近项目」列表（最多 12 个）。"""
        if not self.project_name or not self.app_root:
            return
        entry = {
            "name": self.project_name,
            "location": self.project_location,
            "path": self.app_root,
            "opened_at": datetime.now().isoformat(timespec="seconds"),
        }
        others = [item for item in self.recent_projects if item.get("path") != entry["path"]]
        self.recent_projects = [entry, *others][:12]

    def forget_project(self, path: str) -> None:
        """把某个项目从「最近项目」列表中移除（不删除磁盘内容）。"""
        self.recent_projects = [
            item for item in self.recent_projects if str(item.get("path", "")) != str(path)
        ]

    def apply_project(self, name: str, location: str, fill_builtin: bool = True) -> Path:
        """创建 / 打开项目：项目目录作为工作根，并填好四步的路径。

        输出统一落到 ``<保存位置>/<项目名称>/…``；模型、色卡、参考数据等内置
        数据指向安装目录下的数据文件夹；用户自己的输入（照片、基因型）保持为空，
        需要时自己选择或点步骤页的「示例数据」。
        """
        root = Path(location).expanduser() / name
        defaults = discovery.workspace_defaults(root)
        self.project_name = name
        self.project_location = location
        self.project_created_at = datetime.now().isoformat(timespec="seconds")
        self.app_root = str(root)

        self.step1_output_dir = str(defaults["step1_output_dir"])
        self.step2_out = str(defaults["step2_out"])
        self.step3_output = str(defaults["step3_output"])
        self.step4_output = str(defaults["step4_output"])
        # 用户自己的数据不预填；换项目后也不沿用上一个项目的模型
        self.step1_input_dir = ""
        self.step3_models_dir = ""
        self.step4_models_dir = ""
        if fill_builtin:
            self.fill_builtin_inputs()
        discovery.ensure_workspace(root)
        self.remember_project()
        return root

    def fill_builtin_inputs(self) -> None:
        """用安装目录里的内置数据填好四步的输入（不覆盖用户已选的文件）。

        内置数据是普通文件，用户可以随时在数据目录里替换。
        """
        builtin = datastore.builtin_paths()
        # 内置数据键名 → 设置里的字段名（两处名字不同的在这里对应起来）；
        # 没有列出对应字段的（例如「复用模型」目录）不自动填，交给用户决定。
        field_of = {
            "step1_model_3parts": "step1_model_3parts",
            "step1_model_pattern": "step1_model_pattern",
            "step2_color_card": "step2_color_card",
            "step2_real": "step2_real",
            "step2_region_reference": "step2_region_data",
            "step3_ref_snp": "step3_ref_snp",
            "step3_ref_phe": "step3_ref_phe",
            "step3_cand_snp": "step3_cand_snp",
            "step3_true_phe": "step3_true",
            "step4_shap_table": "step4_shap_table",
            "step4_gwas": "step4_gwas",
        }
        for key, name in field_of.items():
            path = builtin.get(key)
            if path is None or getattr(self, name, ""):
                continue
            setattr(self, name, str(path))
        # 第 4 步与第 3 步共用同一份参考群体数据
        for source, target in (("step3_ref_snp", "step4_ref_snp"),
                               ("step3_ref_phe", "step4_ref_phe")):
            path = builtin.get(source)
            if path is not None and not getattr(self, target, ""):
                setattr(self, target, str(path))

    # ------------------------------------------------------------------
    def resolve_interpreter(self) -> None:
        """确定分析子进程使用的解释器（打包运行时一律是程序自身）。"""
        if runtime.is_frozen():
            self.python_executable = executable_python()
        elif not self.python_executable or is_bundled_app_path(self.python_executable):
            # 历史值可能是打包版本写下的应用路径，源码运行必须换回真正的解释器
            self.python_executable = executable_python()

    # ------------------------------------------------------------------
    @property
    def config_path(self) -> Path:
        return _config_dir() / "settings.json"

    def save(self) -> None:
        target = self.config_path
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {k: v for k, v in self.__dict__.items()}
        if runtime.is_frozen():
            # 打包运行时这一项永远是应用程序自身，存进配置文件只会污染源码运行
            payload.pop("python_executable", None)
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(target)

    @classmethod
    def load(cls) -> "Settings":
        target = _config_dir() / "settings.json"
        data: dict[str, Any] = {}
        if target.exists():
            try:
                data = json.loads(target.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                data = {}
        known = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        filtered = {k: v for k, v in data.items() if k in known}
        settings = cls(**filtered)
        # 没有项目时不预填任何项目路径：首页「项目管理」负责创建或打开项目
        settings.clear_step_paths()
        return settings


def _jsonable(values: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in values.items():
        if isinstance(value, Path):
            out[key] = str(value)
        elif isinstance(value, (list, tuple)):
            out[key] = [str(v) if isinstance(v, Path) else v for v in value]
        elif isinstance(value, (str, int, float, bool)) or value is None:
            out[key] = value
        else:
            out[key] = str(value)
    return out
