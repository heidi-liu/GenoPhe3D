#!/usr/bin/env python3
import pandas as pd
import numpy as np
from scipy.stats import pearsonr
import argparse
import os

try:  # 作为包的一部分运行时（python -m genophe3d.pipeline.prediction_evaluation）
    from genophe3d.pipeline import progress as _progress
except ImportError:  # pragma: no cover - 直接运行脚本时兜底
    import sys as _sys

    _ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if _ROOT not in _sys.path:
        _sys.path.insert(0, _ROOT)
    from genophe3d.pipeline import progress as _progress

STEP = 3


def read_table_auto(path):
    """
    自动判断分隔符：
    - .csv 用逗号
    - 其他默认用空白分隔（正则 \s+）
    """
    if path.lower().endswith(".csv"):
        return pd.read_csv(path)
    else:
        return pd.read_csv(path, sep=r"\s+")

def main():
    parser = argparse.ArgumentParser(description="Evaluate prediction accuracy for L, a, b.")
    parser.add_argument("--prediction", required=True,
                        help="Prediction file (ID, L, a, b)")
    parser.add_argument("--true", required=True,
                        help="True phenotype file (ID, L, a, b)")
    parser.add_argument("--output", required=True,
                        help="Output directory for evaluation result")
    args = parser.parse_args()

    os.makedirs(args.output, exist_ok=True)

    for label, path in (("预测结果文件", args.prediction), ("真实表型文件", args.true)):
        if not os.path.isfile(path):
            _progress.error_exit(STEP, f"{label}不存在：{path}")

    # 读入数据（自动分隔符）
    pred = read_table_auto(args.prediction)
    true = read_table_auto(args.true)

    # 如果没有 ID 列，尝试把第一列改名为 ID（防止名字被读成奇怪的东西）
    if "ID" not in pred.columns:
        pred.rename(columns={pred.columns[0]: "ID"}, inplace=True)
    if "ID" not in true.columns:
        true.rename(columns={true.columns[0]: "ID"}, inplace=True)

    # 打印一下列名，方便排错
    print("Prediction columns:", list(pred.columns))
    print("True columns:", list(true.columns))

    # 保证有 L、a、b 三列（预测文件）
    # 如果是 L_pred/a_pred/b_pred，就直接用；如果是 L/a/b，就改个名字
    if {"L_pred", "a_pred", "b_pred"}.issubset(pred.columns):
        pass
    else:
        pred = pred.rename(columns={"L": "L_pred", "a": "a_pred", "b": "b_pred"})

    # 保证真实文件有 L_true/a_true/b_true
    if {"L_true", "a_true", "b_true"}.issubset(true.columns):
        pass
    else:
        true = true.rename(columns={"L": "L_true", "a": "a_true", "b": "b_true"})

    # 按 ID 内连接
    df = pred.merge(true, on="ID", how="inner")
    print(f"Matched rows: {len(df)} / pred={len(pred)} / true={len(true)}")
    if len(df) == 0:
        raise ValueError(
            "预测文件与真实表型文件没有任何匹配样本（matched = 0）。"
            "请检查两个文件的样本 ID 写法是否一致（例如 B501 与 B501-2）。"
        )

    results = []
    for trait in ["L", "a", "b"]:
        x = df[f"{trait}_true"].astype(float).values   # 真实
        y = df[f"{trait}_pred"].astype(float).values   # 预测

        if len(x) < 2:
            print(f"{trait}: not enough samples for correlation (n={len(x)})")
            r, p = np.nan, np.nan
        else:
            r, p = pearsonr(x, y)

        mae  = np.mean(np.abs(y - x))
        rmse = np.sqrt(np.mean((y - x) ** 2))

        print(f"{trait}: r={r:.4f}, p={p:.3g}, MAE={mae:.3f}, RMSE={rmse:.3f}")

        results.append({
            "trait": trait,
            "r": r,
            "p": p,
            "MAE": mae,
            "RMSE": rmse
        })

    # 保存到输出目录
    out_file = os.path.join(args.output, "prediction_evaluation_Lab.txt")
    res_df = pd.DataFrame(results)
    res_df.to_csv(out_file, sep="\t", index=False)
    print(f"Evaluation results saved to: {out_file}")
    _progress.result(
        STEP,
        outputs={"evaluation": out_file},
        matched=int(len(df)),
        pred_rows=int(len(pred)),
        true_rows=int(len(true)),
        metrics=[
            {"trait": row["trait"], "r": row["r"], "p": row["p"], "MAE": row["MAE"], "RMSE": row["RMSE"]}
            for row in results
        ],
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
