"""При сборке пакета кладёт в labcheck/_labs метаданные лаб и файлы проверок из ../labs."""
import subprocess
import sys
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py

HERE = Path(__file__).resolve().parent
EXPORT = HERE.parent / "tools" / "export_labs.py"


class BuildWithLabs(build_py):
    def run(self):
        if EXPORT.exists():
            subprocess.check_call([sys.executable, str(EXPORT), "--cli", str(HERE / "labcheck" / "_labs")])
        elif not (HERE / "labcheck" / "_labs" / "labs.json").exists():
            raise SystemExit("нет ../labs и готового labcheck/_labs: собирай из клона labs-platform")
        super().run()


setup(cmdclass={"build_py": BuildWithLabs})
