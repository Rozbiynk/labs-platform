#!/usr/bin/env python3
"""labs/week*/lab*.md -> docs/src/weekN/labN.md + docs/mkdocs.yml (навигация).

Раздел «Спецификация для реализации проверок» вырезается, таблица критериев
строится из front matter, чтобы баллы на сайте не расходились с кодом проверок.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import labmeta  # noqa: E402

DOCS = ROOT / "docs"
SRC = DOCS / "src"


def page(lab: dict) -> str:
    meta = lab["meta"]
    body = labmeta.replace_criteria(labmeta.strip_spec(lab["body"]), meta)
    head = f"---\ntitle: \"{meta['id']}. {meta['title']}\"\n---\n\n"
    return head + body.lstrip()


def main() -> int:
    labs = labmeta.load_all(ROOT / "labs")
    for old in SRC.glob("week*"):
        shutil.rmtree(old)
    nav: dict[int, list[tuple[str, str]]] = {}
    for lab in labs:
        meta = lab["meta"]
        rel = f"week{meta['week']}/{meta['module']}.md"
        out = SRC / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        text = page(lab)
        if "Спецификация для реализации проверок" in text:
            raise SystemExit(f"{rel}: спецификация не вырезана")
        out.write_text(text, encoding="utf-8")
        nav.setdefault(meta["week"], []).append((f"{meta['id']}. {meta['title']}", rel))

    lines = ["nav:", "  - Главная: index.md"]
    for week, items in sorted(nav.items()):
        lines.append(f"  - Неделя {week}:")
        for title, rel in items:
            lines.append(f"    - {json.dumps(title, ensure_ascii=False)}: {rel}")
    lines.append("  - Прогресс: dashboard.md")
    base = (DOCS / "mkdocs.base.yml").read_text(encoding="utf-8")
    base = re.sub(r"^(  - )(assets/[\w.-]+\.(?:js|css))$", _versioned, base, flags=re.M)
    (DOCS / "mkdocs.yml").write_text(
        "# Сгенерировано tools/build_docs.py из mkdocs.base.yml — не править.\n"
        + base.rstrip() + "\n\n" + "\n".join(lines) + "\n",
        encoding="utf-8",
    )
    print(f"страниц лаб: {len(labs)}")
    return 0


def _versioned(m):
    """Свои assets без хэша в имени: ?v=<хэш содержимого>. Cloudflare держит их в кэше браузера 4 часа
    (Browser Cache TTL зоны перекрывает Cache-Control ориджина), новая версия должна идти по новому URL."""
    digest = hashlib.sha256((SRC / m.group(2)).read_bytes()).hexdigest()[:10]
    return f"{m.group(1)}{m.group(2)}?v={digest}"


if __name__ == "__main__":
    raise SystemExit(main())
