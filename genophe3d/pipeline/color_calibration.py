#!/usr/bin/env python3
# -*- coding: utf-8 -*-

# ---- Numpy 1.24+ 兼容旧版依赖 ----
import sys
import numpy as np
if not hasattr(np, "int"):     np.int = int
if not hasattr(np, "float"):   np.float = float
if not hasattr(np, "bool"):    np.bool = bool
if not hasattr(np, "object"):  np.object = object
if not hasattr(np, "complex"): np.complex = complex
if not hasattr(np, "str"):     np.str = str

"""
颜色校正一体化脚本（其它部位 model；唇边只用 real + RGB->特征 Huber；并对 L_rel 做 Huber 残差化）

规则：
- 其它部位（含 pedalsole 足底）：使用管线B（Huber 基线 + GBDT 残差，λ=1）+ 样本锚定（用足底 pred0 - real）
- 唇边 pedal_margins：不用 color-card、不用 GBDT
    1) HEX -> 物理 Lab0 + 其它 RGB/linearRGB/chroma 等特征（build_features 里已经做好）
    2) 仅用足底实测 real_sorted.txt 拟合多维 Huber： Real_sole_ch ≈ w0 + w' * feat(HEX_sole)
    3) 应用到唇边：margins_cal1_ch = w0 + w' * feat(HEX_margins)
    4) 样本锚定：用 affine/Huber 版 Δ（sole_cal1 - real_sole）
       - L 通道支持 shrink：margins_L_final0 = margins_L_cal1 - shrink * dL_aff
       - a/b 通道不 shrink：margins_a/b_final = margins_a/b_cal1 - da/db_aff
    5) 进一步稳定唇边相对差（更“去漂”）：
       L_rel = margins_L_final0 - sole_L_final_model
       用 Huber 拟合 k（无截距）：L_rel ≈ k*dL_aff
       L_rel_resid = L_rel - k*dL_aff
       margins_L_final_model := sole_L_final_model + L_rel_resid   (覆盖输出)
"""

import re
import argparse
from pathlib import Path

import pandas as pd
from scipy.stats import pearsonr, median_abs_deviation
from sklearn.linear_model import HuberRegressor
from sklearn.ensemble import GradientBoostingRegressor

try:  # 作为包的一部分运行时（python -m genophe3d.pipeline.color_calibration）
    from genophe3d.pipeline import progress as _progress
except ImportError:  # pragma: no cover - 直接运行脚本时兜底
    import os as _os
    import sys as _sys

    _ROOT = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
    if _ROOT not in _sys.path:
        _sys.path.insert(0, _ROOT)
    from genophe3d.pipeline import progress as _progress

STEP = 2


# ===================== 基础工具 =====================

def log(msg: str):
    print(msg, flush=True)

def read_table(path: Path) -> pd.DataFrame:
    # 兼容：tsv/csv/空格分隔
    return pd.read_csv(path, sep=r"\t|,|;|\s+", engine="python")

def normalize_hex_series(s: pd.Series) -> pd.Series:
    s = s.astype(str).str.strip()
    s = s.str.upper().str.replace("^([^#])", r"#\1", regex=True)
    s = s.str.replace(r"[^#0-9A-F]", "", regex=True)
    return s

def extract_sample_id(image_name: str) -> str:
    s = str(image_name)
    m = re.match(r"^([A-Za-z]+[0-9]+)", s)
    if m:
        return m.group(1)
    return re.split(r"[-\.]", s)[0]

def safe_num(x):
    return pd.to_numeric(x, errors="coerce")

def clip_lab(df: pd.DataFrame, L_cols, a_cols, b_cols):
    for c in L_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").clip(0, 100)
    for c in a_cols + b_cols:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").clip(-128, 127)
    return df

def corr(x, y):
    x = safe_num(x); y = safe_num(y)
    m = np.isfinite(x) & np.isfinite(y)
    if m.sum() < 3:
        return float("nan")
    return float(pearsonr(x[m], y[m])[0])


# ===================== 物理色彩：HEX → Lab + 特征 =====================

