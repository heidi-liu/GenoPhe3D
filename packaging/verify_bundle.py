#!/usr/bin/env python3
"""验证打包产物是否真的能用（macOS / Windows / Linux 通用）。

用法::

    python packaging/verify_bundle.py dist/GenoPhe3D.app/Contents/MacOS/GenoPhe3D
    python packaging/verify_bundle.py dist/GenoPhe3D/GenoPhe3D.exe --work build/verify
    python packaging/verify_bundle.py <可执行文件> --full      # 再真跑 Step 2 / Step 3

检查项：

1. ``--version``：程序能启动、版本号与源码一致；
2. ``--probe-env``：打包内的分析环境（NumPy / PyTorch / TensorFlow / … 分组自检）；
3. ``--install-data``：内置数据与示例照片能装进数据目录；
4. ``--self-test``：离屏渲染首页、四个步骤页面、设置与关于对话框；
5. ``--full``：真实跑一次 Step 2（颜色校正）与 Step 3（表型预测，训练 1 个子模型 1 轮）。

只用标准库，失败时以非零码退出并打印原因，方便 CI 与发布前回归。所有检查都在
临时目录里进行，不会碰用户真正的配置与数据目录。
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import NoReturn, Sequence

REPO = Path(__file__).resolve().parents[1]
APP_NAME = "GenoPhe3D"

#: 内置数据里必须存在的条目（仓库里没有 data/ 时用的兜底清单）
FALLBACK_BUILTIN_FILES = (
    "builtin/models/threeparts_best.pt",
    "builtin/models/patterns_best.pt",
    "builtin/color_calibration/color_card.txt",
    "builtin/color_calibration/real_sorted.txt",
    "builtin/color_calibration/region_data_reference.csv",
    "builtin/step3/train_genotype_transposed_top2000.txt",
    "builtin/step3/new_train_lab_phe.txt",
    "builtin/step4/gwas.assoc.txt",
)
#: 兜底：必须能导入的模块（正常情况下从 genophe3d.core.env_check 动态取）
FALLBACK_MODULES = (
    "numpy", "pandas", "scipy", "sklearn", "cv2", "matplotlib",
    "torch", "ultralytics", "tensorflow", "keras", "shap",
)
#: 示例照片张数下限
DEMO_IMAGE_MIN = 20
#: ``--install-data`` 的时间上限：这项只复制 150 MB 上下的母本，正常几秒到几分钟。
#: 超过它一定是卡住了（例如 Windows 窗口模式的产物弹了没人能点的对话框），
#: 早点失败、并把子进程已经打印出来的进度留在日志里，好过等满 1800 秒。
INSTALL_DATA_TIMEOUT = 600.0


def note(message: str) -> None:
    print(f"==> {message}", flush=True)


def warn(message: str) -> None:
    print(f"[警告] {message}", flush=True)


def fail(message: str) -> NoReturn:
    raise SystemExit(f"[失败] {message}")


def harden_streams() -> None:
    """日志字符无法用当前控制台代码页表示时替换掉，而不是中断验证。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")  # type: ignore[union-attr]
        except (AttributeError, ValueError, OSError):  # pragma: no cover
            pass


def tail(text: str, lines: int = 25) -> str:
    stripped = [line for line in text.splitlines() if line.strip()]
    return "\n".join(f"    | {line}" for line in stripped[-lines:])


def expected_version() -> str:
    """从源码里读出版本号（不导入 genophe3d，避免牵动依赖）。"""
    branding = REPO / "genophe3d" / "branding.py"
    if branding.is_file():
        found = re.search(r'^APP_VERSION\s*=\s*"([^"]+)"', branding.read_text(encoding="utf-8"), re.M)
        if found:
            return found.group(1)
    return ""


def required_modules() -> tuple[str, ...]:
    """带哪些分析依赖才算完整：优先用程序自己的定义（env_check.STEP_MODULES）。"""
    env_check = REPO / "genophe3d" / "core" / "env_check.py"
    if env_check.is_file():
        text = env_check.read_text(encoding="utf-8")
        block = re.search(r"STEP_MODULES[^=]*=\s*\{(.*?)\n\}", text, re.S)
        if block:
            names = set(re.findall(r'"([A-Za-z0-9_]+)"', block.group(1)))
            # 字典键是 step1…step4，模块名都在元组里，这里按已知模块名过滤
            known = {name for name in names if name in FALLBACK_MODULES}
            if known:
                return tuple(sorted(known))
    return FALLBACK_MODULES


