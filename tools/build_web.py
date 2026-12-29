"""Rebuild web/index.html from web/template.html + the shared sentence list.

Run after editing typingtester/data/sentences.txt:   python tools/build_web.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from typingtester import engine  # noqa: E402

template = (ROOT / "web" / "template.html").read_text(encoding="utf-8")
sentences = json.dumps(engine.load_sentences(), ensure_ascii=False, indent=0)
(ROOT / "web" / "index.html").write_text(template.replace("/*SENTENCES*/[]", sentences), encoding="utf-8")
print(f"web/index.html rebuilt with {len(engine.load_sentences())} sentences")
