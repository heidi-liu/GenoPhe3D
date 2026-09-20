#!/usr/bin/env python
# -*- coding: utf-8 -*-

import numpy as np
import pandas as pd
import tensorflow as tf
from tensorflow.keras import layers, Model
from tensorflow.keras.optimizers import Adam
from tensorflow.keras.metrics import MeanAbsoluteError
from tensorflow.keras.regularizers import l2
from sklearn.model_selection import KFold   # 不再使用，但保留也没关系
from scipy.stats import pearsonr           # 不再使用，但保留也没关系
import os
import time
import argparse
import glob
import math

import shap   # 需要提前 conda/pip 安装 shap

try:  # 作为包的一部分运行时（python -m genophe3d.pipeline.mtrn_resnet）
    from genophe3d.pipeline import progress as _progress
except ImportError:  # pragma: no cover - 直接运行脚本时兜底
    _ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import sys as _sys

    if _ROOT not in _sys.path:
        _sys.path.insert(0, _ROOT)
    from genophe3d.pipeline import progress as _progress

start_time = time.time()

#: 当前运行的步骤编号（3 = 表型预测，4 = 模型解释），由 run_predict / run_explain 设置
_CURRENT_STEP = 3


class _BaggingProgress(tf.keras.callbacks.Callback):
    """把每个子模型的训练轮次汇报给界面（不改变训练过程）。"""

    def __init__(self, step, index, total_models, epochs):
        super().__init__()
        self.step = step
        self.index = index
        self.total_models = max(1, total_models)
        self.epochs = max(1, epochs)
        self.every = max(1, self.epochs // 20)

    def on_epoch_end(self, epoch, logs=None):  # noqa: D401 - Keras 回调接口
        done = epoch + 1
        if done % self.every != 0 and done != self.epochs:
            return
        fraction = (self.index - 1 + done / self.epochs) / self.total_models
        _progress.emit(
            type="progress",
            step=self.step,
            mode="progress",
            current=round(fraction * 100, 2),
            total=100,
            message=f"训练子模型 {self.index}/{self.total_models} · 第 {done}/{self.epochs} 轮",
            phase="train",
            model=self.index,
            models=self.total_models,
            epoch=done,
            epochs=self.epochs,
        )

# ===================== 公共模块 =====================

def resolve_kernel_explainer():
    """取得官方 SHAP 的 KernelExplainer，并报告同名模块覆盖等安装问题。"""
    shap_path = getattr(shap, "__file__", "<unknown>")
    shap_version = getattr(shap, "__version__", "<unknown>")
    print(f"SHAP version: {shap_version}")
    print(f"SHAP module:  {shap_path}")

    # 官方 SHAP 的常用公共入口。
    kernel_explainer = getattr(shap, "KernelExplainer", None)
    if callable(kernel_explainer):
        return kernel_explainer

    # 部分版本也可通过 shap.explainers.Kernel 访问。
    explainers = getattr(shap, "explainers", None)
    kernel_explainer = (
        getattr(explainers, "Kernel", None) if explainers is not None else None
    )
    if callable(kernel_explainer):
        return kernel_explainer

    raise ImportError(
        "The imported 'shap' module has neither KernelExplainer nor "
        "shap.explainers.Kernel. This is not caused by the SHAP 0.45 "
        "multi-output return-format change. Check the printed module path: "
        "a local shap.py/shap directory may be shadowing the official package, "
        "or the wrong package is installed."
    )

def resnet_block(input_tensor, kernel_size, num_filters, stride,
                 activation_type='relu', reg=1e-4):
    """残差块：Conv2D + BN + 激活 + shortcut"""
    x = layers.Conv2D(
        num_filters,
        kernel_size=kernel_size,
        strides=stride,
        padding='same',
        kernel_regularizer=l2(reg)
    )(input_tensor)
    x = layers.BatchNormalization()(x)
    x = layers.Activation(activation_type)(x)

    # shortcut 分支：1x1 卷积，匹配通道数和步幅
    shortcut = layers.Conv2D(
        num_filters,
        kernel_size=(1, 1),
        strides=stride,
        padding='same',
        kernel_regularizer=l2(reg)
    )(input_tensor)

    x = layers.Add()([x, shortcut])
    return layers.Activation(activation_type)(x)


def build_multi_input_output_model(input_shape_genotype, input_shape_aux,
                                   res_kernel, res_stride, res_num_filter, res_act_type,
                                   fullayer_num_hidden, dropout_rate, reg=1e-4):
    """构建 MTRN-GS 模型：基因型分支 + 辅助输入 + 全连接输出 LAB"""
    input_genotype = layers.Input(shape=input_shape_genotype, name="Genotype_Input")
    x = input_genotype
    for i in range(len(res_kernel)):
        x = resnet_block(
            x,
            res_kernel[i],
            res_num_filter[i],
            res_stride[i],
            res_act_type[i],
            reg=reg
        )
    x = layers.MaxPooling2D(pool_size=(1, 4), strides=(1, 4), padding='same')(x)
    x = layers.Flatten()(x)

    input_aux = layers.Input(shape=input_shape_aux, name="Auxiliary_Input")
    merged = layers.Concatenate()([x, input_aux])

    fc = merged
    for units in fullayer_num_hidden[:-1]:
        fc = layers.Dense(
            units,
            activation=res_act_type[-1],
            kernel_regularizer=l2(reg)
        )(fc)
        fc = layers.Dropout(dropout_rate)(fc)

    output_lab = layers.Dense(
        3,
        activation="linear",
        name="LAB_Output",
        kernel_regularizer=l2(reg)
    )(fc)

    model = Model(inputs=[input_genotype, input_aux], outputs=[output_lab])
    optimizer = Adam(learning_rate=1e-4)
    model.compile(optimizer=optimizer,
                  loss='mean_absolute_error',
                  metrics=[MeanAbsoluteError()])
    return model


def load_genotype(genotype_file):
    """读取基因型文件，返回 sample_ids 和 X 矩阵"""
    genotype_df = pd.read_csv(genotype_file, sep=r'\s+', header=0)
    # 第一列如果不是数值，就认为是样本 ID
    if not pd.api.types.is_numeric_dtype(genotype_df.iloc[:, 0]):
        sample_ids = genotype_df.iloc[:, 0].astype(str).values
        X = genotype_df.iloc[:, 1:].values
    else:
        sample_ids = np.arange(genotype_df.shape[0]).astype(str)
        X = genotype_df.values
    return sample_ids, X


def load_ref_data(ref_snp_file, ref_pheno_file):
    """读取参考集：基因型 + 表型(L,a,b)"""
    sample_ids, X = load_genotype(ref_snp_file)
    pheno_df = pd.read_csv(ref_pheno_file, sep=r'\s+', header=0)
    required_cols = ['L', 'a', 'b']
    if not all(col in pheno_df.columns for col in required_cols):
        raise ValueError(f"Phenotype file must contain columns: {required_cols}")
    y_lab = pheno_df[required_cols].values  # 输出
    # 辅助输入这里用全 0，占位，不改变整体结构（预测时候也用 0）
    X_aux = np.zeros_like(y_lab)
    return sample_ids, X, X_aux, y_lab


def train_bagging_models(X_ref, X_aux_ref, y_lab_ref,
                         n_models, input_shape_genotype, input_shape_aux,
                         res_kernel, res_stride, res_num_filter, res_act_type,
                         fullayer_num_hidden, dropout_rate, reg_param,
                         epochs, batch_size, step=None):
    """
    训练 n_models 个 bagging 模型，返回模型列表（不强制保存到磁盘）。
    X_ref 形状：4D (n_samples, 1, n_snps, 1)
    """
    models = []
    n_samples = X_ref.shape[0]
    step = _CURRENT_STEP if step is None else step

    print(f"Start training {n_models} bagging models ...")
    for j in range(n_models):
        print(f"  -> Training bagging model {j+1}/{n_models} ...")
        _progress.emit(
            type="progress", step=step, mode="progress",
            current=round(j / max(1, n_models) * 100, 2), total=100,
            message=f"训练子模型 {j+1}/{n_models}",
            phase="train", model=j+1, models=n_models,
        )
        boot_idx = np.random.choice(range(n_samples), size=n_samples, replace=True)
        X_ref_boot = X_ref[boot_idx]
        X_aux_ref_boot = X_aux_ref[boot_idx]
        y_lab_ref_boot = y_lab_ref[boot_idx]

        model = build_multi_input_output_model(
            input_shape_genotype, input_shape_aux,
            res_kernel, res_stride, res_num_filter, res_act_type,
            fullayer_num_hidden, dropout_rate, reg=reg_param
        )

        model.fit(
            [X_ref_boot, X_aux_ref_boot], [y_lab_ref_boot],
            epochs=epochs,
            batch_size=batch_size,
            validation_split=0.1,
            verbose=0,
            callbacks=[_BaggingProgress(step, j + 1, n_models, epochs)],
        )
        models.append(model)

    print("Bagging models training finished.")
    return models


# ===================== 模式 1：表型预测 =====================

def run_predict(args):
    """
    模式一：训练 bagging 模型 + 对 cand_snp 预测 LAB，输出平均预测。
    *这里不强制保存模型到 .h5，只做预测*
    新增：若 --models_dir 指向的目录中存在 MTRN_model_*.h5，直接加载已有集成模型预测，
          跳过训练；未提供该参数时保持原有行为（现场训练）。
    """
    global _CURRENT_STEP
    _CURRENT_STEP = 3
    print("========== MODE: PREDICT ==========")
    # 1. 读取参考数据
    _progress.stage(3, "读取参考群体基因型与 Lab 表型…")
    print("Loading reference data...")
    ref_ids, X_ref, X_aux_ref, y_lab_ref = load_ref_data(args.ref_snp, args.ref_phe)
    if X_ref.shape[0] != y_lab_ref.shape[0]:
        raise ValueError(
            f"参考群体 SNP 样本数（{X_ref.shape[0]}）与表型样本数（{y_lab_ref.shape[0]}）不一致；"
            "请确认两个文件来自同一批样本且行顺序一致。"
        )
    _progress.progress(3, 0, 3, f"参考群体：{X_ref.shape[0]} 个样本 × {X_ref.shape[1]} 个 SNP")

    # 将基因型数据重塑为 (样本数, 1, SNP数, 1)
    X_ref = X_ref.reshape((X_ref.shape[0], 1, X_ref.shape[1], 1))

    # 2. 读取候选基因型
    _progress.stage(3, "读取候选群体基因型…")
    print("Loading candidate genotypes...")
    cand_ids, X_cand = load_genotype(args.cand_snp)
    if X_cand.shape[1] != X_ref.shape[2]:
        raise ValueError(
            f"候选群体 SNP 数量（{X_cand.shape[1]}）与参考群体（{X_ref.shape[2]}）不一致；"
            "请确认两个基因型文件使用同一批 SNP 且列顺序一致。"
        )
    X_cand = X_cand.reshape((X_cand.shape[0], 1, X_cand.shape[1], 1))
    # 候选集的辅助输入同样用 0
    X_aux_cand = np.zeros((X_cand.shape[0], 3))
    _progress.progress(3, 1, 3, f"候选群体：{X_cand.shape[0]} 个样本待预测")

    # 3. 定义模型超参数
    res_kernel = [(1, 18)]
    res_stride = [(1, 1)]
    res_num_filter = [8]
    res_act_type = ['relu']
    fullayer_num_hidden = [64, 32]
    dropout_rate = 0.2
    reg_param = 1e-4  # L2 正则化系数

    input_shape_genotype = (1, X_ref.shape[2], 1)
    input_shape_aux = (3,)

    # 4. 取得 bagging 模型：优先加载已有模型，否则现场训练
    models_dir = getattr(args, "models_dir", None)
    existing_models = sorted(glob.glob(os.path.join(models_dir, "MTRN_model_*.h5"))) if models_dir else []
    if existing_models:
        print(f"Loading {len(existing_models)} existing models from {models_dir} ...")
        _progress.stage(3, f"加载已训练的集成模型（{len(existing_models)} 个子模型）…")
        models = [tf.keras.models.load_model(p) for p in existing_models]
    else:
        models = train_bagging_models(
            X_ref, X_aux_ref, y_lab_ref,
            n_models=args.n_models,
            input_shape_genotype=input_shape_genotype,
            input_shape_aux=input_shape_aux,
            res_kernel=res_kernel,
            res_stride=res_stride,
            res_num_filter=res_num_filter,
            res_act_type=res_act_type,
            fullayer_num_hidden=fullayer_num_hidden,
            dropout_rate=dropout_rate,
            reg_param=reg_param,
            epochs=args.epochs,
            batch_size=args.batch_size,
            step=3,
        )

    # 5. ensemble 预测
    preds_list = []
    for j, model in enumerate(models, start=1):
        print(f"Predicting with bagging model {j}/{len(models)} ...")
        _progress.progress(
            3, j - 1, len(models), f"集成预测 {j}/{len(models)}",
            phase="predict", model=j, models=len(models),
        )
        pred_cand = model.predict([X_cand, X_aux_cand], verbose=0)
        preds_list.append(pred_cand)
    _progress.progress(3, len(models), len(models), "集成预测完成", phase="predict")

    avg_pred_lab = np.mean(preds_list, axis=0)

    # 6. 保存候选样本预测结果
    base_cand = os.path.splitext(os.path.basename(args.cand_snp))[0]
    out_file = os.path.join(args.output, f"{base_cand}.pred_lab.txt")

    out_df = pd.DataFrame(avg_pred_lab, columns=["L", "a", "b"])
    out_df.insert(0, "ID", cand_ids)
    out_df.to_csv(out_file, sep="\t", index=False)

    print(f"Prediction finished. Results saved to: {out_file}")
    _progress.result(
        3,
        outputs={"prediction": out_file, "output_dir": args.output},
        samples=int(len(cand_ids)),
        snps=int(X_cand.shape[2]),
        ref_samples=int(X_ref.shape[0]),
        models=[os.path.basename(p) for p in existing_models] or [f"MTRN_model_{i}.h5" for i in range(1, len(models) + 1)],
        reused_models=bool(existing_models),
        candidate_file=os.path.basename(args.cand_snp),
    )


# ===================== 模式 2：可解释性（Kernel SHAP） =====================

def run_explain(args):
    """
    模式二：集成可解释性。
    - 输入：ref_snp + ref_phe（参考集基因型和表型）
    - 优先：读取 args.models_dir 下的 MTRN_model_*.h5 作为 ensemble
    - 若 models_dir 下没有模型：现场训练 bagging 模型，并保存为
        MTRN_model_1.h5, MTRN_model_2.h5, ...
      然后再跑 Kernel SHAP。
    - 输出：
        (1) Kernel SHAP 对 ensemble 的 SHAP 值 (L/a/b)，保存为 .npy
        (2) 每个 SNP 对 L/a/b 以及 overall 的重要性排序表，保存为 .tsv
    """
    global _CURRENT_STEP
    _CURRENT_STEP = 4
    print("========== MODE: EXPLAIN (Kernel SHAP, ensemble) ==========")

    # 1. 加载参考数据（同训练用的数据）
    _progress.stage(4, "读取参考群体基因型与表型…")
    print("Loading reference data...")
    ref_ids, X_ref, X_aux_ref, y_lab_ref = load_ref_data(args.ref_snp, args.ref_phe)
    n_samples, n_snps = X_ref.shape
    print(f"Reference samples: {n_samples}, SNPs: {n_snps}")
    _progress.progress(
        4, 0, 100, f"参考群体：{n_samples} 个样本 × {n_snps} 个 SNP", phase="load"
    )

    # features = [所有 SNP | 3 个辅助输入]
    X_feat = np.concatenate([X_ref, X_aux_ref], axis=1)   # (n_samples, n_snps + 3)

    # 2. 确定模型目录
    models_dir = args.models_dir if args.models_dir is not None else args.output
    os.makedirs(models_dir, exist_ok=True)

    # 先尝试加载已有模型：MTRN_model_*.h5
    model_paths = sorted(glob.glob(os.path.join(models_dir, "MTRN_model_*.h5")))

    if len(model_paths) == 0:
        # 没有已有模型 -> 现场训练 + 保存
        print(f"No existing models found in {models_dir}, start training new bagging models for explanation ...")
        _progress.stage(4, f"未找到已训练模型，开始现场训练 {args.n_models} 个 Bagging 模型…")

        # 重新 reshape 成 4D 输入
        X_ref_4d = X_ref.reshape((X_ref.shape[0], 1, X_ref.shape[1], 1))

        # 模型结构参数（与 predict 保持一致）
        res_kernel = [(1, 18)]
        res_stride = [(1, 1)]
        res_num_filter = [8]
        res_act_type = ['relu']
        fullayer_num_hidden = [64, 32]
        dropout_rate = 0.2
        reg_param = 1e-4

        input_shape_genotype = (1, X_ref.shape[1], 1)
        input_shape_aux = (3,)

        # 训练 bagging 模型
        models = train_bagging_models(
            X_ref_4d, X_aux_ref, y_lab_ref,
            n_models=args.n_models,
            input_shape_genotype=input_shape_genotype,
            input_shape_aux=input_shape_aux,
            res_kernel=res_kernel,
            res_stride=res_stride,
            res_num_filter=res_num_filter,
            res_act_type=res_act_type,
            fullayer_num_hidden=fullayer_num_hidden,
            dropout_rate=dropout_rate,
            reg_param=reg_param,
            epochs=args.epochs,
            batch_size=args.batch_size,
            step=4,
        )

        # 保存为 MTRN_model_1.h5 ...
        for idx, m in enumerate(models, start=1):
            model_path = os.path.join(models_dir, f"MTRN_model_{idx}.h5")
            m.save(model_path)
            print(f"Saved model {idx} to: {model_path}")

        # 重新收集模型路径
        model_paths = sorted(glob.glob(os.path.join(models_dir, "MTRN_model_*.h5")))

    print("Found models for ensemble:")
    for p in model_paths:
        print("  ", p)

    # 加载模型
    _progress.stage(4, f"加载集成模型（{len(model_paths)} 个子模型）…")
    models = [tf.keras.models.load_model(p) for p in model_paths]
    print(f"Loaded {len(models)} models for ensemble explanation.")

    # 3. 定义 ensemble 预测函数（给 Kernel SHAP 调用）
    def ensemble_predict(X_flat):
        """
        X_flat: (batch_size, n_snps + 3)
        返回: (batch_size, 3) 的 L,a,b 预测（多个模型平均）
        """
        X_snp_flat = X_flat[:, :n_snps]   # (batch, n_snps)
        X_aux = X_flat[:, n_snps:]        # (batch, 3)
        X_snp_4d = X_snp_flat.reshape((-1, 1, n_snps, 1))

        preds = []
        for m in models:
            p = m.predict([X_snp_4d, X_aux], verbose=0)  # (batch, 3)
            preds.append(p)
        preds = np.stack(preds, axis=0)   # (n_models, batch, 3)
        return preds.mean(axis=0)        # (batch, 3)

    # 4. 选取 background 样本
    n_bg = min(args.n_bg, n_samples)
    bg_idx = np.random.choice(n_samples, size=n_bg, replace=False)
    background = X_feat[bg_idx, :]

    print(f"Building KernelExplainer with {n_bg} background samples...")
    _progress.stage(4, f"构建 KernelExplainer（背景样本 {n_bg} 个）…")
    KernelExplainer = resolve_kernel_explainer()
    explainer = KernelExplainer(ensemble_predict, background)

    # 5. 选取一部分样本做解释
    if args.n_explain <= 0 or args.n_explain >= n_samples:
        # 解释全部样本
        n_exp = n_samples
        exp_idx = np.arange(n_samples)
        X_exp = X_feat
        print(f"Explain ALL {n_exp} samples.")
    else:
        n_exp = min(args.n_explain, n_samples)
        exp_idx = np.random.choice(n_samples, size=n_exp, replace=False)
        X_exp = X_feat[exp_idx, :]
        print(f"Explain {n_exp} samples (random subset).")

    n_features = X_exp.shape[1]

    def _normalize_shap(value, rows: int, features: int) -> np.ndarray:
        """把不同 SHAP 版本的返回值统一成 (rows, features, 3)。"""
        if isinstance(value, (list, tuple)):
            if len(value) != 3:
                raise ValueError(f"Expected 3 SHAP outputs (L, a, b), got {len(value)}.")
            arrays = [np.asarray(v) for v in value]
            for name, array in zip(("L", "a", "b"), arrays):
                if array.shape != (rows, features):
                    raise ValueError(
                        f"SHAP {name} shape {array.shape} does not match {(rows, features)}."
                    )
            return np.stack(arrays, axis=-1)
        array = np.asarray(value)
        if array.shape == (rows, features, 3):
            return array
        if array.shape == (3, rows, features):
            return np.transpose(array, (1, 2, 0))
        if array.shape == (rows, 3, features):
            return np.transpose(array, (0, 2, 1))
        raise ValueError(
            f"Unexpected SHAP shape {array.shape}; expected ({rows}, {features}, 3)."
        )

    # 分批计算：每个样本的 SHAP 值互相独立，分批不改变结果，
    # 但可以让界面显示真实进度、及时释放内存，并且更安全地取消任务。
    chunk = int(getattr(args, "explain_chunk", 0) or 0)
    if chunk <= 0 or chunk >= n_exp:
        print(f"Computing SHAP values for {n_exp} samples (this may be slow)...")
        _progress.stage(4, f"计算 {n_exp} 个样本的 Kernel SHAP（nsamples={args.nsamples}）…")
        shap_array = _normalize_shap(
            explainer.shap_values(X_exp, nsamples=args.nsamples), n_exp, n_features
        )
    else:
        n_batches = int(math.ceil(n_exp / chunk))
        print(f"Computing SHAP values for {n_exp} samples in {n_batches} batches (<= {chunk} each) ...")
        pieces = []
        for index in range(n_batches):
            start = index * chunk
            stop = min(start + chunk, n_exp)
            _progress.progress(
                4, start, n_exp,
                f"计算 Kernel SHAP：样本 {start + 1}–{stop} / {n_exp}",
                phase="shap", samples=start, samples_total=n_exp,
                batch=index + 1, batches=n_batches,
            )
            piece = explainer.shap_values(X_exp[start:stop], nsamples=args.nsamples)
            pieces.append(_normalize_shap(piece, stop - start, n_features))
            _progress.progress(
                4, stop, n_exp,
                f"已解释 {stop}/{n_exp} 个样本",
                phase="shap", samples=stop, samples_total=n_exp,
                batch=index + 1, batches=n_batches,
            )
        shap_array = np.concatenate(pieces, axis=0)

    shap_L = shap_array[:, :, 0]
    shap_a = shap_array[:, :, 1]
    shap_b = shap_array[:, :, 2]

    expected_shape = (n_exp, n_features)
    for output_name, output_values in (
        ("L", shap_L), ("a", shap_a), ("b", shap_b)
    ):
        if output_values.shape != expected_shape:
            raise ValueError(
                f"SHAP {output_name} shape {output_values.shape} does not "
                f"match expected {expected_shape}."
            )

    print(
        "Normalized SHAP shapes:",
        f"L={shap_L.shape}, a={shap_a.shape}, b={shap_b.shape}"
    )

    out_base = os.path.join(args.output, "kernel_shap_ensemble")

    # 分别保存 L / a / b 的 SHAP 值（包括 SNP + 3 个 Aux）
    np.save(out_base + "_L.npy", shap_L)
    np.save(out_base + "_a.npy", shap_a)
    np.save(out_base + "_b.npy", shap_b)
    np.save(out_base + "_exp_ids.npy", ref_ids[exp_idx])
    np.save(out_base + "_bg_idx.npy", bg_idx)

    print("Kernel SHAP finished.")
    print(f"Raw SHAP values saved with prefix: {out_base}_*.npy")

    # ================== 6. 基于 SHAP 计算 SNP 重要性并输出 ==================

    print("Computing per-SNP importance (mean |SHAP| across explained samples)...")
    _progress.stage(4, "汇总每个 SNP 的平均绝对 SHAP 贡献…")

    # 只取 SNP 部分（丢掉最后 3 个 Aux 特征）
    shap_L_snp = shap_L[:, :n_snps]   # (n_exp, n_snps)
    shap_a_snp = shap_a[:, :n_snps]
    shap_b_snp = shap_b[:, :n_snps]

    # 对样本维度取 mean(|SHAP|)，得到每个 SNP 的平均绝对 SHAP
    mean_abs_L = np.mean(np.abs(shap_L_snp), axis=0)   # (n_snps,)
    mean_abs_a = np.mean(np.abs(shap_a_snp), axis=0)
    mean_abs_b = np.mean(np.abs(shap_b_snp), axis=0)

    # 一个 overall 指标：三个通道取平均
    mean_abs_overall = (mean_abs_L + mean_abs_a + mean_abs_b) / 3.0

    # 读 SNP 名称（第一列是样本 ID，后面是 SNP 列）
    geno_header = pd.read_csv(args.ref_snp, sep=r"\s+", header=0, nrows=1)
    snp_ids = geno_header.columns[1:]
    if len(snp_ids) != n_snps:
        raise ValueError(
            f"Number of SNPs in header ({len(snp_ids)}) "
            f"!= n_snps from genotype matrix ({n_snps}). 请检查 ref_snp 文件。"
        )

    # 组成 DataFrame
    shap_df = pd.DataFrame({
        "SNP": snp_ids,
        "abs_SHAP_L": mean_abs_L,
        "abs_SHAP_a": mean_abs_a,
        "abs_SHAP_b": mean_abs_b,
        "abs_SHAP_overall": mean_abs_overall,
    })

    # 按不同指标排序
    shap_df_L_sorted = shap_df.sort_values("abs_SHAP_L", ascending=False)
    shap_df_a_sorted = shap_df.sort_values("abs_SHAP_a", ascending=False)
    shap_df_b_sorted = shap_df.sort_values("abs_SHAP_b", ascending=False)
    shap_df_overall_sorted = shap_df.sort_values("abs_SHAP_overall", ascending=False)

    print("\nTop 10 SNPs for L* (by mean |SHAP|):")
    print(shap_df_L_sorted.head(10))

    print("\nTop 10 SNPs overall (mean |SHAP| across L,a,b):")
    print(shap_df_overall_sorted.head(10))

    # 保存结果到 output 目录
    out_L = os.path.join(args.output, "shap_snp_importance_L_sorted.tsv")
    out_a = os.path.join(args.output, "shap_snp_importance_a_sorted.tsv")
    out_b = os.path.join(args.output, "shap_snp_importance_b_sorted.tsv")
    out_overall = os.path.join(args.output, "shap_snp_importance_overall_sorted.tsv")

    shap_df_L_sorted.to_csv(out_L, sep="\t", index=False)
    shap_df_a_sorted.to_csv(out_a, sep="\t", index=False)
    shap_df_b_sorted.to_csv(out_b, sep="\t", index=False)
    shap_df_overall_sorted.to_csv(out_overall, sep="\t", index=False)

    print("\nSaved SNP-importance tables:")
    print("  ", out_L)
    print("  ", out_a)
    print("  ", out_b)
    print("  ", out_overall)
    _progress.progress(4, 100, 100, "SHAP 分析与 SNP 重要性排序完成", phase="save")
    _progress.result(
        4,
        outputs={
            "shap_L": out_L,
            "shap_a": out_a,
            "shap_b": out_b,
            "shap_overall": out_overall,
            "shap_array_prefix": out_base,
        },
        samples_explained=int(n_exp),
        snps=int(n_snps),
        background_samples=int(n_bg),
        models=[os.path.basename(p) for p in model_paths],
    )


# ===================== 主入口：根据 mode 选择模块 =====================

def main():
    parser = argparse.ArgumentParser(
        description="MTRN-GS: prediction mode and interpretability (Kernel SHAP) mode."
    )
    parser.add_argument(
        "--mode",
        choices=["predict", "explain"],
        default="predict",
        help="predict: 训练+预测; explain: 训练/加载集成模型并做 Kernel SHAP 可解释性"
    )

    # 共同需要的参数
    parser.add_argument(
        "--ref_snp", required=True,
        help="Reference SNP file (training genotypes)"
    )
    parser.add_argument(
        "--ref_phe", required=True,
        help="Reference phenotype file (L a b)"
    )
    parser.add_argument(
        "--output", required=True,
        help="Output directory"
    )

    # 仅 predict 模式需要
    parser.add_argument(
        "--cand_snp",
        help="Candidate SNP file (prediction genotypes), only required in predict mode"
    )

    # 训练相关参数：predict 和 explain 在需要训练时都会用到
    parser.add_argument(
        "--n_models", type=int, default=5,
        help="Number of bagging models (train in predict / explain mode)"
    )
    parser.add_argument(
        "--epochs", type=int, default=100,
        help="Training epochs (predict / explain train)"
    )
    parser.add_argument(
        "--batch_size", type=int, default=64,
        help="Batch size (predict / explain train)"
    )

    # 仅 explain 模式需要/可选
    parser.add_argument(
        "--models_dir",
        help="Directory containing MTRN_model_*.h5; "
             "if not provided, use --output as models_dir (explain mode)"
    )
    parser.add_argument(
        "--n_bg", type=int, default=100,
        help="Number of background samples for Kernel SHAP (explain mode)"
    )
    parser.add_argument(
        "--n_explain", type=int, default=50,
        help="Number of samples to explain (explain mode); "
             "<=0 或 >=样本数 时解释全部样本"
    )
    parser.add_argument(
        "--nsamples", type=int, default=100,
        help="nsamples parameter for shap.KernelExplainer (explain mode)"
    )
    parser.add_argument(
        "--explain-chunk", type=int, default=50,
        help="分批解释的样本数（explain 模式）。每个样本的 SHAP 值互相独立，"
             "分批只影响进度显示与内存占用，不改变结果；<=0 表示不分批。"
    )

    args = parser.parse_args()

    os.makedirs(args.output, exist_ok=True)

    try:
        if args.mode == "predict":
            if args.cand_snp is None:
                parser.error("--cand_snp is required in predict mode")
            run_predict(args)
        elif args.mode == "explain":
            run_explain(args)
    except Exception as exc:  # noqa: BLE001 - 把可读原因送回界面
        import traceback

        traceback.print_exc()
        _progress.fail(_CURRENT_STEP, f"{type(exc).__name__}: {exc}")
        raise SystemExit(1) from exc

    total_time = time.time() - start_time
    print(f"总耗时: {total_time:.2f} 秒")


if __name__ == "__main__":
    main()
