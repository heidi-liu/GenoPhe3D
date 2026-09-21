#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import sys
import glob
import cv2
import numpy as np
import csv
import argparse
from typing import List, Tuple, Optional
from ultralytics import YOLO

try:  # 作为包的一部分运行时（python -m genophe3d.pipeline.segmentation_yolo）
    from genophe3d.pipeline import progress as _progress
except ImportError:  # pragma: no cover - 直接运行脚本时兜底
    _ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)
    from genophe3d.pipeline import progress as _progress

STEP = 1

# -----------------------------
# 常量
# -----------------------------
MASK_BG_COLOR = (255, 255, 255)   # 抠图背景填充（BGR）——统一白色（各部位 only.png 仍保持白底）
PATTERN_EXCLUDE_TOL = 25.0        # 斑纹主色统计时，排除接近底色的容忍度（BGR 欧氏距离）


# -----------------------------
# 参数
# -----------------------------
def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="abalone_seg_cli.py",
        description=(
            "对输入目录中的鲍鱼足部照片进行语义分割：\n"
            "  - 模型A（3部位）：pedalsole, pedal_margins, epipodium\n"
            "  - 模型B（斑纹）：patterns\n"
            "\n"
            "同一张图内部：deep(深色斑纹) + light(浅色斑纹) 分离：\n"
            "  - deep：老逻辑 k=2 + 简单纹理翻转\n"
            "  - light：新逻辑 k=3 + merge + 纹理约束 + seed保护 + 可选翻转\n"
            "\n"
            "输出：各区域抠图、颜色方块、面积与占比 CSV。\n"
            "新增：输出整只鲍鱼(full mask) + 彩色抠图(full keep: 内彩色、外黑)\n"
        ),
        formatter_class=argparse.RawTextHelpFormatter
    )

    # 输入 / 输出 / 模型
    parser.add_argument("-i", "--input-dir", required=True, help="输入图片目录或单张图片路径")
    parser.add_argument("--input-type", choices=["auto", "dir", "file"], default="auto",
                        help="输入类型：dir/file/auto（默认 auto）")
    parser.add_argument("-o", "--output-dir", required=True, help="输出目录（自动创建）")
    parser.add_argument("--model-3parts", required=True, help="模型A（3部位）权重路径")
    parser.add_argument("--model-pattern", required=True, help="模型B（斑纹）权重路径")

    # 文件匹配
    parser.add_argument("--pattern", default="*-2", help='文件名主模式（不含扩展名），默认 "*-2"')
    parser.add_argument("--ext", nargs="+", default=["jpg", "jpeg", "png"], help="扩展名列表（不带点）")
    parser.add_argument("--recursive", action="store_true", help="递归扫描子目录（默认关闭）")

    # 推理
    parser.add_argument("--conf", type=float, default=0.25, help="3parts 模型 conf，默认 0.25")
    parser.add_argument("--pattern-conf", type=float, default=0.20,
                        help="patterns 模型 conf，默认 0.20（浅斑纹建议更低，比如 0.12~0.18）")
    parser.add_argument("--iou", type=float, default=0.7, help="NMS IoU，默认 0.7")
    parser.add_argument("--device", default=None, help='推理设备，如 "0"/"cpu"，默认自动')

    # 输出
    parser.add_argument("--csv-name", default="region_data.csv", help="输出 CSV 名称")
    parser.add_argument("--csv-append", action="store_true", help="CSV 追加（默认覆盖）")
    parser.add_argument("--patch-size", type=int, default=100, help="颜色方块边长像素，默认 100")

    # 主色统计
    parser.add_argument("--brightness-threshold", type=int, default=25, help="过滤极暗像素阈值，0=不过滤")
    parser.add_argument("--color-bin-size", type=int, default=16, help="颜色分箱大小（每通道）")

    # =============================
    # 关键：同一张图内 deep/light
    # =============================
    parser.add_argument("--pattern-mode", choices=["split", "deep", "light"], default="split",
                        help="斑纹策略：split(同图深浅分离，默认) / deep(只跑深色逻辑) / light(只跑浅色逻辑)")

    # split 时：用 Lab L 通道阈值把 patterns 分成 deep/light
    parser.add_argument("--deep-delta-L", type=float, default=8.0,
                        help="deep 判定阈值：L < median(L_nonpattern) - deep_delta_L 视为深色，默认 8")

    # -------- deep（老逻辑）参数 --------
    parser.add_argument("--deep-k", type=int, default=2, help="deep 逻辑 kmeans k，默认 2")
    parser.add_argument("--deep-texture-ratio", type=float, default=1.10,
                        help="deep 简单翻转阈值：nonpattern_std > pattern_std*ratio 则翻转，默认 1.10")
    parser.add_argument("--deep-flip-min-pixels", type=int, default=300,
                        help="deep 翻转最小像素阈值，默认 300")

    # ★ 新增：deep 颜色取法（默认取“第二黑”）
    parser.add_argument("--deep-color-mode", choices=["dominant", "nth_darkest"], default="nth_darkest",
                        help="deep 颜色取法：dominant(原主色) / nth_darkest(按黑度取第N名)，默认 nth_darkest")
    parser.add_argument("--deep-color-rank", type=int, default=2,
                        help="deep-color-mode=nth_darkest 时，取第几黑（1=最黑，2=第二黑），默认 2")
    parser.add_argument("--deep-min-bin-pixels", type=int, default=80,
                        help="deep-color-mode=nth_darkest 时，每个颜色bin至少多少像素才算候选，默认 80（防止噪点/阴影）")

    # -------- light（新逻辑）参数 --------
    parser.add_argument("--light-kmeans-k", type=int, default=3,
                        help="light 逻辑 kmeans k，默认 3")
    parser.add_argument("--light-merge-dist", type=float, default=12.0,
                        help="light 合并簇的 Lab 中心距离阈值，默认 12")
    parser.add_argument("--light-keep-min-component", type=int, default=200,
                        help="light patterns 连通域最小面积，默认 200")
    parser.add_argument("--light-enable-texture-flip", action="store_true",
                        help="light 可选翻转（默认关闭；如果你发现经常选反再开）")
    parser.add_argument("--light-texture-ratio", type=float, default=1.08,
                        help="light 翻转阈值：nonpattern_std > pattern_std*ratio 则翻转，默认 1.08")
    parser.add_argument("--light-flip-min-pixels", type=int, default=500,
                        help="light 翻转最小像素阈值，默认 500")
    parser.add_argument("--light-seed-agree-thresh", type=float, default=0.35,
                        help="light seed重叠 >= 该值则不允许翻转，默认 0.35")

    return parser.parse_args()


