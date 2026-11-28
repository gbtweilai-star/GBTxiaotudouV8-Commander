# conftest.py —— 测试隔离 store 自动注入（quick_scan T 面判据要求）
# 背景：gbt_allinone/tests 的 unittest 有 import 守卫（拒绝绑生产 store），
# 但 conftest 层从未自动设 GBT_STORE_DIR —— 谁直接跑 pytest 都会先撞守卫。
# 这里做成自动的：pytest 收集前自动指到临时隔离 store，并如实打印（不许静默）。
import os
import tempfile
from pathlib import Path

if not os.environ.get("GBT_STORE_DIR"):
    _iso = Path(tempfile.gettempdir()) / "gbt_test_store_conftest"
    _iso.mkdir(parents=True, exist_ok=True)
    os.environ["GBT_STORE_DIR"] = str(_iso)
    print(f"[conftest] GBT_STORE_DIR 未设 → 自动指到隔离 store：{_iso}")