def hex2srgb(hex_str):
    h = str(hex_str).strip().lstrip("#")
    if len(h) != 6:
        raise ValueError(f"非法 HEX：{hex_str}")
    return np.array([int(h[i:i+2], 16) for i in (0, 2, 4)], dtype=float) / 255.0

def srgb2linear(c):
    a = 0.055
    c = np.asarray(c)
    return np.where(c <= 0.04045, c/12.92, ((c + a)/(1 + a))**2.4)

def linear_rgb2xyz(rgb_lin):
    R, G, B = rgb_lin
    X = 0.4124564*R + 0.3575761*G + 0.1804375*B
    Y = 0.2126729*R + 0.7151522*G + 0.0721750*B
    Z = 0.0193339*R + 0.1191920*G + 0.9503041*B
    return np.array([X, Y, Z])

def xyz2lab(XYZ):
    X, Y, Z = XYZ
    Xn, Yn, Zn = 0.95047, 1.0, 1.08883
    def f(t): return t**(1/3) if t > 0.008856 else 7.787*t + 16/116
    fx, fy, fz = f(X/Xn), f(Y/Yn), f(Z/Zn)
    L = 116*fy - 16
    a = 500*(fx - fy)
    b = 200*(fy - fz)
    return np.array([L, a, b])

def srgb_hex_to_physical_lab(hex_color):
    lin = srgb2linear(hex2srgb(hex_color))
    return xyz2lab(linear_rgb2xyz(lin))

def build_features(hex_series: pd.Series):
    """
    返回：
      feats: 用于回归的多维特征
      L0ab : 物理先验 Lab0
    """
    s = normalize_hex_series(hex_series)
    srgb = np.vstack(s.apply(hex2srgb))               # (N,3)
    lin  = np.apply_along_axis(srgb2linear, 1, srgb)  # (N,3)
    L0ab = np.vstack(s.apply(srgb_hex_to_physical_lab))

    R, G, B    = srgb[:, 0], srgb[:, 1], srgb[:, 2]
    RL, GL, BL = lin[:, 0],  lin[:, 1],  lin[:, 2]
    S          = (R + G + B).reshape(-1, 1)
    chroma     = srgb / (S + 1e-8)

    feats = np.column_stack([
        R, G, B, RL, GL, BL,
        R**2, G**2, B**2,
        RL**2, GL**2, BL**2,
        R*G, R*B, G*B,
        RL*GL, RL*BL, GL*BL,
        chroma,  # r,g,b
        L0ab     # L0,a0,b0
    ])
    return feats, L0ab


# ===================== Huber / affine 拟合工具 =====================

def robust_fit_slope_no_intercept(x, y):
    """
    拟合 y ≈ k*x（无截距），优先用 Huber(fit_intercept=False)；
    点太少则退化为最小二乘 k = (x'y)/(x'x)
    """
    x = np.asarray(x).reshape(-1, 1)
    y = np.asarray(y)
    m = np.isfinite(x[:, 0]) & np.isfinite(y)
    x_m, y_m = x[m, 0], y[m]
    if m.sum() < 10:
        denom = float(np.dot(x_m, x_m))
        if denom < 1e-12:
            return 0.0
        return float(np.dot(x_m, y_m) / denom)

    hub = HuberRegressor(epsilon=1.35, fit_intercept=False)
    hub.fit(x[m], y[m])
    return float(hub.coef_[0])

def robust_fit_huber_multi(X, y):
    """
    多维 Huber：y ≈ w0 + w'X
    点太少退化为最小二乘
    """
    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=float)

    m = np.all(np.isfinite(X), axis=1) & np.isfinite(y)
    X_m, y_m = X[m], y[m]

    if X_m.shape[0] < 15:
        A = np.column_stack([np.ones(X_m.shape[0]), X_m])
        coef = np.linalg.lstsq(A, y_m, rcond=None)[0]
        intercept, w = float(coef[0]), coef[1:]
        return intercept, w

    hub = HuberRegressor(epsilon=1.35)
    hub.fit(X_m, y_m)
    return float(hub.intercept_), np.asarray(hub.coef_, dtype=float)

def predict_huber_multi(intercept, w, X):
    X = np.asarray(X, dtype=float)
    return intercept + X @ w


