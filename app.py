import hashlib
import os
import psycopg
import streamlit as st
from core import citation, sample, semantic, index_missing, extract, retrieve, answer

st.set_page_config(page_title="ResearchVault", page_icon="📚")
st.title("ResearchVault")
st.caption("Personal paper library  /  Local research assistant")


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"])


with connect() as db:
    db.execute("""CREATE TABLE IF NOT EXISTS papers(
        id text PRIMARY KEY, title text NOT NULL, pdf bytea NOT NULL,
        notes text DEFAULT '', added timestamptz DEFAULT now())""")
    db.execute("""CREATE TABLE IF NOT EXISTS passages(
        id serial PRIMARY KEY, paper text REFERENCES papers ON DELETE CASCADE,
        page int NOT NULL, body text NOT NULL)""")

    db.execute("CREATE EXTENSION IF NOT EXISTS vector")
    db.execute("ALTER TABLE passages ADD COLUMN IF NOT EXISTS embedding vector(768)")

with st.sidebar:
    st.header("Add papers")
    files = st.file_uploader("Text PDFs", type="pdf", accept_multiple_files=True)
    if st.button("Import", disabled=not files, type="primary"):
        for file in files:
            data = file.getvalue()
            key = hashlib.sha256(data).hexdigest()
            try:
                chunks = extract(data)
                with connect() as db:
                    inserted = db.execute("INSERT INTO papers(id,title,pdf) VALUES (%s,%s,%s) "
                                          "ON CONFLICT DO NOTHING RETURNING id",
                                          (key, file.name, data)).fetchone()
                    if inserted:
                        db.cursor().executemany("INSERT INTO passages(paper,page,body) VALUES (%s,%s,%s)",
                                                [(key, p, body) for p, body in chunks])
                st.success(file.name + (" imported" if inserted else " already present"))
            except Exception as exc:
                st.error(f"{file.name} — {exc}")

with connect() as db:
    titles = dict(db.execute("SELECT id,title FROM papers ORDER BY added DESC").fetchall())
if not titles:
    st.info("Open the sidebar to import your first PDF.")
    st.stop()

with connect() as db:
    total, ready = db.execute("SELECT count(*), count(embedding) FROM passages").fetchone()
a, b, c = st.columns(3)
a.metric("Papers", len(titles))
b.metric("Passages", total)
c.metric("Indexed", f"{ready}/{total}")
errors = (OSError, ValueError, KeyError, TypeError, psycopg.Error)
if ready < total and st.sidebar.button("Index missing passages"):
    try:
        with st.spinner("Building local embeddings…"):
            index_missing(connect)
        st.rerun()
    except errors:
        st.warning("Check nomic-embed-text and Ollama. Retry to resume indexing.")

scope = st.selectbox(f"Search scope · {len(titles)} papers", [""] + list(titles),
                     format_func=lambda k: titles[k] + " · " + k[:6] if k else "All papers")
if scope:
    with connect() as db:
        notes, pdf = db.execute("SELECT notes,pdf FROM papers WHERE id=%s", (scope,)).fetchone()
    st.download_button("Download PDF", pdf, titles[scope], "application/pdf")
    with st.expander("Citation draft"):
        doi, bib = citation(pdf, scope, titles[scope])
        st.caption("Verify the first-page DOI and PDF metadata before citing.")
        st.code(bib, language="text")
        st.download_button("Export BibTeX", bib, scope[:10]+".bib", "text/plain")
    with st.expander("Reading notes"):
        edited = st.text_area("Methods, findings and limitations", notes, key=scope)
        if st.button("Save notes"):
            with connect() as db:
                db.execute("UPDATE papers SET notes=%s WHERE id=%s", (edited, scope))
            st.success("Saved")

summary = bool(scope) and st.button("Summarize selected paper")
mode = st.radio("Retrieval", ["Keyword", "Semantic"] if ready == total else ["Keyword"],
                horizontal=True)
with st.form("query"):
    q = st.text_input("Question or keywords", placeholder="Which datasets were used for evaluation?")
    search = st.form_submit_button("Search excerpts")
    ask = st.form_submit_button("Ask Ollama", type="primary")
if summary or ((search or ask) and q.strip()):
    hits = None
    if summary:
        q = "Summarize objectives, methods, results and limitations. Flag missing information."
        st.caption("Based on up to seven passages sampled across this paper.")
    elif mode == "Semantic":
        try:
            hits = semantic(connect, q, scope)
        except errors:
            st.warning("Embedding service unavailable. Using keyword search.")
    if hits is None:
        with connect() as db:
            rows = db.execute("""SELECT title,page,body FROM passages c JOIN papers p ON p.id=c.paper
                                 WHERE %s::text='' OR p.id=%s ORDER BY c.id""", (scope, scope)).fetchall()
        hits = sample(rows) if summary else retrieve(q, rows)
    if not hits:
        st.warning("No matching text. Try a term from the paper.")
    elif ask or summary:
        try:
            with st.spinner("Reading excerpts…"):
                st.text(answer(q, hits))
        except (OSError, ValueError, KeyError):
            st.warning("Check Ollama connectivity and the llama3.2:3b model. Search results remain available.")
    for i, (title, page, body) in enumerate(hits, 1):
        with st.container(border=True):
            st.text(f"[{i}]  {title}  ·  PDF page {page}")
            st.text(body)
