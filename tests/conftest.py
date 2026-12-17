import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "cli"))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests" / "fixtures"))

import export_labs  # noqa: E402
from labcheck import runner  # noqa: E402
from labcheck.checklib import Ctx, Proc, _real_run  # noqa: E402


@pytest.fixture(scope="session")
def labs(tmp_path_factory):
    out = tmp_path_factory.mktemp("labs")
    export_labs.export_cli(ROOT / "labs", out, strict=False)
    return {l["id"]: l for l in runner.load_labs(out)}


class FakeRunner:
    """Подмена внешних команд: ключ — кортеж аргументов (или его префикс)."""

    def __init__(self, table=None, default=None):
        self.table = dict(table or {})
        self.default = default  # None — выполнить по-настоящему (скрипты ученика в тестах)
        self.calls = []

    def __call__(self, args, timeout, cwd):
        self.calls.append(tuple(args))
        key = tuple(args)
        while key:
            if key in self.table:
                v = self.table[key]
                return v(args) if callable(v) else v
            key = key[:-1]
        return self.default if self.default is not None else _real_run(args, timeout, cwd)


@pytest.fixture
def fake():
    return FakeRunner


def score(lab, ctx):
    res = runner.run_lab(lab, ctx)
    return res["score"], {c["id"]: c for c in res["checks"]}


@pytest.fixture
def run_checks():
    return score


@pytest.fixture
def ctx_for():
    def make(lab, **kw):
        return Ctx.for_lab(lab, **kw)
    return make