# ===================== 管线B：HEX → Lab（物理先验 + Huber + GBDT） =====================

def fit_channel_model(L0ab_real, y_real, X_real,
                      L0ab_card, y_card, X_card,
                      card_weight_L=0.3, card_weight_ab=0.2, idx=0):
    """
    y ≈ huber(L0) + gbdt(X)
    预测：base + λ * resid
    """
    if idx == 0:  # L*
        w_card = card_weight_L
        gb_params = dict(
            loss="huber", alpha=0.90,
            n_estimators=1000, learning_rate=0.03,
            max_depth=5, min_samples_leaf=6,
            subsample=0.75, random_state=42
        )
    else:         # a* 与 b*
        w_card = card_weight_ab
        gb_params = dict(
            loss="huber", alpha=0.90,
            n_estimators=800, learning_rate=0.03,
            max_depth=4, min_samples_leaf=8,
            subsample=0.75, random_state=42
        )

    # Huber 基线（仅用足底实测）
    base_real = L0ab_real[:, idx].reshape(-1, 1)
    hub = HuberRegressor(epsilon=1.35).fit(base_real, y_real)

    resid_real = y_real - hub.predict(base_real)
    base_card = L0ab_card[:, idx].reshape(-1, 1)
    resid_card = y_card - hub.predict(base_card)

    # 3×MAD 剔除（仅实测）
    mad = median_abs_deviation(resid_real, scale="normal")
    cut = 3 * (mad if mad > 1e-8 else np.std(resid_real))
    keep_real = np.abs(resid_real - np.median(resid_real)) <= cut

    # 组合训练
    X_tr = np.vstack([X_real[keep_real], X_card])
    y_tr = np.concatenate([resid_real[keep_real], resid_card])
    w_tr = np.concatenate([np.ones(keep_real.sum()), np.full(len(resid_card), w_card)])

    gbr = GradientBoostingRegressor(**gb_params).fit(X_tr, y_tr, sample_weight=w_tr)

    def predict(hex_series, lam: float = 1.0):
        X_all, L0ab_all = build_features(hex_series)
        base = hub.predict(L0ab_all[:, idx].reshape(-1, 1))
        resid = gbr.predict(X_all)
        return np.round(base + lam * resid, 2)

    return predict, hub, gbr


# ===================== 唇边专用：只用 real + HEX 特征 多维 Huber + 锚定 + relfix =====================