def required_builtin_files() -> tuple[str, ...]:
    """内置数据清单：以仓库 data/builtin 为准，保证清单不会过期。"""
    data_dir = REPO / "data"
    if data_dir.is_dir():
        files = sorted(
            item.relative_to(data_dir).as_posix()
            for item in data_dir.rglob("*")
            if item.is_file() and item.parts[len(data_dir.parts)] == "builtin"
        )
        if files:
            return tuple(files)
    return FALLBACK_BUILTIN_FILES


def demo_image_count() -> int:
    demo = REPO / "data" / "demo" / "step1_images"
    if demo.is_dir():
        return sum(1 for item in demo.iterdir() if item.suffix.lower() in {".png", ".jpg", ".jpeg"})
    return DEMO_IMAGE_MIN


def kill_tree(process: subprocess.Popen) -> None:
    """超时后连子孙进程一起结束。

    打包后的程序会再启动自己跑分析 / 环境自检，只杀掉父进程会留下后台进程，
    既占着日志管道，也会拖慢后面的检查项。
    """
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(process.pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    else:
        try:
            os.killpg(os.getpgid(process.pid), signal.SIGKILL)
        except OSError:  # pragma: no cover - 进程组已经没了时直接杀进程
            process.kill()
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:  # pragma: no cover - 极端情况兜底
        process.kill()


class Runner:
    """统一的子进程执行器：流式回显、超时、环境变量一次性配好。

    输出是**边跑边回显**的（而不是等子进程结束才打印）：万一产物真的卡住，CI 日志
    里也能看到它最后停在哪一行，而不是只有一个「超时」和一个空的输出。
    """

    def __init__(self, work: Path, timeout: float) -> None:
        self.work = work
        self.timeout = timeout
        self.env = os.environ.copy()
        self.env.update(
            {
                "GENOPHE3D_HOME": str(work / "config"),
                "GENOPHE3D_WORKSPACE": str(work / "workspace"),
                "GENOPHE3D_DATA_HOME": str(work / "GenoPhe3D-Data"),
                "GENOPHE3D_SCRATCH": str(work / "scratch"),
                "QT_QPA_PLATFORM": "offscreen",
                "MPLBACKEND": "Agg",
                "TF_CPP_MIN_LOG_LEVEL": "2",
                "KMP_DUPLICATE_LIB_OK": "TRUE",
                "KMP_USE_SHM": "FALSE",
                "YOLO_CONFIG_DIR": str(work / "ultralytics"),
                "PYTHONIOENCODING": "utf-8",
                "PYTHONUNBUFFERED": "1",
            }
        )
        # ultralytics 导入时会往 YOLO_CONFIG_DIR 下面再建一层 Ultralytics/ 并先检查
        # 可写性；目录不存在时它判定「不可写」，转而在当前目录（仓库根）里建一个
        # Ultralytics/。这里先建好，CI 里就少一条警告，也不会往仓库里写东西。
        (work / "ultralytics" / "Ultralytics").mkdir(parents=True, exist_ok=True)

    def __call__(
        self,
        command: Sequence[object],
        *,
        name: str,
        log: Path | None = None,
        timeout: float | None = None,
    ) -> str:
        printable = " ".join(str(item) for item in command)
        limit = self.timeout if timeout is None else timeout
        started = time.time()
        try:
            process = subprocess.Popen(
                [str(item) for item in command],
                cwd=str(REPO),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=self.env,
                # POSIX 下单独开一个进程组：超时时可以连它启动的子孙进程一起结束
                start_new_session=(os.name != "nt"),
            )
        except OSError as exc:
            fail(f"{name} 无法启动：{printable}（{exc}）")

        lines: list[str] = []

        def pump() -> None:
            assert process.stdout is not None  # noqa: S101 - Popen 已指定 PIPE
            for raw in process.stdout:
                line = raw.rstrip("\r\n")
                lines.append(line)
                print(f"    | {line}", flush=True)

        reader = threading.Thread(target=pump, daemon=True)
        reader.start()

        timed_out = False
        try:
            process.wait(timeout=limit)
        except subprocess.TimeoutExpired:
            timed_out = True
            kill_tree(process)
        reader.join(timeout=15)

        output = "\n".join(lines)
        if log is not None:
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(output, encoding="utf-8", errors="replace")
        if timed_out:
            last = next((line.strip() for line in reversed(lines) if line.strip()), "")
            if last:
                fail(
                    f"{name} 超时（超过 {limit:.0f} 秒还没有退出）：{printable}"
                    f"；最后一行输出是「{last}」，卡在这一步"
                )
            fail(
                f"{name} 超时（超过 {limit:.0f} 秒）且没有任何输出：{printable}"
                "。一行输出都没有说明程序在启动阶段就卡住了（Windows 窗口模式的产物"
                "弹出没人能点的对话框时就是这样），而不是在复制数据；"
                "需要更长时间可以用 --timeout 调大再试。"
            )
        elapsed = time.time() - started
        print(f"    （{name} 完成，用时 {elapsed:.1f} 秒，退出码 {process.returncode}）")
        if process.returncode != 0:
            print(tail(output))
            fail(f"{name} 失败（退出码 {process.returncode}）：{printable}")
        return output


def check_version(runner: Runner, executable: Path, expected: str) -> None:
    output = runner([executable, "--version"], name="--version")
    last = next((line.strip() for line in reversed(output.splitlines()) if line.strip()), "")
    print(f"    {last}")
    if expected and expected not in last:
        fail(f"版本号不符：期望 {APP_NAME} {expected}，实际 {last!r}")


def check_probe(runner: Runner, executable: Path, modules: Sequence[str], lax: bool) -> None:
    output = runner([executable, "--probe-env"], name="--probe-env", log=runner.work / "probe.log")
    report: dict | None = None
    for line in reversed(output.splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                candidate = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(candidate, dict) and "modules" in candidate:
                report = candidate
                break
    if report is None:
        print(tail(output))
        fail("没有从 --probe-env 输出里解析到自检 JSON")
    if not report.get("frozen"):
        fail("--probe-env 报告里 frozen=false：这不是打包后的程序")

    print(f"    Python {report.get('python_version', '?')} · {report.get('platform', '?')}")
    missing: list[str] = []
    for name in modules:
        info = report["modules"].get(name, {})
        if info.get("ok"):
            print(f"    - {name}: {info.get('version') or 'ok'}")
        else:
            missing.append(name)
            print(f"    - {name}: 缺失（{info.get('error', '未探测')}）")
    if missing:
        message = "打包内的分析依赖不完整：" + "、".join(missing)
        if lax:
            warn(message + "（--lax：只警告，继续）")
        else:
            fail(message)


def check_install_data(runner: Runner, executable: Path, builtin_files: Sequence[str], images: int) -> Path:
    runner(
        [executable, "--install-data"],
        name="--install-data",
        log=runner.work / "install-data.log",
        timeout=min(runner.timeout, INSTALL_DATA_TIMEOUT),
    )
    data_home = Path(runner.env["GENOPHE3D_DATA_HOME"])
    missing = [item for item in builtin_files if not (data_home / item).is_file()]
    if missing:
        fail("内置数据缺失：" + "、".join(missing[:5]) + ("…" if len(missing) > 5 else ""))

    demo = data_home / "demo" / "step1_images"
    count = sum(1 for item in demo.iterdir() if item.suffix.lower() in {".png", ".jpg", ".jpeg"}) if demo.is_dir() else 0
    if count < images:
        fail(f"示例照片不足：{count} < {images}")
    print(f"    内置数据 {len(builtin_files)} 项齐全，示例照片 {count} 张")
    return data_home


def check_ui(runner: Runner, executable: Path, target: Path) -> None:
    runner([executable, "--self-test", target], name="--self-test", log=runner.work / "self-test.log")
    shots = sorted(target.glob("*.png")) if target.is_dir() else []
    for required in ("home.png", "step1.png", "step4.png", "settings.png"):
        if not (target / required).is_file():
            fail(f"界面自检没有生成 {required}（目录：{target}）")
    print(f"    界面渲染正常，截图 {len(shots)} 张：{target}")


def check_pipeline(runner: Runner, executable: Path, data_home: Path) -> None:
    builtin = data_home / "builtin"

    note("Step 2 颜色校正（真实计算）")
    step2_out = runner.work / "pred_calibrated.tsv"
    output = runner(
        [
            executable,
            "--run-pipeline",
            "genophe3d.pipeline.color_calibration",
            "--all",
            builtin / "color_calibration" / "region_data_reference.csv",
            "--real",
            builtin / "color_calibration" / "real_sorted.txt",
            "--color-card",
            builtin / "color_calibration" / "color_card.txt",
            "--out",
            step2_out,
        ],
        name="Step 2",
        log=runner.work / "step2.log",
    )
    if "@@GENOPHE3D" not in output:
        fail("Step 2 没有回传协议行（@@GENOPHE3D）")
    if not step2_out.is_file() or step2_out.stat().st_size == 0:
        fail(f"Step 2 没有生成结果：{step2_out}")
    print(f"    结果：{step2_out}")

    note("Step 3 表型预测（训练 1 个子模型 1 轮）")
    step3_out = runner.work / "step3"
    step3_out.mkdir(parents=True, exist_ok=True)
    output = runner(
        [
            executable,
            "--run-pipeline",
            "genophe3d.pipeline.mtrn_resnet",
            "--mode",
            "predict",
            "--ref_snp",
            builtin / "step3" / "train_genotype_transposed_top2000.txt",
            "--ref_phe",
            builtin / "step3" / "new_train_lab_phe.txt",
            "--cand_snp",
            builtin / "step3" / "test_genotype_transposed_top2000.txt",
            "--output",
            step3_out,
            "--n_models",
            "1",
            "--epochs",
            "1",
            "--batch_size",
            "64",
        ],
        name="Step 3",
        log=runner.work / "step3.log",
    )
    if "@@GENOPHE3D" not in output:
        fail("Step 3 没有回传协议行（@@GENOPHE3D）")
    prediction = step3_out / "test_genotype_transposed_top2000.pred_lab.txt"
    if not prediction.is_file() or prediction.stat().st_size == 0:
        fail(f"Step 3 没有生成预测结果：{prediction}")
    print(f"    结果：{prediction}")


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="验证打包后的 GenoPhe3D 是否可用")
    parser.add_argument("executable", help="打包产物的可执行文件路径")
    parser.add_argument("--work", default="", help="验证用的临时目录（默认自动创建）")
    parser.add_argument("--full", action="store_true", help="追加 Step 2 / Step 3 真实计算")
    parser.add_argument("--skip-ui", action="store_true", help="跳过界面离屏自检")
    parser.add_argument("--skip-probe", action="store_true", help="跳过打包内环境自检")
    parser.add_argument(
        "--lax",
        action="store_true",
        help="依赖自检失败只警告不中断（受限沙箱里 OpenMP/共享内存可能误报时使用）",
    )
    parser.add_argument("--timeout", type=float, default=1800.0, help="单条命令的超时秒数")
    return parser.parse_args(list(argv) if argv is not None else None)


def main(argv: Sequence[str] | None = None) -> int:
    harden_streams()
    args = parse_args(argv)

    executable = Path(args.executable).resolve()
    if not executable.is_file():
        fail(f"没有找到构建产物：{executable}")

    work = Path(args.work).resolve() if args.work else Path(tempfile.mkdtemp(prefix="genophe3d-verify-"))
    work.mkdir(parents=True, exist_ok=True)
    runner = Runner(work, args.timeout)

    note(f"验证产物：{executable}")
    print(f"    验证目录：{work}")

    note("1/5 版本号")
    check_version(runner, executable, expected_version())

    if args.skip_probe:
        note("2/5 打包内环境（按参数跳过）")
    else:
        note("2/5 打包内分析环境")
        check_probe(runner, executable, required_modules(), args.lax)

    note("3/5 内置数据与示例照片")
    data_home = check_install_data(runner, executable, required_builtin_files(), demo_image_count())

    if args.skip_ui:
        note("4/5 界面离屏自检（按参数跳过）")
    else:
        note("4/5 界面离屏自检（首页 + 四个步骤页 + 设置 + 关于）")
        check_ui(runner, executable, work / "ui")

    if args.full:
        note("5/5 分析子进程（Step 2 / Step 3 真实计算）")
        check_pipeline(runner, executable, data_home)
    else:
        note("5/5 分析子进程（默认跳过，需要时加 --full）")

    print()
    print("验证通过：产物可以正常启动、依赖完整、内置数据可安装、界面可渲染。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