# -----------------------------
# IO & 模型
# -----------------------------
def ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def collect_images(input_path: str, pattern: str, exts: List[str],
                   recursive: bool, input_type: str = "auto") -> List[str]:
    if input_type in ("auto", "file") and os.path.isfile(input_path):
        return [input_path]

    if input_type in ("auto", "dir") and os.path.isdir(input_path):
        paths: List[str] = []
        for ext in exts:
            if recursive:
                glob_pattern = os.path.join(input_path, "**", f"{pattern}.{ext}")
                paths.extend(glob.glob(glob_pattern, recursive=True))
            else:
                glob_pattern = os.path.join(input_path, f"{pattern}.{ext}")
                paths.extend(glob.glob(glob_pattern))
        return sorted({p for p in paths if os.path.isfile(p)})

    raise FileNotFoundError(
        f"Input path '{input_path}' 不存在或与 --input-type={input_type} 不匹配"
    )


def load_models(model_3parts_path: str, model_pattern_path: str) -> Tuple[YOLO, YOLO]:
    if not os.path.isfile(model_3parts_path):
        raise FileNotFoundError(f"3-parts model not found: {model_3parts_path}")
    if not os.path.isfile(model_pattern_path):
        raise FileNotFoundError(f"pattern model not found: {model_pattern_path}")

    print(f"[INFO] Loading 3-parts model: {model_3parts_path}")
    model_3 = YOLO(model_3parts_path)

    print(f"[INFO] Loading pattern model: {model_pattern_path}")
    model_p = YOLO(model_pattern_path)

    return model_3, model_p


def predict_masks(model: YOLO, img: np.ndarray, conf: float, iou: float,
                  device: Optional[str] = None):
    return model.predict(source=img, save=False, verbose=False, conf=conf, iou=iou, device=device)


def resize_mask_to_image(mask: np.ndarray, w: int, h: int) -> np.ndarray:
    if mask.dtype != np.uint8:
        mask = mask.astype(np.uint8)
    if mask.max() == 1:
        mask = (mask * 255).astype(np.uint8)
    up = cv2.resize(mask, (w, h), interpolation=cv2.INTER_NEAREST)
    return ((up > 0).astype(np.uint8) * 255)


# =============================
# full mask: 填孔洞 + 外轮廓 union
# =============================
def _fill_holes(mask255: np.ndarray) -> np.ndarray:
    """
    填充二值mask内部孔洞（255=前景，0=背景）
    """
    m = (mask255 > 0).astype(np.uint8) * 255
    inv = cv2.bitwise_not(m)  # 外部背景=255，前景=0
    h, w = inv.shape[:2]
    flood = inv.copy()
    ffmask = np.zeros((h + 2, w + 2), np.uint8)
    cv2.floodFill(flood, ffmask, seedPoint=(0, 0), newVal=0)
    holes = (flood == 255)
    m[holes] = 255
    return m


def build_full_abalone_mask(
    pedalsole_mask: np.ndarray,
    pedal_margins_mask: np.ndarray,
    epipodium_mask: np.ndarray,
    source: str = "union",          # "epipodium" or "union"
    close_ksize: int = 7,
    close_iter: int = 1,
    fill_holes: bool = True,
) -> np.ndarray:
    """
    构建“整只鲍鱼/足部”外轮廓mask，用于彩色抠图
    返回：uint8 (H,W), 0/255
    """
    if source not in ("epipodium", "union"):
        raise ValueError("source must be 'epipodium' or 'union'")

    if source == "epipodium":
        m = (epipodium_mask > 0).astype(np.uint8) * 255
    else:
        m = (((epipodium_mask > 0) | (pedalsole_mask > 0) | (pedal_margins_mask > 0)).astype(np.uint8) * 255)

    # 闭运算：补裂缝
    if close_ksize and close_ksize >= 3:
        k = int(close_ksize)
        if k % 2 == 0:
            k += 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, kernel, iterations=int(max(1, close_iter)))

    # 填孔洞
    if fill_holes:
        m = _fill_holes(m)

    return m


# ✅ 按你要求：彩色抠图（内彩色、外黑色）
def save_full_abalone_keep_inside_white_outside(
    img_bgr: np.ndarray,
    full_mask: np.ndarray,
    full_keep_path: str,
    outside_color_bgr: Tuple[int, int, int] = (0, 0, 0),
) -> None:
    """
    彩色抠图：
    - mask 内（鲍鱼区域）= 原图彩色
    - mask 外（背景）    = outside_color_bgr（默认黑色）
    """
    if img_bgr is None or img_bgr.size == 0:
        print(f"  [WARN] empty image for: {full_keep_path}")
        return

    m = (full_mask > 0)
    out = np.zeros_like(img_bgr, dtype=np.uint8)
    out[:] = outside_color_bgr
    out[m] = img_bgr[m]

    ok = cv2.imwrite(full_keep_path, out)
    if not ok:
        print(f"  [WARN] cv2.imwrite failed: {full_keep_path}")


