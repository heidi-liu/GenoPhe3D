#!/usr/bin/env python3
"""Generate SHAP heatmap/bar charts and a GWAS Manhattan plot.

The module exposes three reusable plotting functions:

* ``plot_shap_heatmap``: top-SNP contribution matrix across L*, a*, b*, overall.
* ``plot_shap_bar``: independent top-N ranking for one SHAP metric.
* ``plot_manhattan``: streaming GWAS Manhattan plot with SHAP highlights.

All plots use Matplotlib's non-interactive backend, so they work in an offline
desktop application's worker process and on a headless Linux server.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import warnings
from pathlib import Path
from typing import Iterable, Mapping, Sequence

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
import numpy as np
import pandas as pd

try:  # 作为包的一部分运行时（python -m genophe3d.pipeline.interpretation_plots）
    from genophe3d.pipeline import progress as _progress
except ImportError:  # pragma: no cover - 直接运行脚本时兜底
    import os as _os
    import sys as _sys

    _ROOT = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
    if _ROOT not in _sys.path:
        _sys.path.insert(0, _ROOT)
    from genophe3d.pipeline import progress as _progress

STEP = 4


SHAP_METRICS = (
    "abs_SHAP_L",
    "abs_SHAP_a",
    "abs_SHAP_b",
    "abs_SHAP_overall",
)

METRIC_LABELS = {
    "abs_SHAP_L": "L*",
    "abs_SHAP_a": "a*",
    "abs_SHAP_b": "b*",
    "abs_SHAP_overall": "Overall",
}

BLUE = "#4C72B0"
BLUE_DARK = "#294D7A"
BLUE_OPEN = "#DCE6F2"
RED = "#C35C4F"
INK = "#20242A"
MUTED = "#66707A"
GRID = "#D9DEE5"
CHR_COLORS = ("#526F9F", "#8B9299")

HEATMAP_CMAP = LinearSegmentedColormap.from_list(
    "mtrn_shap",
    ["#536D9C", "#F4F5F7", "#C64E45"],
)


def _ensure_output_path(path: str | Path) -> Path:
    output = Path(path).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    return output


def _metric_label(metric: str) -> str:
    return METRIC_LABELS.get(metric, metric)


def _natural_chromosome_key(value: str) -> tuple[int, int | str]:
    text = str(value).strip()
    upper = text.upper()
    if upper.isdigit():
        return (0, int(upper))
    special = {"X": 23, "Y": 24, "XY": 25, "M": 26, "MT": 26}
    if upper in special:
        return (1, special[upper])
    return (2, upper)


def _normalise_chromosome(series: pd.Series) -> pd.Series:
    return (
        series.astype(str)
        .str.strip()
        .str.replace(r"(?i)^chr", "", regex=True)
        .str.replace(r"\.0$", "", regex=True)
    )


def _warn_for_extreme_shap(df: pd.DataFrame, metrics: Iterable[str]) -> None:
    for metric in metrics:
        values = df[metric].to_numpy(dtype=float)
        positive = values[np.isfinite(values) & (values > 0)]
        if positive.size < 2:
            continue
        median = float(np.median(positive))
        maximum = float(np.max(positive))
        if median > 0 and maximum / median > 1_000_000:
            warnings.warn(
                f"{metric} contains an extreme max/median ratio "
                f"({maximum / median:.3g}). Check the SHAP computation before "
                "scientific interpretation; plotting does not repair this issue.",
                RuntimeWarning,
                stacklevel=2,
            )


def read_shap_table(path: str | Path) -> pd.DataFrame:
    """Read and validate a SHAP SNP-importance TSV file."""
    source = Path(path).expanduser().resolve()
    df = pd.read_csv(source, sep="\t", dtype={"SNP": "string"})

    required = {"SNP", *SHAP_METRICS}
    missing = sorted(required.difference(df.columns))
    if missing:
        raise ValueError(f"SHAP table is missing columns: {missing}")

    df = df.loc[:, ["SNP", *SHAP_METRICS]].copy()
    df["SNP"] = df["SNP"].astype("string").str.strip()
    for metric in SHAP_METRICS:
        df[metric] = pd.to_numeric(df[metric], errors="coerce")

    finite = np.isfinite(df[list(SHAP_METRICS)].to_numpy(dtype=float)).all(axis=1)
    nonnegative = (df[list(SHAP_METRICS)] >= 0).all(axis=1)
    valid_snp = df["SNP"].notna() & df["SNP"].ne("")
    invalid_count = int((~(finite & nonnegative & valid_snp)).sum())
    if invalid_count:
        warnings.warn(
            f"Dropped {invalid_count} invalid SHAP rows.",
            RuntimeWarning,
            stacklevel=2,
        )
    df = df.loc[finite & nonnegative & valid_snp].copy()

    duplicates = df["SNP"].duplicated(keep=False)
    if duplicates.any():
        examples = df.loc[duplicates, "SNP"].head(5).tolist()
        raise ValueError(f"Duplicate SNP identifiers in SHAP table: {examples}")
    if df.empty:
        raise ValueError("SHAP table has no valid data rows.")

    _warn_for_extreme_shap(df, SHAP_METRICS)
    return df


def _scale_heatmap(values: np.ndarray, mode: str) -> np.ndarray:
    if mode == "none":
        return values.copy()
    if mode == "global":
        lo = float(np.nanmin(values))
        hi = float(np.nanmax(values))
        return np.zeros_like(values) if hi <= lo else (values - lo) / (hi - lo)
    if mode == "column":
        scaled = np.zeros_like(values, dtype=float)
        for column in range(values.shape[1]):
            vector = values[:, column]
            lo = float(np.nanmin(vector))
            hi = float(np.nanmax(vector))
            if hi > lo:
                scaled[:, column] = (vector - lo) / (hi - lo)
        return scaled
    raise ValueError(f"Unknown heatmap scale: {mode}")


def plot_shap_heatmap(
    shap_tsv: str | Path,
    output_path: str | Path,
    *,
    rank_by: str = "abs_SHAP_b",
    top_n: int = 11,
    scale: str = "column",
    dpi: int = 300,
) -> Path:
    """Plot a top-SNP SHAP contribution heatmap.

    ``scale='column'`` reproduces the intent of the original R figure: each
    trait column is independently min-max scaled to [0, 1]. Use ``global`` for
    cross-trait magnitude comparison or ``none`` for raw mean absolute SHAP.
    """
    if rank_by not in SHAP_METRICS:
        raise ValueError(f"rank_by must be one of {SHAP_METRICS}")
    if top_n < 1:
        raise ValueError("top_n must be at least 1")

    df = read_shap_table(shap_tsv)
    top = df.nlargest(min(top_n, len(df)), rank_by).copy()
    raw = top.loc[:, SHAP_METRICS].to_numpy(dtype=float)
    shown = _scale_heatmap(raw, scale)

    figure_height = max(4.2, 0.38 * len(top) + 1.7)
    fig, ax = plt.subplots(figsize=(6.8, figure_height), constrained_layout=True)
    image = ax.imshow(shown, cmap=HEATMAP_CMAP, aspect="auto", interpolation="nearest")

    ax.set_xticks(np.arange(len(SHAP_METRICS)))
    ax.set_xticklabels([_metric_label(metric) for metric in SHAP_METRICS])
    ax.set_yticks(np.arange(len(top)))
    ax.set_yticklabels(top["SNP"].astype(str).tolist())
    ax.tick_params(axis="x", labelrotation=0, colors=INK)
    ax.tick_params(axis="y", labelsize=9, colors=INK)
    ax.set_title("SHAP contribution heatmap", loc="left", fontsize=14, color=INK, pad=34)

    scale_note = {
        "column": "Each trait column min-max scaled independently",
        "global": "All cells min-max scaled together",
        "none": "Raw mean |SHAP| values",
    }[scale]
    ax.text(
        0,
        1.012,
        f"Top {len(top)} SNPs ranked by {_metric_label(rank_by)} · {scale_note}",
        transform=ax.transAxes,
        fontsize=9.5,
        color=MUTED,
        va="bottom",
    )

    threshold = float(np.nanmin(shown) + 0.58 * (np.nanmax(shown) - np.nanmin(shown)))
    for row in range(shown.shape[0]):
        for column in range(shown.shape[1]):
            value = shown[row, column]
            label = f"{value:.2f}" if scale != "none" else f"{raw[row, column]:.3g}"
            ax.text(
                column,
                row,
                label,
                ha="center",
                va="center",
                fontsize=8.5,
                color="white" if value >= threshold else INK,
            )

    ax.set_xticks(np.arange(-0.5, len(SHAP_METRICS), 1), minor=True)
    ax.set_yticks(np.arange(-0.5, len(top), 1), minor=True)
    ax.grid(which="minor", color="white", linewidth=1.2)
    ax.tick_params(which="minor", bottom=False, left=False)
    for spine in ax.spines.values():
        spine.set_visible(False)

    colorbar = fig.colorbar(image, ax=ax, fraction=0.04, pad=0.03)
    colorbar.set_label("Scaled contribution" if scale != "none" else "Mean |SHAP|")
    colorbar.outline.set_visible(False)

    output = _ensure_output_path(output_path)
    fig.savefig(output, dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return output


def plot_shap_bar(
    shap_tsv: str | Path,
    output_path: str | Path,
    *,
    metric: str = "abs_SHAP_overall",
    top_n: int = 10,
    normalize: bool = False,
    dpi: int = 300,
) -> Path:
    """Plot an independently selected top-N horizontal SHAP ranking."""
    if metric not in SHAP_METRICS:
        raise ValueError(f"metric must be one of {SHAP_METRICS}")
    if top_n < 1:
        raise ValueError("top_n must be at least 1")

    df = read_shap_table(shap_tsv)
    top = df.nlargest(min(top_n, len(df)), metric).copy()
    top = top.sort_values(metric, ascending=True)
    raw = top[metric].to_numpy(dtype=float)
    maximum = float(np.max(raw)) if raw.size else 0.0
    values = raw / maximum if normalize and maximum > 0 else raw

    figure_height = max(4.0, 0.42 * len(top) + 1.5)
    fig, ax = plt.subplots(figsize=(7.2, figure_height), constrained_layout=True)
    bars = ax.barh(
        top["SNP"].astype(str),
        values,
        color=BLUE,
        edgecolor=BLUE_DARK,
        linewidth=0.6,
        height=0.58,
    )

    ax.set_title(
        f"Top SNPs by {_metric_label(metric)} contribution",
        loc="left",
        fontsize=14,
        color=INK,
        pad=34,
    )
    subtitle = f"Top {len(top)} selected directly from all {len(df):,} SNPs"
    if normalize:
        subtitle += " · Values divided by the maximum"
    ax.text(0, 1.012, subtitle, transform=ax.transAxes, fontsize=9.5, color=MUTED, va="bottom")
    ax.set_xlabel("Relative mean |SHAP|" if normalize else "Mean |SHAP|")
    ax.set_ylabel(None)
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0, colors=INK)
    ax.tick_params(axis="x", colors=MUTED)

    visible_max = float(np.max(values)) if values.size else 1.0
    ax.set_xlim(0, visible_max * 1.18 if visible_max > 0 else 1.0)
    for bar, shown_value, raw_value in zip(bars, values, raw):
        label = f"{shown_value:.2f}" if normalize else f"{raw_value:.4g}"
        ax.text(
            bar.get_width() + visible_max * 0.015,
            bar.get_y() + bar.get_height() / 2,
            label,
            va="center",
            ha="left",
            fontsize=9,
            color=INK,
        )

    output = _ensure_output_path(output_path)
    fig.savefig(output, dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return output


def _gwas_chunks(
    path: Path,
    columns: Sequence[str],
    chunksize: int,
) -> Iterable[pd.DataFrame]:
    return pd.read_csv(
        path,
        sep="\t",
        usecols=list(columns),
        chunksize=chunksize,
        low_memory=False,
    )


def _clean_gwas_chunk(
    chunk: pd.DataFrame,
    chr_col: str,
    pos_col: str,
    p_col: str,
) -> pd.DataFrame:
    cleaned = pd.DataFrame(
        {
            "chromosome": _normalise_chromosome(chunk[chr_col]),
            "position": pd.to_numeric(chunk[pos_col], errors="coerce"),
            "p_value": pd.to_numeric(chunk[p_col], errors="coerce"),
        }
    )
    valid = (
        cleaned["chromosome"].ne("")
        & cleaned["position"].ge(0)
        & cleaned["p_value"].gt(0)
        & cleaned["p_value"].le(1)
        & np.isfinite(cleaned["position"])
        & np.isfinite(cleaned["p_value"])
    )
    return cleaned.loc[valid].reset_index(drop=True)


def _highlight_positions(
    shap_tsv: str | Path | None,
    metric: str,
    top_n: int,
) -> Mapping[str, set[int]]:
    if shap_tsv is None or top_n <= 0:
        return {}
    if metric not in SHAP_METRICS:
        raise ValueError(f"highlight_metric must be one of {SHAP_METRICS}")

    shap_df = read_shap_table(shap_tsv)
    top = shap_df.nlargest(min(top_n, len(shap_df)), metric)
    positions: dict[str, set[int]] = {}
    for snp in top["SNP"].astype(str):
        match = re.match(r"^(?:chr)?([^_:]+)[_:](\d+)$", snp, flags=re.IGNORECASE)
        if match is None:
            warnings.warn(
                f"Cannot parse SHAP SNP identifier as chromosome_position: {snp}",
                RuntimeWarning,
                stacklevel=2,
            )
            continue
        chromosome = re.sub(r"(?i)^chr", "", match.group(1))
        positions.setdefault(chromosome, set()).add(int(match.group(2)))
    return positions


def _chunk_highlight_mask(
    chunk: pd.DataFrame,
    highlight_positions: Mapping[str, set[int]],
) -> np.ndarray:
    highlighted = np.zeros(len(chunk), dtype=bool)
    if not highlight_positions:
        return highlighted
    chromosome_values = chunk["chromosome"].to_numpy(dtype=str)
    position_values = chunk["position"].to_numpy(dtype=np.int64)
    for chromosome, positions in highlight_positions.items():
        chromosome_mask = chromosome_values == str(chromosome)
        if chromosome_mask.any():
            highlighted |= chromosome_mask & np.isin(position_values, list(positions))
    return highlighted


def plot_manhattan(
    gwas_tsv: str | Path,
    output_path: str | Path,
    *,
    shap_tsv: str | Path | None = None,
    highlight_metric: str = "abs_SHAP_b",
    highlight_top_n: int = 4000,
    chr_col: str = "chr",
    pos_col: str = "ps",
    p_col: str = "p_wald",
    max_points: int = 300_000,
    chunksize: int = 250_000,
    seed: int = 42,
    dpi: int = 300,
) -> tuple[Path, dict[str, int | float]]:
    """Create a memory-bounded Manhattan plot with optional SHAP highlights.

    The GWAS file is read twice in chunks. Pass 1 derives the valid test count,
    chromosome extents and Bonferroni thresholds. Pass 2 deterministically
    samples background points while always retaining significant and highlighted
    SNPs. This keeps the plot responsive for multi-million-row association files.
    """
    if max_points < 1:
        raise ValueError("max_points must be at least 1")
    if chunksize < 1:
        raise ValueError("chunksize must be at least 1")

    source = Path(gwas_tsv).expanduser().resolve()
    required_columns = (chr_col, pos_col, p_col)
    n_tests = 0
    chromosome_max: dict[str, float] = {}

    for raw_chunk in _gwas_chunks(source, required_columns, chunksize):
        chunk = _clean_gwas_chunk(raw_chunk, chr_col, pos_col, p_col)
        n_tests += len(chunk)
        for chromosome, maximum in chunk.groupby("chromosome")["position"].max().items():
            chromosome_max[str(chromosome)] = max(
                chromosome_max.get(str(chromosome), 0.0),
                float(maximum),
            )

    if n_tests == 0:
        raise ValueError("GWAS file contains no valid rows with 0 < p <= 1.")

    highlight_positions = _highlight_positions(shap_tsv, highlight_metric, highlight_top_n)
    bonferroni_005 = 0.05 / n_tests
    bonferroni_001 = 0.01 / n_tests
    sample_probability = min(1.0, max_points / n_tests)
    rng = np.random.default_rng(seed)
    retained: list[pd.DataFrame] = []

    for raw_chunk in _gwas_chunks(source, required_columns, chunksize):
        chunk = _clean_gwas_chunk(raw_chunk, chr_col, pos_col, p_col)
        if chunk.empty:
            continue
        highlight_mask = _chunk_highlight_mask(chunk, highlight_positions)
        significant_mask = chunk["p_value"].to_numpy(dtype=float) <= bonferroni_005
        sample_mask = rng.random(len(chunk)) < sample_probability
        keep = sample_mask | significant_mask | highlight_mask
        selected = chunk.loc[keep].copy()
        selected["highlight"] = highlight_mask[keep]
        retained.append(selected)

    if not retained:
        raise ValueError("No GWAS points were retained for plotting.")
    plotted = pd.concat(retained, ignore_index=True)

    chromosome_order = sorted(chromosome_max, key=_natural_chromosome_key)
    largest_chromosome = max(chromosome_max.values())
    gap = largest_chromosome * 0.025
    offsets: dict[str, float] = {}
    centers: dict[str, float] = {}
    running_offset = 0.0
    for chromosome in chromosome_order:
        offsets[chromosome] = running_offset
        centers[chromosome] = running_offset + chromosome_max[chromosome] / 2.0
        running_offset += chromosome_max[chromosome] + gap

    plotted["x"] = (
        plotted["position"].to_numpy(dtype=float)
        + plotted["chromosome"].map(offsets).to_numpy(dtype=float)
    )
    plotted["minus_log10_p"] = -np.log10(plotted["p_value"].to_numpy(dtype=float))

    fig, ax = plt.subplots(figsize=(14.5, 6.8), constrained_layout=True)
    for index, chromosome in enumerate(chromosome_order):
        chromosome_data = plotted.loc[plotted["chromosome"] == chromosome]
        if chromosome_data.empty:
            continue
        ax.scatter(
            chromosome_data["x"],
            chromosome_data["minus_log10_p"],
            s=4,
            color=CHR_COLORS[index % 2],
            alpha=0.62,
            linewidths=0,
            rasterized=True,
        )

    highlighted = plotted.loc[plotted["highlight"]]
    if not highlighted.empty:
        ax.scatter(
            highlighted["x"],
            highlighted["minus_log10_p"],
            s=11,
            color=RED,
            alpha=0.95,
            linewidths=0,
            rasterized=True,
            label=f"Top {highlight_top_n:,} by {_metric_label(highlight_metric)}",
            zorder=4,
        )

    threshold_005_y = -math.log10(bonferroni_005)
    threshold_001_y = -math.log10(bonferroni_001)
    ax.axhline(threshold_005_y, color=INK, linewidth=1.0, linestyle="-", label="0.05 / N")
    ax.axhline(threshold_001_y, color=MUTED, linewidth=1.0, linestyle="--", label="0.01 / N")

    ax.set_xticks([centers[chromosome] for chromosome in chromosome_order])
    ax.set_xticklabels(chromosome_order)
    ax.set_xlabel("Chromosome")
    ax.set_ylabel(r"$-\log_{10}(p)$")
    ax.set_title("GWAS Manhattan plot", loc="left", fontsize=15, color=INK, pad=34)
    ax.text(
        0,
        1.012,
        f"{n_tests:,} valid tests · {len(plotted):,} points rendered · "
        "Bonferroni thresholds derived from the input",
        transform=ax.transAxes,
        fontsize=9.5,
        color=MUTED,
        va="bottom",
    )
    ax.yaxis.grid(True, color=GRID, linewidth=0.75)
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(axis="x", length=0, colors=INK)
    ax.tick_params(axis="y", colors=MUTED)
    ax.legend(frameon=False, loc="upper left", ncol=3, fontsize=9)
    ax.margins(x=0.005)

    output = _ensure_output_path(output_path)
    fig.savefig(output, dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)

    summary: dict[str, int | float] = {
        "valid_tests": int(n_tests),
        "rendered_points": int(len(plotted)),
        "highlighted_points": int(len(highlighted)),
        "bonferroni_0.05": float(bonferroni_005),
        "bonferroni_0.01": float(bonferroni_001),
    }
    return output, summary


def _add_common_shap_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--shap", required=True, type=Path, help="SHAP importance TSV")
    parser.add_argument("--top-n", type=int, default=10, help="Number of SNPs to show")
    parser.add_argument("--dpi", type=int, default=300, help="Output resolution")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Create GenoPhe3D SHAP and GWAS figures with Python/Matplotlib."
    )
    commands = parser.add_subparsers(dest="command", required=True)

    heatmap = commands.add_parser("heatmap", help="Create the SHAP heatmap")
    _add_common_shap_arguments(heatmap)
    heatmap.set_defaults(top_n=11)
    heatmap.add_argument("--output", required=True, type=Path)
    heatmap.add_argument("--rank-by", choices=SHAP_METRICS, default="abs_SHAP_b")
    heatmap.add_argument("--scale", choices=("column", "global", "none"), default="column")

    bar = commands.add_parser("bar", help="Create the SHAP top-N bar chart")
    _add_common_shap_arguments(bar)
    bar.add_argument("--output", required=True, type=Path)
    bar.add_argument("--metric", choices=SHAP_METRICS, default="abs_SHAP_overall")
    bar.add_argument("--normalize", action="store_true", help="Divide values by the maximum")

    manhattan = commands.add_parser("manhattan", help="Create the GWAS Manhattan plot")
    manhattan.add_argument("--gwas", required=True, type=Path, help="GWAS association TSV")
    manhattan.add_argument("--output", required=True, type=Path)
    manhattan.add_argument("--shap", type=Path, help="Optional SHAP table for highlights")
    manhattan.add_argument("--highlight-metric", choices=SHAP_METRICS, default="abs_SHAP_b")
    manhattan.add_argument("--highlight-top-n", type=int, default=4000)
    manhattan.add_argument("--chr-col", default="chr")
    manhattan.add_argument("--pos-col", default="ps")
    manhattan.add_argument("--p-col", default="p_wald")
    manhattan.add_argument("--max-points", type=int, default=300_000)
    manhattan.add_argument("--chunksize", type=int, default=250_000)
    manhattan.add_argument("--seed", type=int, default=42)
    manhattan.add_argument("--dpi", type=int, default=300)

    all_plots = commands.add_parser("all", help="Create all three figures")
    all_plots.add_argument("--shap", required=True, type=Path)
    all_plots.add_argument("--gwas", required=True, type=Path)
    all_plots.add_argument("--out-dir", required=True, type=Path)
    all_plots.add_argument("--heatmap-rank-by", choices=SHAP_METRICS, default="abs_SHAP_b")
    all_plots.add_argument("--heatmap-top-n", type=int, default=11)
    all_plots.add_argument("--heatmap-scale", choices=("column", "global", "none"), default="column")
    all_plots.add_argument("--bar-metric", choices=SHAP_METRICS, default="abs_SHAP_overall")
    all_plots.add_argument("--bar-top-n", type=int, default=10)
    all_plots.add_argument("--bar-normalize", action="store_true")
    all_plots.add_argument("--highlight-metric", choices=SHAP_METRICS, default="abs_SHAP_b")
    all_plots.add_argument("--highlight-top-n", type=int, default=4000)
    all_plots.add_argument("--chr-col", default="chr")
    all_plots.add_argument("--pos-col", default="ps")
    all_plots.add_argument("--p-col", default="p_wald")
    all_plots.add_argument("--max-points", type=int, default=300_000)
    all_plots.add_argument("--chunksize", type=int, default=250_000)
    all_plots.add_argument("--seed", type=int, default=42)
    all_plots.add_argument("--dpi", type=int, default=300)
    return parser


def main() -> None:
    args = build_parser().parse_args()
    outputs: list[str] = []
    metadata: dict[str, object] = {}

    if args.command == "heatmap":
        _progress.stage(STEP, "绘制 SHAP 贡献热图…")
        output = plot_shap_heatmap(
            args.shap,
            args.output,
            rank_by=args.rank_by,
            top_n=args.top_n,
            scale=args.scale,
            dpi=args.dpi,
        )
        outputs.append(str(output))
        _progress.progress(STEP, 1, 1, "SHAP 贡献热图完成", phase="plot")
    elif args.command == "bar":
        _progress.stage(STEP, "绘制 Top SNP 柱状图…")
        output = plot_shap_bar(
            args.shap,
            args.output,
            metric=args.metric,
            top_n=args.top_n,
            normalize=args.normalize,
            dpi=args.dpi,
        )
        outputs.append(str(output))
        _progress.progress(STEP, 1, 1, "Top SNP 柱状图完成", phase="plot")
    elif args.command == "manhattan":
        _progress.stage(STEP, "绘制 GWAS Manhattan 图（分块读取关联结果）…")
        output, summary = plot_manhattan(
            args.gwas,
            args.output,
            shap_tsv=args.shap,
            highlight_metric=args.highlight_metric,
            highlight_top_n=args.highlight_top_n,
            chr_col=args.chr_col,
            pos_col=args.pos_col,
            p_col=args.p_col,
            max_points=args.max_points,
            chunksize=args.chunksize,
            seed=args.seed,
            dpi=args.dpi,
        )
        outputs.append(str(output))
        metadata["manhattan"] = summary
    elif args.command == "all":
        out_dir = args.out_dir.expanduser().resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        _progress.progress(STEP, 0, 3, "绘制 SHAP 贡献热图…", phase="plot")
        outputs.append(
            str(
                plot_shap_heatmap(
                    args.shap,
                    out_dir / "shap_heatmap.png",
                    rank_by=args.heatmap_rank_by,
                    top_n=args.heatmap_top_n,
                    scale=args.heatmap_scale,
                    dpi=args.dpi,
                )
            )
        )
        _progress.progress(STEP, 1, 3, "SHAP 贡献热图完成", phase="plot")
        _progress.progress(STEP, 1, 3, "绘制 Top SNP 柱状图…", phase="plot")
        outputs.append(
            str(
                plot_shap_bar(
                    args.shap,
                    out_dir / "shap_bar.png",
                    metric=args.bar_metric,
                    top_n=args.bar_top_n,
                    normalize=args.bar_normalize,
                    dpi=args.dpi,
                )
            )
        )
        _progress.progress(STEP, 2, 3, "Top SNP 柱状图完成", phase="plot")
        _progress.stage(STEP, "绘制 GWAS Manhattan 图（分块读取关联结果）…")
        manhattan_output, summary = plot_manhattan(
            args.gwas,
            out_dir / "manhattan.png",
            shap_tsv=args.shap,
            highlight_metric=args.highlight_metric,
            highlight_top_n=args.highlight_top_n,
            chr_col=args.chr_col,
            pos_col=args.pos_col,
            p_col=args.p_col,
            max_points=args.max_points,
            chunksize=args.chunksize,
            seed=args.seed,
            dpi=args.dpi,
        )
        outputs.append(str(manhattan_output))
        metadata["manhattan"] = summary
        _progress.progress(STEP, 3, 3, "GWAS Manhattan 图完成", phase="plot")

    _progress.result(STEP, outputs=outputs, metadata=metadata)
    print(
        json.dumps(
            {"status": "ok", "outputs": outputs, "metadata": metadata},
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 - 让界面显示可读原因
        import traceback

        traceback.print_exc()
        _progress.fail(STEP, f"{type(exc).__name__}: {exc}")
        raise SystemExit(1) from exc
