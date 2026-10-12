"""Streamlit UI: dynamic RAG retrieval and grounded answers for uploaded documents."""
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from chunking import chunk_basic, chunk_structured  # noqa: E402
from config import COLLECTION_BASIC, COLLECTION_STRUCTURED, RECIPE_DIR, REFUSAL_THRESHOLD  # noqa: E402
from guardrails import answer_question  # noqa: E402
from loader import load_corpus_from_sources, load_recipe  # noqa: E402
from retrieve import dietary_filter, search  # noqa: E402
from router import route_model  # noqa: E402
from spans import SpanRecorder  # noqa: E402
from trace_store import span_table  # noqa: E402
from store import get_collection, reset_collection, upsert_chunks  # noqa: E402
from tracing import append_trace, build_trace  # noqa: E402

st.set_page_config(page_title="Recipe RAG", layout="wide")
st.title("Recipe RAG — Dynamic Document Q&A")


@st.cache_data
def all_tags():
    tags = set()
    recipes = load_corpus_from_sources([RECIPE_DIR])
    for r in recipes:
        tags.update(r.dietary_tags)
    return sorted(tags)


with st.sidebar:
    st.header("Upload Documents")
    uploaded_files = st.file_uploader(
        "Upload files (PDF, DOCX, TXT, MD, JSON, CSV, etc.)",
        type=["pdf", "docx", "doc", "md", "txt", "json", "csv", "html"],
        accept_multiple_files=True,
        help="Upload document files to ingest dynamically into ChromaDB",
    )
    if uploaded_files:
        if st.button("Ingest Uploaded Files", type="primary"):
            count = 0
            RECIPE_DIR.mkdir(parents=True, exist_ok=True)
            for file_obj in uploaded_files:
                save_path = RECIPE_DIR / file_obj.name
                save_path.write_bytes(file_obj.getvalue())
                recipe = load_recipe(save_path)
                basic_chunks = chunk_basic(recipe)
                struct_chunks = chunk_structured(recipe)

                for name, chunks in (
                    (COLLECTION_BASIC, basic_chunks),
                    (COLLECTION_STRUCTURED, struct_chunks),
                ):
                    try:
                        coll = get_collection(name)
                    except Exception:
                        coll = reset_collection(name)
                    upsert_chunks(coll, chunks)
                count += 1
            st.success(f"Successfully ingested {count} file(s) into ChromaDB!")
            st.cache_data.clear()

    st.divider()
    st.header("Retrieval settings")
    strategy = st.radio("Chunking strategy", ["structured", "basic"], index=0)
    mode = st.radio("Search mode", ["semantic", "bm25", "hybrid"], index=0,
                    help="semantic = vector similarity · bm25 = keyword matching · "
                         "hybrid = RRF fusion of both")
    k = st.slider("Top-K", 1, 10, 5)
    rerank = st.checkbox(
        "Rerank",
        value=True,
        help="Retrieve a wider pool, then rescore with BM25 (unit synonyms), "
             "query-term coverage, and a section prior (quantity→Ingredients, "
             "time→Method, substitute→Notes). Cosine is unchanged for the gate.",
    )
    tag = st.selectbox("Filter by dietary_tags", ["(none)"] + all_tags())
    threshold = st.slider("Refusal threshold (cosine similarity)", 0.0, 1.0,
                          REFUSAL_THRESHOLD, 0.01)
    st.caption("The threshold gate refuses before spending an LLM call when the "
               "best chunk is too far away.")


question = st.text_input(
    "Question",
    value="",
    placeholder="Ask a question about your uploaded documents...",
)

if question:
    where = None if tag == "(none)" else dietary_filter(tag)
    recorder = SpanRecorder()
    try:
        hits = search(question, strategy=strategy, k=k, where=where, mode=mode, rerank=rerank, recorder=recorder)
    except Exception:
        hits = []
        st.info("No indexed documents found yet. Please upload files (PDF, DOCX, MD, TXT) in the sidebar to start!")

    if hits:
        st.subheader(f"Retrieved chunks ({len(hits)})")
        if where:
            st.caption(f"Chroma filter applied: `{where}`")
        if rerank:
            st.caption("Rerank on: first-stage pool fused with BM25, coverage, "
                       "and section prior. `was` is the rank before rerank.")

        st.dataframe(
            [
                {
                    "rank": h["rank"],
                    "was": h.get("retrieve_rank", h["rank"]),
                    "chunk_id": h["chunk_id"],
                    "recipe_id": h["metadata"].get("recipe_id", ""),
                    "recipe": h["metadata"].get("recipe_title", ""),
                    "section": h["metadata"].get("section", ""),
                    "cuisine": h["metadata"].get("cuisine", ""),
                    "dietary_tags": h["metadata"].get("dietary_tags", ""),
                    "score": h["score"],
                    "rerank": h.get("rerank_score"),
                }
                for h in hits
            ],
            use_container_width=True,
            hide_index=True,
        )

        for h in hits:
            with st.expander(
                f"{h['rank']}. {h['chunk_id']} — score {h['score']:.4f}"
                + (f" (was #{h['retrieve_rank']})" if h.get("retrieve_rank") else "")
            ):
                st.code(h["text"])

        if st.button("Generate grounded answer", type="primary"):
            with st.spinner("Asking the model…"):
                decision = route_model(question, where=where)
                result = answer_question(question, hits, threshold=threshold, recorder=recorder, model=decision["model"])
            trace = append_trace(
                build_trace(
                    question,
                    hits,
                    result,
                    strategy=strategy,
                    mode=mode,
                    k=k,
                    threshold=threshold,
                    where=where,
                    rerank=rerank,
                    question_meta={"source": "ui"},
                    recorder=recorder,
                    route=decision,
                )
            )
            st.caption(
                f"trace_id `{trace['trace_id']}` · model {trace['model']} ({decision['tier']}: {decision['reason']}) · "
                f"{trace['total_ms']:.0f} ms · ${trace['total_cost_usd']:.6f}"
            )
            with st.expander("Spans: time and cost per step"):
                st.dataframe(span_table(trace), use_container_width=True, hide_index=True)

            if result["error"]:
                st.error(result["error"])
            elif result["refused"]:
                st.warning(f"Refused (gate: {result['refused_by']})")
                st.write(result["answer"])
            else:
                st.success("Answer")
                st.write(result["answer"])
                c = result["citations"]
                if c:
                    st.caption(
                        f"Citations {c['cited']} — valid: {c['valid']}; "
                        f"unknown chunk_ids: {c['unknown_chunk_ids'] or 'none'}; "
                        f"recipe_id mismatches: {c['recipe_id_mismatches'] or 'none'}"
                    )
    elif question and not hits:
        st.warning("No matching content found for your query. Try uploading a relevant document or lowering the refusal threshold.")
else:
    st.info("👈 Upload your documents (PDF, DOCX, MD, TXT, etc.) in the sidebar and type a question above!")