# -----------------------------
# 输出工具：抠图 & 颜色块
# -----------------------------
def save_color_patch(bgr: Tuple[int, int, int], patch_size: int, out_path: str) -> None:
    patch = np.zeros((patch_size, patch_size, 3), dtype=np.uint8)
    patch[:] = bgr
    ok = cv2.imwrite(out_path, patch)
    if not ok:
        print(f"  [WARN] cv2.imwrite failed: {out_path}")


def save_only_region(image_bgr: np.ndarray, mask_gray: np.ndarray, out_path: str) -> np.ndarray:
    isolated = np.zeros_like(image_bgr, dtype=np.uint8)
    isolated[:] = MASK_BG_COLOR
    m = mask_gray > 0
    isolated[m] = image_bgr[m]
    ok = cv2.imwrite(out_path, isolated)
    if not ok:
        print(f"  [WARN] cv2.imwrite failed: {out_path}")
    return isolated


def dominant_color_from_isolated(
    isolated_bgr: np.ndarray,
    brightness_threshold: int = 25,
    bin_size: int = 16,
    exclude_color_bgr: Optional[Tuple[int, int, int]] = None,
    exclude_tol: float = PATTERN_EXCLUDE_TOL
) -> Tuple[int, str]:
    bg_b, bg_g, bg_r = MASK_BG_COLOR
    is_bg = (
        (isolated_bgr[:, :, 0] == bg_b) &
        (isolated_bgr[:, :, 1] == bg_g) &
        (isolated_bgr[:, :, 2] == bg_r)
    )
    valid = ~is_bg
    area = int(np.count_nonzero(valid))
    if area == 0:
        return 0, "#000000"

    pixels = isolated_bgr[valid].astype(np.float32)

    # 排除接近底色（用于 patterns 主色更稳）
    pixels2 = pixels
    if exclude_color_bgr is not None:
        center = np.array(exclude_color_bgr, dtype=np.float32).reshape(1, 3)
        diff = pixels - center
        dist2 = np.sum(diff * diff, axis=1)
        keep = dist2 > (exclude_tol * exclude_tol)
        pixels2 = pixels[keep] if np.any(keep) else pixels

    brightness = 0.114 * pixels2[:, 0] + 0.587 * pixels2[:, 1] + 0.299 * pixels2[:, 2]
    if brightness_threshold > 0:
        bright_mask = brightness >= brightness_threshold
    else:
        bright_mask = np.ones_like(brightness, dtype=bool)

    pixels_for_color = pixels2[bright_mask] if np.any(bright_mask) else pixels2
    if pixels_for_color.size == 0:
        return area, "#000000"

    bins = (pixels_for_color // bin_size).astype(int)
    keys = bins[:, 0] * 256 * 256 + bins[:, 1] * 256 + bins[:, 2]
    uniq_bins, counts = np.unique(keys, return_counts=True)
    main_bin = uniq_bins[np.argmax(counts)]
    main_pixels = pixels_for_color[keys == main_bin]
    mean_bgr = main_pixels.mean(axis=0)

    b, g, r = [int(round(c)) for c in mean_bgr]
    b = max(0, min(255, b))
    g = max(0, min(255, g))
    r = max(0, min(255, r))

    return area, f"#{r:02x}{g:02x}{b:02x}"


def mode_color_from_isolated(
    isolated_bgr: np.ndarray,
    brightness_threshold: int = 25,
    exclude_color_bgr: Optional[Tuple[int, int, int]] = None,
    exclude_tol: float = PATTERN_EXCLUDE_TOL
) -> Tuple[int, str]:
    bg_b, bg_g, bg_r = MASK_BG_COLOR
    is_bg = (
        (isolated_bgr[:, :, 0] == bg_b) &
        (isolated_bgr[:, :, 1] == bg_g) &
        (isolated_bgr[:, :, 2] == bg_r)
    )
    valid = ~is_bg
    area = int(np.count_nonzero(valid))
    if area == 0:
        return 0, "#000000"

    pixels = isolated_bgr[valid].astype(np.float32)

    pixels2 = pixels
    if exclude_color_bgr is not None:
        center = np.array(exclude_color_bgr, dtype=np.float32).reshape(1, 3)
        diff = pixels - center
        dist2 = np.sum(diff * diff, axis=1)
        keep = dist2 > (exclude_tol * exclude_tol)
        pixels2 = pixels[keep] if np.any(keep) else pixels

    brightness = 0.114 * pixels2[:, 0] + 0.587 * pixels2[:, 1] + 0.299 * pixels2[:, 2]
    if brightness_threshold > 0:
        bright_mask = brightness >= brightness_threshold
    else:
        bright_mask = np.ones_like(brightness, dtype=bool)

    pixels_for_color = pixels2[bright_mask] if np.any(bright_mask) else pixels2
    if pixels_for_color.size == 0:
        return area, "#000000"

    p = pixels_for_color.astype(np.uint8)
    keys = p[:, 0].astype(np.int32) * 256 * 256 + p[:, 1].astype(np.int32) * 256 + p[:, 2].astype(np.int32)
    uniq, counts = np.unique(keys, return_counts=True)
    k = int(uniq[np.argmax(counts)])
    b = (k // (256 * 256)) % 256
    g = (k // 256) % 256
    r = k % 256
    return area, f"#{r:02x}{g:02x}{b:02x}"


def nth_darkest_color_from_isolated(
    isolated_bgr: np.ndarray,
    dark_rank: int = 2,
    brightness_threshold: int = 25,
    bin_size: int = 16,
    exclude_color_bgr: Optional[Tuple[int, int, int]] = None,
    exclude_tol: float = PATTERN_EXCLUDE_TOL,
    min_bin_pixels: int = 80,
    fallback_to_dominant: bool = True,
) -> Tuple[int, str]:
    bg_b, bg_g, bg_r = MASK_BG_COLOR
    is_bg = (
        (isolated_bgr[:, :, 0] == bg_b) &
        (isolated_bgr[:, :, 1] == bg_g) &
        (isolated_bgr[:, :, 2] == bg_r)
    )
    valid = ~is_bg
    area = int(np.count_nonzero(valid))
    if area == 0:
        return 0, "#000000"

    pixels = isolated_bgr[valid].astype(np.float32)

    pixels2 = pixels
    if exclude_color_bgr is not None:
        center = np.array(exclude_color_bgr, dtype=np.float32).reshape(1, 3)
        diff = pixels - center
        dist2 = np.sum(diff * diff, axis=1)
        keep = dist2 > (exclude_tol * exclude_tol)
        pixels2 = pixels[keep] if np.any(keep) else pixels

    brightness = 0.114 * pixels2[:, 0] + 0.587 * pixels2[:, 1] + 0.299 * pixels2[:, 2]
    if brightness_threshold > 0:
        bright_mask = brightness >= brightness_threshold
    else:
        bright_mask = np.ones_like(brightness, dtype=bool)

    pixels_for_color = pixels2[bright_mask] if np.any(bright_mask) else pixels2
    if pixels_for_color.size == 0:
        return area, "#000000"

    bins = (pixels_for_color // bin_size).astype(int)
    keys = bins[:, 0] * 256 * 256 + bins[:, 1] * 256 + bins[:, 2]
    uniq_bins, counts = np.unique(keys, return_counts=True)

    cand = []
    for k, cnt in zip(uniq_bins, counts):
        cnt = int(cnt)
        if cnt < int(min_bin_pixels):
            continue
        m = keys == k
        mean_bgr = pixels_for_color[m].mean(axis=0)
        b, g, r = [float(x) for x in mean_bgr]
        one = np.array([[[b, g, r]]], dtype=np.float32).astype(np.uint8)
        L = float(cv2.cvtColor(one, cv2.COLOR_BGR2LAB)[0, 0, 0])
        cand.append((L, cnt, int(round(b)), int(round(g)), int(round(r))))

    if len(cand) < 1:
        if fallback_to_dominant:
            _, hexcol = dominant_color_from_isolated(
                isolated_bgr,
                brightness_threshold=brightness_threshold,
                bin_size=bin_size,
                exclude_color_bgr=exclude_color_bgr,
                exclude_tol=exclude_tol
            )
            return area, hexcol
        return area, "#000000"

    cand.sort(key=lambda x: (x[0], -x[1]))
    rank = max(1, int(dark_rank))
    idx = max(0, min(len(cand) - 1, rank - 1))
    _, _, b, g, r = cand[idx]
    b = max(0, min(255, b))
    g = max(0, min(255, g))
    r = max(0, min(255, r))
    return area, f"#{r:02x}{g:02x}{b:02x}"


# -----------------------------
# 公共：纹理/连通域
# -----------------------------
def _keep_large_components(mask_255: np.ndarray, min_area: int) -> np.ndarray:
    if min_area <= 0:
        return mask_255
    m = (mask_255 > 0).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(m, connectivity=8)
    if n <= 1:
        return mask_255
    out = np.zeros_like(m, dtype=np.uint8)
    for i in range(1, n):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if area >= min_area:
            out[lab == i] = 1
    return (out * 255).astype(np.uint8)


def _texture_map_L(img_bgr: np.ndarray) -> np.ndarray:
    lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[:, :, 0]
    lap = cv2.Laplacian(L, cv2.CV_32F, ksize=3)
    tex = np.abs(lap)
    tex = cv2.GaussianBlur(tex, (0, 0), sigmaX=1.0)
    return tex


# -----------------------------
# deep（老逻辑）
# -----------------------------
def refine_pattern_deep_k2(
    epipodium_mask: np.ndarray,
    pattern_seed_mask: np.ndarray,
    img_bgr: np.ndarray,
    k: int = 2,
) -> np.ndarray:
    epi_bool = epipodium_mask > 0
    if not np.any(epi_bool):
        return np.zeros_like(epipodium_mask, dtype=np.uint8)

    img_lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab_pixels = img_lab[epi_bool]
    if lab_pixels.shape[0] < max(2, int(k)):
        out = np.zeros_like(epipodium_mask, dtype=np.uint8)
        out[(pattern_seed_mask > 0) & epi_bool] = 255
        return out

    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 1.0)
    _, labels, centers = cv2.kmeans(
        data=lab_pixels,
        K=int(k),
        bestLabels=None,
        criteria=criteria,
        attempts=3,
        flags=cv2.KMEANS_PP_CENTERS
    )
    labels = labels.flatten()

    label_img = np.full(epipodium_mask.shape, -1, dtype=np.int32)
    label_img[epi_bool] = labels

    seed_bool = (pattern_seed_mask > 0) & epi_bool
    if np.any(seed_bool):
        overlaps = []
        for c in range(int(k)):
            overlaps.append(int(np.logical_and(seed_bool, label_img == c).sum()))
        best_c = int(np.argmax(overlaps))
        if overlaps[best_c] < 10:
            L_vals = centers[:, 0]
            best_c = int(np.argmin(L_vals))
    else:
        L_vals = centers[:, 0]
        best_c = int(np.argmin(L_vals))

    out = np.zeros_like(epipodium_mask, dtype=np.uint8)
    out[label_img == best_c] = 255

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    out = cv2.morphologyEx(out, cv2.MORPH_CLOSE, kernel, iterations=1)
    return out


def fix_pattern_by_texture_basic(
    epipodium_mask: np.ndarray,
    pattern_mask: np.ndarray,
    img_bgr: np.ndarray,
    min_pixels: int = 300,
    ratio_thresh: float = 1.10,
) -> np.ndarray:
    epi_bool = epipodium_mask > 0
    if not np.any(epi_bool):
        return pattern_mask

    pat_bool = (pattern_mask > 0) & epi_bool
    non_bool = epi_bool & (~pat_bool)

    n_pat = int(np.count_nonzero(pat_bool))
    n_non = int(np.count_nonzero(non_bool))
    if n_pat < min_pixels or n_non < min_pixels:
        return pattern_mask

    lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[:, :, 0]

    std_pat = float(np.std(L[pat_bool]))
    std_non = float(np.std(L[non_bool]))

    if std_non > std_pat * ratio_thresh:
        fixed = np.zeros_like(pattern_mask, dtype=np.uint8)
        fixed[non_bool] = 255
        return fixed

    return pattern_mask


# -----------------------------
# light（新逻辑）
# -----------------------------
def refine_pattern_light_k3(
    epipodium_mask: np.ndarray,
    pattern_seed_mask: np.ndarray,
    img_bgr: np.ndarray,
    k: int = 3,
    merge_dist: float = 12.0,
    keep_min_component: int = 200,
) -> np.ndarray:
    epi_bool = epipodium_mask > 0
    if not np.any(epi_bool):
        return np.zeros_like(epipodium_mask, dtype=np.uint8)

    img_lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab_pixels = img_lab[epi_bool]
    if lab_pixels.shape[0] < max(2, int(k)):
        out = np.zeros_like(epipodium_mask, dtype=np.uint8)
        out[(pattern_seed_mask > 0) & epi_bool] = 255
        return out

    tex = _texture_map_L(img_bgr)
    tex_epi = tex[epi_bool]
    tex_mu = float(np.mean(tex_epi)) + 1e-6
    tex_sd = float(np.std(tex_epi)) + 1e-6
    tex_med = float(np.median(tex_epi))

    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 60, 0.8)
    _, labels, centers = cv2.kmeans(
        data=lab_pixels,
        K=int(k),
        bestLabels=None,
        criteria=criteria,
        attempts=4,
        flags=cv2.KMEANS_PP_CENTERS
    )
    labels = labels.flatten()

    label_img = np.full(epipodium_mask.shape, -1, dtype=np.int32)
    label_img[epi_bool] = labels

    seed_bool = (pattern_seed_mask > 0) & epi_bool
    seed_n = int(np.count_nonzero(seed_bool))

    cluster_info = []
    for c in range(int(k)):
        c_mask = (label_img == c)
        n_c = int(np.count_nonzero(c_mask))
        if n_c == 0:
            continue
        overlap = int(np.logical_and(seed_bool, c_mask).sum())
        overlap_ratio = overlap / (seed_n + 1e-6)
        tex_mean = float(np.mean(tex[c_mask]))
        tex_z = (tex_mean - tex_mu) / tex_sd
        score = 2.0 * overlap_ratio + 0.9 * tex_z
        cluster_info.append((score, c, overlap_ratio, tex_mean))

    if not cluster_info:
        out = np.zeros_like(epipodium_mask, dtype=np.uint8)
        out[seed_bool] = 255
        return out

    cluster_info.sort(key=lambda x: (-x[0], x[1]))
    _, best_c, _, _ = cluster_info[0]

    chosen = {int(best_c)}
    d = np.linalg.norm(centers - centers[best_c], axis=1)
    for _, c, _, tex_mean in cluster_info[1:]:
        if d[c] <= float(merge_dist) and tex_mean >= tex_med:
            chosen.add(int(c))

    out = np.zeros_like(epipodium_mask, dtype=np.uint8)
    for c in chosen:
        out[label_img == c] = 255

    if seed_n > 0:
        out[seed_bool] = 255

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    out = cv2.morphologyEx(out, cv2.MORPH_CLOSE, kernel, iterations=1)
    out = _keep_large_components(out, keep_min_component)
    return out


def fix_pattern_by_texture_flip_seed_protected(
    epipodium_mask: np.ndarray,
    pattern_mask: np.ndarray,
    pattern_seed_mask: np.ndarray,
    img_bgr: np.ndarray,
    min_pixels: int = 500,
    ratio_thresh: float = 1.08,
    seed_agree_thresh: float = 0.35,
) -> np.ndarray:
    epi_bool = epipodium_mask > 0
    if not np.any(epi_bool):
        return pattern_mask

    pat_bool = (pattern_mask > 0) & epi_bool
    non_bool = epi_bool & (~pat_bool)

    n_pat = int(np.count_nonzero(pat_bool))
    n_non = int(np.count_nonzero(non_bool))
    if n_pat < min_pixels or n_non < min_pixels:
        return pattern_mask

    seed_bool = (pattern_seed_mask > 0) & epi_bool
    seed_n = int(np.count_nonzero(seed_bool))
    if seed_n > 0:
        agree = int(np.logical_and(seed_bool, pat_bool).sum()) / (seed_n + 1e-6)
        if agree >= seed_agree_thresh:
            return pattern_mask

    lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[:, :, 0]
    std_pat = float(np.std(L[pat_bool]))
    std_non = float(np.std(L[non_bool]))

    if std_non > std_pat * ratio_thresh:
        fixed = np.zeros_like(pattern_mask, dtype=np.uint8)
        fixed[non_bool] = 255
        if seed_n > 0:
            fixed[seed_bool] = 255
        return fixed

    return pattern_mask


# -----------------------------
# split deep/light
# -----------------------------
def split_deep_light_by_L(
    epipodium_mask: np.ndarray,
    patterns_mask: np.ndarray,
    nonpattern_mask_for_baseline: np.ndarray,
    img_bgr: np.ndarray,
    deep_delta_L: float = 8.0
) -> Tuple[np.ndarray, np.ndarray]:
    epi_bool = epipodium_mask > 0
    if not np.any(epi_bool):
        z = np.zeros_like(patterns_mask, dtype=np.uint8)
        return z, z

    pat_bool = (patterns_mask > 0) & epi_bool

    lab = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[:, :, 0]

    base_bool = (nonpattern_mask_for_baseline > 0) & epi_bool
    if int(np.count_nonzero(base_bool)) < 200:
        base_bool = epi_bool & (~pat_bool)
    if int(np.count_nonzero(base_bool)) < 200:
        base_bool = epi_bool

    med_base = float(np.median(L[base_bool]))
    thresh = med_base - float(deep_delta_L)

    deep_bool = pat_bool & (L < thresh)
    light_bool = pat_bool & (~deep_bool)

    deep = (deep_bool.astype(np.uint8) * 255)
    light = (light_bool.astype(np.uint8) * 255)
    return deep, light


# -----------------------------
# 主流程：单张图片
# -----------------------------
def process_one_image(
    image_path: str,
    out_dir: str,
    model_3: YOLO,
    model_p: YOLO,
    conf_3: float,
    conf_pattern: float,
    iou: float,
    device: Optional[str],
    csv_writer: csv.writer,
    patch_size: int,
    brightness_threshold: int,
    color_bin_size: int,
    pattern_mode: str,
    deep_delta_L: float,
    deep_k: int,
    deep_texture_ratio: float,
    deep_flip_min_pixels: int,
    deep_color_mode: str,
    deep_color_rank: int,
    deep_min_bin_pixels: int,
    light_kmeans_k: int,
    light_merge_dist: float,
    light_keep_min_component: int,
    light_enable_texture_flip: bool,
    light_texture_ratio: float,
    light_flip_min_pixels: int,
    light_seed_agree_thresh: float,
) -> None:
    filename = os.path.basename(image_path)
    name_no_ext = os.path.splitext(filename)[0]
    print(f"[INFO] Processing: {filename}")

    img = cv2.imread(image_path)
    if img is None:
        print(f"[WARN] Failed to read image: {image_path}")
        return
    H, W = img.shape[:2]

    # -----------------------------
    # 3parts 推理
    # -----------------------------
    res3 = predict_masks(model_3, img, conf_3, iou, device)
    pedalsole_mask = np.zeros((H, W), dtype=np.uint8)
    pedal_margins_mask = np.zeros((H, W), dtype=np.uint8)
    epipodium_mask = np.zeros((H, W), dtype=np.uint8)

    if res3 and getattr(res3[0], "masks", None) is not None and res3[0].masks.data is not None:
        masks_3 = res3[0].masks.data.cpu().numpy().astype(np.uint8)
        classes_3 = res3[0].boxes.cls.cpu().numpy().astype(int)
        for idx, cid in enumerate(classes_3):
            m = resize_mask_to_image(masks_3[idx], W, H)
            if cid == 0:
                pedalsole_mask = np.where(m == 255, 255, pedalsole_mask).astype(np.uint8)
            elif cid == 1:
                pedal_margins_mask = np.where(m == 255, 255, pedal_margins_mask).astype(np.uint8)
            elif cid == 2:
                epipodium_mask = np.where(m == 255, 255, epipodium_mask).astype(np.uint8)
    else:
        print("  [WARN] 3-parts model found no masks.")

    # -----------------------------
    # ★ full mask + 彩色抠图（内彩色、外黑）
    # -----------------------------
    try:
        full_mask = build_full_abalone_mask(
            pedalsole_mask=pedalsole_mask,
            pedal_margins_mask=pedal_margins_mask,
            epipodium_mask=epipodium_mask,
            source="union",
            close_ksize=7,
            close_iter=1,
            fill_holes=True
        )

        full_mask_path = os.path.join(out_dir, f"{name_no_ext}_full_mask.png")
        ok1 = cv2.imwrite(full_mask_path, full_mask)
        if not ok1:
            print(f"  [WARN] cv2.imwrite failed: {full_mask_path}")

        full_keep_path = os.path.join(out_dir, f"{name_no_ext}_full_keep_inside_white_outside.png")
        save_full_abalone_keep_inside_white_outside(
            img_bgr=img,
            full_mask=full_mask,
            full_keep_path=full_keep_path,
            outside_color_bgr=(0, 0, 0),
        )

    except Exception as e:
        print(f"  [WARN] full mask export failed: {e}")

    # -----------------------------
    # patterns 推理（seed）
    # -----------------------------
    resp = predict_masks(model_p, img, conf_pattern, iou, device)
    patterns_seed = np.zeros((H, W), dtype=np.uint8)

    if resp and getattr(resp[0], "masks", None) is not None and resp[0].masks.data is not None:
        masks_p = resp[0].masks.data.cpu().numpy().astype(np.uint8)
        classes_p = resp[0].boxes.cls.cpu().numpy().astype(int)
        for idx, cid in enumerate(classes_p):
            if cid == 0:
                m = resize_mask_to_image(masks_p[idx], W, H)
                patterns_seed = np.where(m == 255, 255, patterns_seed).astype(np.uint8)
    else:
        print("  [WARN] pattern model found no masks.")

    # -----------------------------
    # 生成 patterns：deep / light / split
    # -----------------------------
    patterns_deep = np.zeros((H, W), dtype=np.uint8)
    patterns_light = np.zeros((H, W), dtype=np.uint8)

    if pattern_mode in ("deep", "split"):
        patterns_deep = refine_pattern_deep_k2(
            epipodium_mask=epipodium_mask,
            pattern_seed_mask=patterns_seed,
            img_bgr=img,
            k=int(deep_k),
        )
        patterns_deep = fix_pattern_by_texture_basic(
            epipodium_mask=epipodium_mask,
            pattern_mask=patterns_deep,
            img_bgr=img,
            min_pixels=int(deep_flip_min_pixels),
            ratio_thresh=float(deep_texture_ratio),
        )

    if pattern_mode in ("light", "split"):
        patterns_light = refine_pattern_light_k3(
            epipodium_mask=epipodium_mask,
            pattern_seed_mask=patterns_seed,
            img_bgr=img,
            k=int(light_kmeans_k),
            merge_dist=float(light_merge_dist),
            keep_min_component=int(light_keep_min_component),
        )
        if light_enable_texture_flip:
            patterns_light = fix_pattern_by_texture_flip_seed_protected(
                epipodium_mask=epipodium_mask,
                pattern_mask=patterns_light,
                pattern_seed_mask=patterns_seed,
                img_bgr=img,
                min_pixels=int(light_flip_min_pixels),
                ratio_thresh=float(light_texture_ratio),
                seed_agree_thresh=float(light_seed_agree_thresh),
            )

    if pattern_mode == "split":
        patterns_union = ((patterns_deep > 0) | (patterns_light > 0)).astype(np.uint8) * 255
        epipodium_nonpattern_base = (((epipodium_mask > 0) & (patterns_union == 0)).astype(np.uint8) * 255)

        deep_byL, light_byL = split_deep_light_by_L(
            epipodium_mask=epipodium_mask,
            patterns_mask=patterns_union,
            nonpattern_mask_for_baseline=epipodium_nonpattern_base,
            img_bgr=img,
            deep_delta_L=float(deep_delta_L)
        )

        patterns_deep = deep_byL.astype(np.uint8)
        patterns_light = light_byL.astype(np.uint8)
        patterns_light[(patterns_deep > 0)] = 0

    patterns_mask = (((patterns_deep > 0) | (patterns_light > 0)).astype(np.uint8) * 255).astype(np.uint8)

    epi_bin = (epipodium_mask > 0).astype(np.uint8)
    deep_bin = (patterns_deep > 0).astype(np.uint8)
    epipodium_nonpattern_mask = (((epi_bin == 1) & (deep_bin == 0)).astype(np.uint8) * 255).astype(np.uint8)

    # -----------------------------
    # 保存 & 颜色
    # -----------------------------
    def region_job(region_mask: np.ndarray, region_tag: str,
                   exclude_color_bgr: Optional[Tuple[int, int, int]] = None,
                   use_nth_darkest: bool = False,
                   dark_rank: int = 2,
                   min_bin_pixels: int = 80,
                   use_mode_color: bool = False) -> Tuple[int, str, Optional[Tuple[int, int, int]]]:
        out_path = os.path.join(out_dir, f"{name_no_ext}_{region_tag}_only.png")
        isolated = save_only_region(img, region_mask, out_path)

        if use_mode_color:
            area, color_hex = mode_color_from_isolated(
                isolated_bgr=isolated,
                brightness_threshold=int(brightness_threshold),
                exclude_color_bgr=exclude_color_bgr
            )
        elif use_nth_darkest:
            area, color_hex = nth_darkest_color_from_isolated(
                isolated_bgr=isolated,
                dark_rank=int(dark_rank),
                brightness_threshold=int(brightness_threshold),
                bin_size=int(color_bin_size),
                exclude_color_bgr=exclude_color_bgr,
                min_bin_pixels=int(min_bin_pixels),
            )
        else:
            area, color_hex = dominant_color_from_isolated(
                isolated,
                brightness_threshold=int(brightness_threshold),
                bin_size=int(color_bin_size),
                exclude_color_bgr=exclude_color_bgr
            )

        bgr_out = None
        if color_hex != "#000000":
            r = int(color_hex[1:3], 16)
            g = int(color_hex[3:5], 16)
            b = int(color_hex[5:7], 16)
            bgr_out = (b, g, r)
            save_color_patch(
                bgr_out, int(patch_size),
                os.path.join(out_dir, f"{name_no_ext}_{region_tag}_color_patch.png")
            )
        return area, color_hex, bgr_out

    area_pedalsole, color_pedalsole, _ = region_job(pedalsole_mask, "pedalsole")

    area_pedalm, color_pedalm, _ = region_job(
        pedal_margins_mask, "pedal_margins",
        use_mode_color=True
    )

    area_epi, color_epi, _ = region_job(epipodium_mask, "epipodium")
    area_non, color_non, nonpattern_bgr = region_job(epipodium_nonpattern_mask, "epipodium_nonpattern")

    area_pat, color_pat, _ = region_job(patterns_mask, "epipodium_pattern", exclude_color_bgr=nonpattern_bgr)

    use_nth = (deep_color_mode == "nth_darkest")
    area_deep, color_deep, _ = region_job(
        patterns_deep,
        "epipodium_pattern_deep",
        exclude_color_bgr=nonpattern_bgr,
        use_nth_darkest=use_nth,
        dark_rank=int(deep_color_rank),
        min_bin_pixels=int(deep_min_bin_pixels),
    )
    area_light, color_light, _ = region_job(
        patterns_light, "epipodium_pattern_light",
        exclude_color_bgr=nonpattern_bgr
    )

    pat_pct = (area_pat / area_epi * 100.0) if area_epi > 0 else 0.0
    non_pct = (area_non / area_epi * 100.0) if area_epi > 0 else 0.0
    deep_pct = (area_deep / area_epi * 100.0) if area_epi > 0 else 0.0
    light_pct = (area_light / area_epi * 100.0) if area_epi > 0 else 0.0

    csv_writer.writerow([
        filename,
        area_pedalsole, color_pedalsole,
        area_pedalm, color_pedalm,
        area_epi, color_epi,
        area_pat, color_pat, f"{pat_pct:.2f}",
        area_deep, color_deep, f"{deep_pct:.2f}",
        area_light, color_light, f"{light_pct:.2f}",
        area_non, color_non, f"{non_pct:.2f}",
    ])


# -----------------------------
# main
# -----------------------------
def main():
    args = parse_args()
    ensure_dir(args.output_dir)
    csv_path = os.path.join(args.output_dir, args.csv_name)

    images = collect_images(args.input_dir, args.pattern, args.ext, args.recursive, args.input_type)
    if not images:
        _progress.error_exit(
            STEP,
            f"在 {args.input_dir} 中没有匹配到图片（文件名模式 '{args.pattern}'，扩展名 {args.ext}）。"
            "请检查文件名是否以 -2 结尾、扩展名是否正确。",
        )

    _progress.stage(STEP, f"正在加载 YOLO 分割模型（共 {len(images)} 张图片）…")
    model_3, model_p = load_models(args.model_3parts, args.model_pattern)
    _progress.progress(STEP, 0, len(images), f"模型加载完成，共 {len(images)} 张图片待处理")

    header = [
        "image_name",
        "pedalsole_area", "pedalsole_color",
        "pedal_margins_area", "pedal_margins_color",
        "epipodium_area", "epipodium_color",
        "patterns_total_area", "patterns_total_color", "patterns_total_pct",
        "patterns_deep_area", "patterns_deep_color", "patterns_deep_pct",
        "patterns_light_area", "patterns_light_color", "patterns_light_pct",
        "epipodium_nonpattern_area", "epipodium_nonpattern_color", "nonpattern_pct",
    ]

    write_header = not (args.csv_append and os.path.exists(csv_path))
    # 必须显式 UTF-8：Windows 上默认用系统代码页（cp1252），图片名带中文时写入会抛
    # UnicodeEncodeError；而且读取端（core/dataio.py）是按 UTF-8 解这个表的。
    with open(csv_path, "a" if args.csv_append else "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if write_header:
            writer.writerow(header)

        failed_images: List[str] = []
        for index, img_path in enumerate(images, start=1):
            name = os.path.basename(img_path)
            try:
                process_one_image(
                    image_path=img_path,
                    out_dir=args.output_dir,
                    model_3=model_3,
                    model_p=model_p,
                    conf_3=args.conf,
                    conf_pattern=args.pattern_conf,
                    iou=args.iou,
                    device=args.device,
                    csv_writer=writer,
                    patch_size=args.patch_size,
                    brightness_threshold=args.brightness_threshold,
                    color_bin_size=args.color_bin_size,
                    pattern_mode=args.pattern_mode,
                    deep_delta_L=args.deep_delta_L,
                    deep_k=args.deep_k,
                    deep_texture_ratio=args.deep_texture_ratio,
                    deep_flip_min_pixels=args.deep_flip_min_pixels,
                    deep_color_mode=args.deep_color_mode,
                    deep_color_rank=args.deep_color_rank,
                    deep_min_bin_pixels=args.deep_min_bin_pixels,
                    light_kmeans_k=args.light_kmeans_k,
                    light_merge_dist=args.light_merge_dist,
                    light_keep_min_component=args.light_keep_min_component,
                    light_enable_texture_flip=args.light_enable_texture_flip,
                    light_texture_ratio=args.light_texture_ratio,
                    light_flip_min_pixels=args.light_flip_min_pixels,
                    light_seed_agree_thresh=args.light_seed_agree_thresh,
                )
            except Exception as e:
                failed_images.append(name)
                print(f"[ERROR] {name} failed: {e}")
            _progress.progress(
                STEP,
                index,
                len(images),
                f"{name}" + ("（失败）" if name in failed_images else ""),
            )

    print("\n[OK] All images processed.")
    print("[OK] Outputs dir:", args.output_dir)
    print("[OK] CSV saved to:", csv_path)
    _progress.result(
        STEP,
        outputs={"csv": csv_path, "output_dir": args.output_dir},
        images_total=len(images),
        processed=len(images) - len(failed_images),
        failed=len(failed_images),
        failed_images=failed_images,
        samples=[os.path.splitext(os.path.basename(p))[0] for p in images],
        csv_name=os.path.basename(csv_path),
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
        sys.exit(1)
