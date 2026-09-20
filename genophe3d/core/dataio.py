"""分析结果读取与展示所需的派生数据。

所有读取函数都遵循同一个原则：**磁盘上没有文件或文件缺列时给出可理解的错误**，
而不是静默返回空结果。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from .params import PRIMARY_REGIONS, Region

IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp")


class DataError(RuntimeError):
    """读取分析结果失败。"""


def count_columns(path: str | Path) -> int | None:
    """读取文本表格第一行的列数（用于快速获取 SNP 位点数）。"""
    target = Path(path).expanduser()
    if not target.exists():
        return None
    try:
        with open(target, "r", encoding="utf-8", errors="ignore") as handle:
            header = handle.readline().strip()
    except OSError:
        return None
    if not header:
        return None
    if "\t" in header:
        return len([part for part in header.split("\t") if part.strip()])
    return len(header.split())


# ---------------------------------------------------------------------------
# 基础读取
# ---------------------------------------------------------------------------


def read_table(path: str | Path, required_columns: tuple[str, ...] = ()) -> pd.DataFrame:
    """读取 CSV / TSV / 空格分隔表格，自动推断分隔符。"""
    target = Path(path).expanduser()
    if not target.exists():
        raise DataError(f"文件不存在：{target}")
    if target.stat().st_size == 0:
        raise DataError(f"文件为空：{target}")

    attempts = (
        {"sep": None, "engine": "python"},
        {"sep": "\t"},
        {"sep": ","},
        {"sep": r"\s+"},
        {},
    )
    last_error: Exception | None = None
    for kwargs in attempts:
        try:
            frame = pd.read_csv(target, **kwargs)  # type: ignore[arg-type]
        except Exception as exc:  # noqa: BLE001 - 逐个分隔符尝试
            last_error = exc
            continue
        if frame.shape[1] >= 1:
            break
    else:  # pragma: no cover - 只有所有分隔符都失败时进入
        raise DataError(f"无法解析表格 {target.name}：{last_error}")

    frame.columns = [str(c).strip() for c in frame.columns]
    missing = [c for c in required_columns if c not in frame.columns]
    if missing:
        raise DataError(
            f"{target.name} 缺少必需列：{'、'.join(missing)}；"
            f"实际列为：{'、'.join(list(frame.columns)[:12])}"
            + ("…" if len(frame.columns) > 12 else "")
        )
    return frame


# ---------------------------------------------------------------------------
# Step 1 结果（region_data.csv）
# ---------------------------------------------------------------------------


def sample_id_from_image_name(image_name: str) -> str:
    """``B501-2.png`` → ``B501``。"""
    text = str(image_name).strip()
    stem = Path(text).stem
    match = re.match(r"^([A-Za-z]+\d+)", stem)
    if match:
        return match.group(1)
    return re.split(r"[-_.]", stem)[0]


@dataclass
class SampleRow:
    sample_id: str
    image_name: str
    stem: str
    row: pd.Series

    def value(self, column: str, default=None):
        if column and column in self.row.index:
            raw = self.row[column]
            if pd.isna(raw):
                return default
            return raw
        return default

    def number(self, column: str) -> float | None:
        raw = self.value(column)
        try:
            return float(raw) if raw is not None else None
        except (TypeError, ValueError):
            return None

    def text(self, column: str, default: str = "—") -> str:
        raw = self.value(column)
        return default if raw is None else str(raw)


class RegionData:
    """第一步输出表（region_data.csv）。"""

    def __init__(self, path: str | Path, frame: pd.DataFrame | None = None) -> None:
        self.path = Path(path).expanduser()
        if frame is None:
            frame = read_table(self.path, required_columns=("image_name",))
        self.frame = frame
        self.samples: list[SampleRow] = []
        for _, row in frame.iterrows():
            image_name = str(row.get("image_name", "")).strip()
            if not image_name or image_name.lower() == "nan":
                continue
            stem = Path(image_name).stem
            self.samples.append(
                SampleRow(sample_id_from_image_name(image_name), image_name, stem, row)
            )

    def __len__(self) -> int:
        return len(self.samples)

    @property
    def columns(self) -> list[str]:
        return list(self.frame.columns)

    def sample_ids(self) -> list[str]:
        return [s.sample_id for s in self.samples]

    def find(self, sample_id: str) -> SampleRow | None:
        key = str(sample_id).strip()
        for sample in self.samples:
            if sample.sample_id == key or sample.stem == key or sample.image_name == key:
                return sample
        return None


# ---------------------------------------------------------------------------
# Step 2 结果（pred_calibrated.tsv）
# ---------------------------------------------------------------------------


class CalibratedData:
    """第二步输出表；提供每个区域的最终 Lab 与校正前 HEX。"""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser()
        self.frame = read_table(self.path)
        self._id_column = self._detect_id_column()
        self.regions: tuple[Region, ...] = tuple(
            region
            for region in PRIMARY_REGIONS
            if self._lab_columns(region) is not None
        )

    def _detect_id_column(self) -> str:
        for candidate in ("SampleID", "image_name", "ID"):
            if candidate in self.frame.columns:
                return candidate
        return str(self.frame.columns[0])

    def _lab_columns(self, region: Region) -> tuple[str, str, str] | None:
        prefix = region.lab_prefix or region.key
        columns = tuple(f"{prefix}_{ch}_final_model" for ch in ("L", "a", "b"))
        if all(col in self.frame.columns for col in columns):
            return columns  # type: ignore[return-value]
        return None

    @property
    def id_column(self) -> str:
        return self._id_column

    def sample_ids(self) -> list[str]:
        values = [str(v) for v in self.frame[self._id_column].dropna().tolist()]
        return [v for v in values if v and v.lower() != "nan"]

    def row_for(self, sample_id: str) -> pd.Series | None:
        key = str(sample_id).strip()
        frame = self.frame
        matches = frame[frame[self._id_column].astype(str) == key]
        if matches.empty:
            stripped = frame[self._id_column].astype(str).str.replace(r"-.*$", "", regex=True)
            matches = frame[stripped == key]
        if matches.empty:
            return None
        return matches.iloc[0]

    def lab(self, region: Region, row: pd.Series) -> tuple[float | None, float | None, float | None]:
        columns = self._lab_columns(region)
        if not columns:
            return None, None, None
        values: list[float | None] = []
        for column in columns:
            try:
                values.append(float(row[column]))
            except (KeyError, TypeError, ValueError):
                values.append(None)
        return values[0], values[1], values[2]  # type: ignore[return-value]

    def has_region(self, region: Region) -> bool:
        """该区域在结果表中是否存在最终 Lab 字段。"""
        return self._lab_columns(region) is not None

    def has_measured_anchor(self, row: pd.Series) -> bool:
        for column in ("Pedal_sole_L", "Pedal_sole_a", "Pedal_sole_b"):
            if column in row.index and pd.notna(row[column]):
                return True
        return False

    @property
    def diagnostic_paths(self) -> list[Path]:
        stem = self.path.stem
        folder = self.path.parent
        candidates = [
            folder / f"{stem}_summary_model.tsv",
            folder / f"{stem}_deltas_model.tsv",
            folder / f"{stem}_summary_margins_physical_huber_relfix.tsv",
        ]
        return [path for path in candidates if path.exists()]


# ---------------------------------------------------------------------------
# Step 3 结果
# ---------------------------------------------------------------------------


def prediction_path_for(candidate_snp: str | Path, output_dir: str | Path) -> Path:
    """按脚本规则推导预测结果文件名：<候选SNP文件名>.pred_lab.txt。"""
    stem = Path(candidate_snp).stem
    return Path(output_dir).expanduser() / f"{stem}.pred_lab.txt"


@dataclass
class PredictionRecord:
    sample_id: str
    L: float | None
    a: float | None
    b: float | None


class PredictionData:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser()
        self.frame = read_table(self.path)
        self.id_column = "ID" if "ID" in self.frame.columns else str(self.frame.columns[0])
        self.records: list[PredictionRecord] = []
        for _, row in self.frame.iterrows():
            self.records.append(
                PredictionRecord(
                    sample_id=str(row[self.id_column]),
                    L=_to_float(row.get("L")),
                    a=_to_float(row.get("a")),
                    b=_to_float(row.get("b")),
                )
            )

    def sample_ids(self) -> list[str]:
        return [record.sample_id for record in self.records]

    def find(self, sample_id: str) -> PredictionRecord | None:
        key = str(sample_id).strip()
        for record in self.records:
            if record.sample_id == key:
                return record
        return None


@dataclass
class EvaluationRow:
    trait: str
    r: float | None
    p: float | None
    MAE: float | None
    RMSE: float | None


class EvaluationData:
    """corr.py 输出的 prediction_evaluation_Lab.txt。"""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser()
        self.frame = read_table(self.path)
        self.rows: list[EvaluationRow] = []
        for _, row in self.frame.iterrows():
            self.rows.append(
                EvaluationRow(
                    trait=str(row.get("trait", "")),
                    r=_to_float(row.get("r")),
                    p=_to_float(row.get("p")),
                    MAE=_to_float(row.get("MAE")),
                    RMSE=_to_float(row.get("RMSE")),
                )
            )

    def find(self, trait: str) -> EvaluationRow | None:
        for row in self.rows:
            if row.trait.upper() == trait.upper():
                return row
        return None


# ---------------------------------------------------------------------------
# Step 4 结果
# ---------------------------------------------------------------------------


@dataclass
class ShapSnp:
    snp: str
    values: dict[str, float | None]


class ShapTable:
    """SHAP SNP 重要性表（shap_snp_importance_*_sorted.tsv）。"""

    METRICS = ("abs_SHAP_L", "abs_SHAP_a", "abs_SHAP_b", "abs_SHAP_overall")

    def __init__(self, path: str | Path, top: int = 30) -> None:
        self.path = Path(path).expanduser()
        self.frame = read_table(self.path, required_columns=("SNP",))
        self.top: list[ShapSnp] = []
        metric = self._sort_metric()
        frame = self.frame
        if metric and metric in frame.columns:
            frame = frame.sort_values(metric, ascending=False)
        for _, row in frame.head(top).iterrows():
            values = {name: _to_float(row.get(name)) for name in self.METRICS}
            self.top.append(ShapSnp(snp=str(row["SNP"]), values=values))

    def _sort_metric(self) -> str | None:
        for name in self.METRICS:
            if name in self.frame.columns:
                return name
        return None

    @property
    def n_snps(self) -> int:
        return int(self.frame.shape[0])


# ---------------------------------------------------------------------------
# 样本图片资源
# ---------------------------------------------------------------------------


def find_original_image(input_dir: str | Path, stem: str) -> Path | None:
    folder = Path(input_dir).expanduser()
    if not folder.is_dir():
        return None
    for extension in IMAGE_EXTENSIONS:
        candidate = folder / f"{stem}{extension}"
        if candidate.exists():
            return candidate
    for candidate in folder.glob(f"{stem}.*"):
        if candidate.suffix.lower() in IMAGE_EXTENSIONS:
            return candidate
    return None


@dataclass
class SampleAssets:
    """某个样本在结果目录中可用的图片。"""

    stem: str
    original: Path | None
    region_images: dict[str, Path]
    color_patches: dict[str, Path]
    extras: dict[str, Path]

    def region_image(self, key: str) -> Path | None:
        return self.region_images.get(key)

    def color_patch(self, key: str) -> Path | None:
        return self.color_patches.get(key)


def collect_sample_assets(
    output_dir: str | Path,
    sample: SampleRow,
    input_dir: str | Path | None = None,
) -> SampleAssets:
    folder = Path(output_dir).expanduser()
    stem = sample.stem
    region_images: dict[str, Path] = {}
    color_patches: dict[str, Path] = {}
    extras: dict[str, Path] = {}

    for region in PRIMARY_REGIONS:
        image = folder / f"{stem}_{region.image_suffix}.png"
        if image.exists():
            region_images[region.key] = image
        patch_suffix = {
            "patterns_deep": "epipodium_pattern_deep",
            "epipodium_nonpattern": "epipodium_nonpattern",
        }.get(region.key, region.key)
        patch = folder / f"{stem}_{patch_suffix}_color_patch.png"
        if patch.exists():
            color_patches[region.key] = patch

    for extra_name, label in (
        ("full_mask", "整体掩膜"),
        ("full_keep_inside_white_outside", "整体抠图"),
        ("epipodium_pattern_only", "全部斑纹"),
        ("epipodium_pattern_light_only", "浅色斑纹"),
        ("epipodium_pattern_color_patch", "全部斑纹色块"),
        ("epipodium_pattern_light_color_patch", "浅色斑纹色块"),
    ):
        candidate = folder / f"{stem}_{extra_name}.png"
        if candidate.exists():
            extras[label] = candidate

    original = None
    if input_dir:
        original = find_original_image(input_dir, stem)
    if original is None and sample.image_name:
        sibling = folder.parent / "abalone_picture" / sample.image_name
        if sibling.exists():
            original = sibling

    return SampleAssets(
        stem=stem,
        original=original,
        region_images=region_images,
        color_patches=color_patches,
        extras=extras,
    )


# ---------------------------------------------------------------------------
# 颜色工具
# ---------------------------------------------------------------------------


def hex_to_rgb(value: str) -> tuple[int, int, int] | None:
    text = str(value).strip().lstrip("#")
    if len(text) != 6:
        return None
    try:
        return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)
    except ValueError:
        return None


def normalize_hex(value: str) -> str:
    text = str(value).strip()
    if not text or text.lower() == "nan":
        return ""
    if not text.startswith("#"):
        text = "#" + text
    return text.upper()


def readable_text_color(hex_color: str) -> str:
    rgb = hex_to_rgb(hex_color)
    if not rgb:
        return "#1B2733"
    r, g, b = (channel / 255 for channel in rgb)

    def linear(channel: float) -> float:
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4

    luminance = 0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b)
    return "#FFFFFF" if luminance < 0.45 else "#1B2733"


def _to_float(value) -> float | None:
    try:
        if value is None or pd.isna(value):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None