def apply_margins_physical_huber(
    df_out: pd.DataFrame,
    sole_prefix="pedalsole",
    margins_prefix="pedal_margins",
    shrink_L: float = 1.0,
    sample_id_col="SampleID",
):
    df = df_out.copy()

    # 必要列检查
    must_cols = [
        f"{sole_prefix}_color", f"{margins_prefix}_color",
        "Pedal_sole_L", "Pedal_sole_a", "Pedal_sole_b",
        f"{sole_prefix}_L_final_model"
    ]
    for need in must_cols:
        if need not in df.columns:
            raise ValueError(f"[margins_physical_huber] 缺少列：{need}")

    # 特征
    feats_sole, _ = build_features(normalize_hex_series(df[f"{sole_prefix}_color"]))
    feats_mar,  _ = build_features(normalize_hex_series(df[f"{margins_prefix}_color"]))

    # 训练 mask：有足底实测
    train_mask = df["Pedal_sole_L"].notna() & df["Pedal_sole_a"].notna() & df["Pedal_sole_b"].notna()

    # 拟合：Real_sole ≈ Huber(feats_sole)
    models = {}
    r_fit = {}
    for ch, real_col in [("L","Pedal_sole_L"), ("a","Pedal_sole_a"), ("b","Pedal_sole_b")]:
        y = safe_num(df[real_col]).to_numpy(dtype=float)
        intercept, w = robust_fit_huber_multi(feats_sole[train_mask.values], y[train_mask.values])
        models[ch] = (intercept, w)

        pred_train = predict_huber_multi(intercept, w, feats_sole[train_mask.values])
        r_fit[ch] = corr(pred_train, y[train_mask.values])

    # 预测到 real 尺度：sole_cal1 / margins_cal1
    sole_L_cal1 = predict_huber_multi(*models["L"], feats_sole)
    sole_a_cal1 = predict_huber_multi(*models["a"], feats_sole)
    sole_b_cal1 = predict_huber_multi(*models["b"], feats_sole)

    mar_L_cal1  = predict_huber_multi(*models["L"], feats_mar)
    mar_a_cal1  = predict_huber_multi(*models["a"], feats_mar)
    mar_b_cal1  = predict_huber_multi(*models["b"], feats_mar)

    # Δ（只依赖 real）
    df["dL_aff"] = sole_L_cal1 - safe_num(df["Pedal_sole_L"])
    df["da_aff"] = sole_a_cal1 - safe_num(df["Pedal_sole_a"])
    df["db_aff"] = sole_b_cal1 - safe_num(df["Pedal_sole_b"])

    # 缺失用均值填充
    df["dL_aff"] = df["dL_aff"].fillna(df.loc[train_mask, "dL_aff"].mean())
    df["da_aff"] = df["da_aff"].fillna(df.loc[train_mask, "da_aff"].mean())
    df["db_aff"] = df["db_aff"].fillna(df.loc[train_mask, "db_aff"].mean())

    # 覆盖唇边 pred0：直接用 cal1
    df[f"{margins_prefix}_L_pred0"] = np.round(mar_L_cal1, 2)
    df[f"{margins_prefix}_a_pred0"] = np.round(mar_a_cal1, 2)
    df[f"{margins_prefix}_b_pred0"] = np.round(mar_b_cal1, 2)

    # 初版 final（before relfix）
    df[f"{margins_prefix}_L_final_model_before_relfix"] = np.round(mar_L_cal1 - shrink_L * df["dL_aff"], 2)
    df[f"{margins_prefix}_a_final_model"] = np.round(mar_a_cal1 - 1.0 * df["da_aff"], 2)
    df[f"{margins_prefix}_b_final_model"] = np.round(mar_b_cal1 - 1.0 * df["db_aff"], 2)

    # ============ L_rel 残差化（Huber 拟合 k）============
    sole_L_final = safe_num(df[f"{sole_prefix}_L_final_model"])
    mar_L_final0 = safe_num(df[f"{margins_prefix}_L_final_model_before_relfix"])
    dL_aff       = safe_num(df["dL_aff"])

    L_rel = mar_L_final0 - sole_L_final
    df[f"{margins_prefix}_L_rel_before_relfix"] = np.round(L_rel, 6)

    fit_mask = train_mask & np.isfinite(L_rel) & np.isfinite(dL_aff) & np.isfinite(sole_L_final)
    k = robust_fit_slope_no_intercept(dL_aff[fit_mask], L_rel[fit_mask])

    L_rel_resid = L_rel - k * dL_aff
    df[f"{margins_prefix}_L_rel_resid"] = np.round(L_rel_resid, 6)

    # 用残差重建最终唇边 L（覆盖输出 final_model）
    mar_L_final1 = sole_L_final + L_rel_resid
    df[f"{margins_prefix}_L_final_model"] = np.round(mar_L_final1, 2)

    corr_before = corr(L_rel[fit_mask], dL_aff[fit_mask])
    corr_after  = corr(L_rel_resid[fit_mask], dL_aff[fit_mask])
    sd_before   = float(np.nanstd(L_rel[fit_mask].to_numpy(dtype=float)))
    sd_after    = float(np.nanstd(L_rel_resid[fit_mask].to_numpy(dtype=float)))
    # =====================================================

    # 裁剪（唇边）
    df = clip_lab(
        df,
        [f"{margins_prefix}_L_pred0", f"{margins_prefix}_L_final_model",
         f"{margins_prefix}_L_final_model_before_relfix"],
        [f"{margins_prefix}_a_pred0", f"{margins_prefix}_a_final_model"],
        [f"{margins_prefix}_b_pred0", f"{margins_prefix}_b_final_model"],
    )

    # summary（beta 太长就存 norm，避免 TSV 爆炸）
    def beta_norm(ch):
        w = models[ch][1]
        return float(np.linalg.norm(w))

    summary = pd.DataFrame({
        "channel": ["L", "a", "b"],
        "n_train_pairs": [int(train_mask.sum())]*3,
        "r_fit(sole_pred_cal1_vs_real)": [r_fit["L"], r_fit["a"], r_fit["b"]],
        "beta_norm": [beta_norm("L"), beta_norm("a"), beta_norm("b")],
        "margins_L_dL_shrink": [shrink_L]*3,
        "L_relfix_k(Huber_no_intercept)": [k]*3,
        "corr(L_rel, dL_aff)_before": [corr_before]*3,
        "corr(L_rel, dL_aff)_after":  [corr_after]*3,
        "sd(L_rel)_before": [sd_before]*3,
        "sd(L_rel_resid)_after": [sd_after]*3,
        "n_fit_for_k": [int(fit_mask.sum())]*3
    })

    return df, summary


