"""依赖声明所有权（离线）：第三方导入均有自声明，不依赖 SDK 传递依赖。"""

import ast
import re
import sys
import tomllib
from importlib import metadata
from pathlib import Path

from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parent.parent
PYPROJECT = ROOT / "pyproject.toml"
PACKAGE = ROOT / "BilibiliAdapter"

# 导入名 → 发行包名
IMPORT_DISTRIBUTIONS = {
    "bilibili_api": "bilibili-api-python",
    "qrcode": "qrcode",
}

# 框架为软依赖，不声明
SOFT_DEPENDENCY_IMPORTS = {"ErisPulse"}

# SDK 路由处理器契约：SDK 的 HTTP 路由基于 FastAPI（SDK 自身声明的依赖）
SDK_ROUTER_CONTRACT_IMPORTS = {"fastapi"}


def _declared():
    data = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    return [Requirement(raw) for raw in data["project"]["dependencies"]]


def _canonical(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def _third_party_imports():
    names = set()
    for path in PACKAGE.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names.update(alias.name.split(".")[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                names.add(node.module.split(".")[0])
    return {
        name
        for name in names
        if name not in sys.stdlib_module_names
        and name not in SOFT_DEPENDENCY_IMPORTS
        and name not in SDK_ROUTER_CONTRACT_IMPORTS
    }


def _require(name):
    for req in _declared():
        if _canonical(req.name) == name:
            return req
    return None


def test_third_party_imports_have_declared_owners():
    declared = {_canonical(req.name) for req in _declared()}
    for module in sorted(_third_party_imports()):
        assert module in IMPORT_DISTRIBUTIONS, f"第三方导入 {module} 未登记发行包"
        assert _canonical(IMPORT_DISTRIBUTIONS[module]) in declared, (
            f"{module} 的发行包 {IMPORT_DISTRIBUTIONS[module]} 未在 dependencies 声明"
        )


def test_apscheduler_declared_with_3x_window():
    # bilibili_api.session 导入期执行 from apscheduler.schedulers.asyncio import AsyncIOScheduler；
    # apscheduler 4.x 无 schedulers 包。
    req = _require("apscheduler")
    assert req is not None, "APScheduler 未在 dependencies 声明"
    assert req.specifier.contains("3.10.4"), "声明窗口需覆盖 3.10.4"
    assert not req.specifier.contains("4.0.0a6", prereleases=True), "声明窗口需排除 4.x 预发布"


def test_installed_apscheduler_matches_declared_window():
    req = _require("apscheduler")
    assert req is not None, "APScheduler 未在 dependencies 声明"
    installed = metadata.version("APScheduler")
    assert req.specifier.contains(installed, prereleases=True), (
        f"已安装 APScheduler {installed} 不满足 {req.specifier}"
    )
    from apscheduler.schedulers.asyncio import AsyncIOScheduler

    assert AsyncIOScheduler is not None
