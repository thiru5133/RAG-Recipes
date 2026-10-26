"""Pre-flight checks: is this machine, and this index, in a state where the numbers mean anything?

The index is the part that silently drifts. The Streamlit upload and `ingest.py --append` add
chunks that are not in data/recipes, and nothing complained when a "six recipe cards" app
answered from a seventh document. `check_index` compares what is indexed with what is on disk.
"""
from __future__ import annotations

import os
from typing import Dict, List

from config import CHROMA_DIR, COLLECTION_BASIC, COLLECTION_STRUCTURED, RECIPE_DIR, ROOT


def corpus_ids() -> List[str]:
    from loader import load_corpus

    return sorted(r.recipe_id for r in load_corpus(RECIPE_DIR))


def index_report() -> Dict:
    """Per collection: chunk count and recipe ids, compared with the cards on disk."""
    from store import get_collection

    expected = set(corpus_ids())
    out: Dict = {"expected": sorted(expected), "collections": {}}
    for name in (COLLECTION_BASIC, COLLECTION_STRUCTURED):
        try:
            metas = get_collection(name).get(include=["metadatas"])["metadatas"]
        except Exception as exc:  # collection missing or index unreadable
            out["collections"][name] = {"error": f"{type(exc).__name__}: {exc}"}
            continue
        found = {m.get("recipe_id") for m in metas}
        out["collections"][name] = {
            "chunks": len(metas),
            "foreign": sorted(x for x in found if x not in expected),
            "missing": sorted(expected - found),
        }
    return out


def check_all() -> List[Dict]:
    """Each check: {name, ok, detail, fix}."""
    checks: List[Dict] = []

    def add(name: str, ok: bool, detail: str, fix: str = "") -> None:
        checks.append({"name": name, "ok": ok, "detail": detail, "fix": fix})

    add("recipe cards on disk", RECIPE_DIR.exists() and any(RECIPE_DIR.glob("*.md")),
        f"{len(list(RECIPE_DIR.glob('*.md'))) if RECIPE_DIR.exists() else 0} cards in {RECIPE_DIR.relative_to(ROOT)}",
        "restore data/recipes from git")
    key = bool(os.environ.get("GROQ_API_KEY"))
    add("GROQ_API_KEY", key, "set" if key else "not set (answers, eval --live and the agents need it)",
        "copy .env.example to .env and paste a free Groq key")

    try:
        rep = index_report()
    except Exception as exc:
        add("index readable", False, f"{type(exc).__name__}: {exc}", "python main.py setup")
        return checks
    for name, c in rep["collections"].items():
        if "error" in c:
            add(f"index {name}", False, c["error"], "python main.py setup")
        elif c["foreign"] or c["missing"]:
            add(f"index {name}", False,
                f"{c['chunks']} chunks; recipes not on disk: {c['foreign'] or 'none'}; cards not indexed: {c['missing'] or 'none'}",
                "python main.py setup  (drops and rebuilds the index from data/recipes)")
        else:
            add(f"index {name}", True, f"{c['chunks']} chunks, exactly the {len(rep['expected'])} cards on disk")
    return checks