# ===================== 主流程：其它部位 model；唇边覆盖为 physical-huber =====================

def pipeline_model(
    df_all: pd.DataFrame,
    df_real: pd.DataFrame,
    df_card: pd.DataFrame,
    sample_id_col="SampleID",
    sole_prefix="pedalsole",
    margins_prefix="pedal_margins",
    margins_L_dL_shrink: float = 1.0,
):
    if sample_id_col not in df_all.columns:
        df_all = df_all.copy()
        df_all[sample_id_col] = df_all["image_name"].map(extract_sample_id)

    df = df_all.merge(df_real, on=sample_id_col, how="left")

    # 找颜色列
    hex_pat = re.compile(r"^#?[0-9A-Fa-f]{6}$")
    color_cols = [c for c in df.columns
                  if df[c].astype(str).str.match(hex_pat).mean() > 0.8 and c.endswith("_color")]
    prefixes = sorted([c[:-6] for c in color_cols])

    if len(prefixes) == 0:
        raise ValueError("未在主表中识别到 *_color 列（HEX 颜色列）。")

    # 训练集（仅足底交集）
    train_mask = df["Pedal_sole_L"].notna() & df["Pedal_sole_a"].notna() & df["Pedal_sole_b"].notna()

    sole_hex_train = normalize_hex_series(df.loc[train_mask, f"{sole_prefix}_color"])
    X_real, L0ab_real = build_features(sole_hex_train)
    y_real = df.loc[train_mask, ["Pedal_sole_L", "Pedal_sole_a", "Pedal_sole_b"]].to_numpy(dtype=float)

    # 色卡（用于其它部位 model）
    df_card = df_card.copy()
    card_hex = normalize_hex_series(df_card["pictureRGB"])
    X_card, L0ab_card = build_features(card_hex)
    y_card = df_card[["real_L", "real_a", "real_b"]].to_numpy(dtype=float)

    # 训练三通道
    pred_funcs = {}
    for idx, ch in enumerate(("L", "a", "b")):
        f, _, _ = fit_channel_model(
            L0ab_real=L0ab_real, y_real=y_real[:, idx], X_real=X_real,
            L0ab_card=L0ab_card, y_card=y_card[:, idx], X_card=X_card,
            idx=idx
        )
        pred_funcs[ch] = f

    # 预测（先对所有部位 λ=1）
    df_out = df.copy()
    for p in prefixes:
        s_hex = normalize_hex_series(df_out[f"{p}_color"])
        df_out[f"{p}_L_pred0"] = pred_funcs["L"](s_hex, lam=1.0)
        df_out[f"{p}_a_pred0"] = pred_funcs["a"](s_hex, lam=1.0)
        df_out[f"{p}_b_pred0"] = pred_funcs["b"](s_hex, lam=1.0)

    # 评价（仅足底）
    rL = corr(df_out.loc[train_mask, f"{sole_prefix}_L_pred0"], df_out.loc[train_mask, "Pedal_sole_L"])
    ra = corr(df_out.loc[train_mask, f"{sole_prefix}_a_pred0"], df_out.loc[train_mask, "Pedal_sole_a"])
    rb = corr(df_out.loc[train_mask, f"{sole_prefix}_b_pred0"], df_out.loc[train_mask, "Pedal_sole_b"])
    summary_model = pd.DataFrame({
        "channel": ["L", "a", "b"],
        "r_sole_pred0_vs_real": [rL, ra, rb],
        "n_train_pairs": [int(train_mask.sum())] * 3
    })

    # 样本级锚定（model 版）
    df_out["dL_m"] = df_out[f"{sole_prefix}_L_pred0"] - df_out["Pedal_sole_L"]
    df_out["da_m"] = df_out[f"{sole_prefix}_a_pred0"] - df_out["Pedal_sole_a"]
    df_out["db_m"] = df_out[f"{sole_prefix}_b_pred0"] - df_out["Pedal_sole_b"]

    mu_dL = float(df_out.loc[train_mask, "dL_m"].mean(skipna=True))
    mu_da = float(df_out.loc[train_mask, "da_m"].mean(skipna=True))
    mu_db = float(df_out.loc[train_mask, "db_m"].mean(skipna=True))
    df_out["dL_m"].fillna(mu_dL, inplace=True)
    df_out["da_m"].fillna(mu_da, inplace=True)
    df_out["db_m"].fillna(mu_db, inplace=True)

    for p in prefixes:
        df_out[f"{p}_L_final_model"] = (safe_num(df_out[f"{p}_L_pred0"]) - df_out["dL_m"]).round(2)
        df_out[f"{p}_a_final_model"] = (safe_num(df_out[f"{p}_a_pred0"]) - df_out["da_m"]).round(2)
        df_out[f"{p}_b_final_model"] = (safe_num(df_out[f"{p}_b_pred0"]) - df_out["db_m"]).round(2)

    # 覆盖唇边：只用 real + HEX 多维 Huber + relfix
    summary_margins = pd.DataFrame()
    if margins_prefix in prefixes:
        df_out, summary_margins = apply_margins_physical_huber(
            df_out,
            sole_prefix=sole_prefix,
            margins_prefix=margins_prefix,
            shrink_L=margins_L_dL_shrink,
            sample_id_col=sample_id_col,
        )

    # 全局裁剪（避免异常）
    L_keep = [f"{p}_L_pred0" for p in prefixes] + [f"{p}_L_final_model" for p in prefixes]
    a_keep = [f"{p}_a_pred0" for p in prefixes] + [f"{p}_a_final_model" for p in prefixes]
    b_keep = [f"{p}_b_pred0" for p in prefixes] + [f"{p}_b_final_model" for p in prefixes]
    df_out = clip_lab(df_out, L_keep, a_keep, b_keep)

    deltas = df_out[[sample_id_col, "dL_m", "da_m", "db_m"]].rename(
        columns={"dL_m": "dL", "da_m": "da", "db_m": "db"}).copy()

    return df_out, summary_model, deltas, prefixes, summary_margins


# ===================== CLI =====================

def main():
    ap = argparse.ArgumentParser(
        description="其它部位 model（用 color-card）；唇边只用 real + HEX 多维 Huber + shrink + relfix"
    )
    ap.add_argument("--all", required=True, type=Path, help="主表（含各部位 HEX：*_color）")
    ap.add_argument("--real", required=True, type=Path, help="足底真实 Lab：real_sorted.txt")
    ap.add_argument("--color-card", required=True, type=Path, help="色卡（用于其它部位 model）")
    ap.add_argument("--out", required=True, type=Path, help="输出 TSV 文件路径")

    ap.add_argument("--sole-prefix", default="pedalsole", help="足底前缀（默认 pedalsole）")
    ap.add_argument("--margins-prefix", default="pedal_margins", help="唇边前缀（默认 pedal_margins）")
    ap.add_argument("--margins-L-dL-shrink", type=float, default=1.0,
                    help="唇边 L 通道 dL shrink 系数（默认 1.0；一般 0.7~1.0 扫）")

    args = ap.parse_args()

    _progress.stage(STEP, "读取第一步结果与校正基准数据…")
    for label, path in (
        ("第一步结果表", args.all),
        ("足底实测 Lab", args.real),
        ("标准色卡数据", args.color_card),
    ):
        if not Path(path).exists():
            _progress.error_exit(STEP, f"{label} 不存在：{path}")

    log("== 读取数据 ==")
    df_all = read_table(args.all)
    df_real = read_table(args.real)
    df_card = read_table(args.color_card)

    need_real = {"SampleID", "Pedal_sole_L", "Pedal_sole_a", "Pedal_sole_b"}
    if not need_real.issubset(df_real.columns):
        _progress.error_exit(
            STEP,
            f"{Path(args.real).name} 缺少必需列：{'、'.join(sorted(need_real))}；"
            f"实际列为：{'、'.join(map(str, df_real.columns))}",
        )

    if "image_name" not in df_all.columns:
        _progress.error_exit(
            STEP,
            f"{Path(args.all).name} 缺少 image_name 列（需要第一步的 region_data.csv）。",
        )

    need_card = {"pictureRGB", "real_L", "real_a", "real_b"}
    if not need_card.issubset(df_card.columns):
        _progress.error_exit(
            STEP,
            f"{Path(args.color_card).name} 缺少必需列：{'、'.join(sorted(need_card))}；"
            f"实际列为：{'、'.join(map(str, df_card.columns))}",
        )

    out_dir = args.out.parent
    out_dir.mkdir(parents=True, exist_ok=True)

    matched = int(df_all["image_name"].map(extract_sample_id).isin(df_real["SampleID"].astype(str)).sum())
    _progress.progress(
        STEP, 1, 3,
        f"读取完成：{len(df_all)} 个样本，其中 {matched} 个样本有足底实测 Lab 锚定",
    )

    log("== 运行：其它部位 model；唇边 physical-huber + shrink + relfix ==")
    _progress.stage(STEP, "拟合颜色校正模型（足底实测 + 标准色卡 + 唇边稳健回归）…")
    df_out, summary_model, deltas_model, prefixes, summary_margins = pipeline_model(
        df_all=df_all,
        df_real=df_real,
        df_card=df_card,
        sole_prefix=args.sole_prefix,
        margins_prefix=args.margins_prefix,
        margins_L_dL_shrink=args.margins_L_dL_shrink
    )

    _progress.stage(STEP, "写出校正后的 L*a*b* 表型文件…")
    df_out.to_csv(args.out, sep="\t", index=False)
    summary_model.to_csv(out_dir / (args.out.stem + "_summary_model.tsv"), sep="\t", index=False)
    deltas_model.to_csv(out_dir / (args.out.stem + "_deltas_model.tsv"), sep="\t", index=False)

    if len(summary_margins) > 0:
        summary_margins.to_csv(
            out_dir / (args.out.stem + "_summary_margins_physical_huber_relfix.tsv"),
            sep="\t", index=False
        )

    log(f"[OK] 已输出：{args.out}")
    log(f"[OK] model统计：{out_dir / (args.out.stem + '_summary_model.tsv')}")
    log(f"[OK] model每样本Δ：{out_dir / (args.out.stem + '_deltas_model.tsv')}")
    if len(summary_margins) > 0:
        log(f"[OK] 唇边统计：{out_dir / (args.out.stem + '_summary_margins_physical_huber_relfix.tsv')}")
        log(f"[INFO] 唇边最终L列：{args.margins_prefix}_L_final_model")

    log(f"[INFO] prefixes = {prefixes}")
    log(f"[INFO] margins_L_dL_shrink = {args.margins_L_dL_shrink}")

    _progress.progress(STEP, 3, 3, "颜色校正完成")
    _progress.result(
        STEP,
        outputs={
            "calibrated": str(args.out),
            "summary_model": str(out_dir / (args.out.stem + "_summary_model.tsv")),
            "deltas_model": str(out_dir / (args.out.stem + "_deltas_model.tsv")),
            "summary_margins": str(out_dir / (args.out.stem + "_summary_margins_physical_huber_relfix.tsv")),
        },
        samples=int(df_out.shape[0]),
        anchored_samples=matched,
        regions=list(prefixes),
        sole_prefix=args.sole_prefix,
        margins_prefix=args.margins_prefix,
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
