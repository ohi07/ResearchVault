import io
from pypdf import PdfReader
from review import matrix, csv_export, project, render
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

    db.execute("ALTER TABLE papers ADD COLUMN IF NOT EXISTS collection text NOT NULL DEFAULT ''")
    db.execute("ALTER TABLE papers ADD COLUMN IF NOT EXISTS tags text[] NOT NULL DEFAULT '{}'")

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

def get_pdf(key):
    with connect() as db:
        return db.execute("SELECT pdf FROM papers WHERE id=%s", (key,)).fetchone()[0]


def reader(hits):
    if not hits:
        return
    choice = st.selectbox("Inspect a source", range(len(hits)), index=None,
                          format_func=lambda i: f"[{i+1}] {hits[i][0]} · p. {hits[i][1]}")
    if choice is None:
        return
    title, page, body, key = hits[choice]
    st.text(body)
    data = get_pdf(key)
    num = st.number_input("PDF page", 1, len(PdfReader(io.BytesIO(data)).pages),
                          page, key=f"page-{key}-{page}-{choice}")
    zoom = st.slider("Render resolution (DPI)", 75, 180, 110)
    try:
        image, found = render(data, num, body if page == num else "", zoom)
        if page == num and not found:
            st.caption("Could not align the excerpt. Check the page manually.")
        st.image(image)
    except Exception as exc:
        st.warning(f"Page preview unavailable. {exc}")
    st.download_button("Save source PDF", data, title, "application/pdf", key="source")


with connect() as db:
    labels = {key: (group, tags) for key, group, tags in
              db.execute("SELECT id,collection,tags FROM papers")}
group = st.sidebar.selectbox("Collection", [""] + sorted({g for g, _ in labels.values() if g}),
                             format_func=lambda g: g or "All collections")
tags = st.sidebar.multiselect("Filter by tags", sorted({t for _, ts in labels.values() for t in ts}))
titles = {k: v for k, v in titles.items() if (not group or labels[k][0] == group)
          and set(tags).issubset(labels[k][1])}
if not titles:
    st.info("No papers match. Clear the sidebar filters.")
    st.stop()

view = st.radio("Workspace", ["Library", "Compare papers"], horizontal=True)
if view == "Compare papers":
    selected = st.multiselect("Choose 2–4 papers", list(titles), max_selections=4,
                              format_func=lambda k: titles[k] + " · " + k[:6])
    focus = st.text_input("Optional focus keywords", placeholder="occlusion mobile cameras")
    if len(selected) < 2:
        st.stop()
    with connect() as db:
        papers = {k: db.execute("SELECT title,page,body,p.id FROM passages c JOIN papers p "
                               "ON p.id=c.paper WHERE p.id=%s ORDER BY c.id", (k,)).fetchall()
                  for k in selected}
    table, hits = matrix(papers, focus)
    st.caption("Keyword-selected excerpts. A missing match does not establish a research gap.")
    st.dataframe(table, hide_index=True, use_container_width=True)
    st.download_button("Download matrix CSV", csv_export(table), "review.csv", "text/csv")
    if st.checkbox("Prepare LaTeXuno project"):
        refs = {k: citation(get_pdf(k), k, titles[k])[1] for k in selected}
        st.download_button("Download source ZIP", project(table, refs), "review.zip", "application/zip")
    st.subheader("Comparison and potential gaps")
    st.caption("Hypotheses based only on these excerpts. Verify against the full papers and wider literature.")
    signature = (tuple(selected), focus)
    if st.button("Compare with Ollama", disabled=not hits):
        prompt = ("Compare methods and findings. Identify explicitly stated limitations and "
                  "suggest research questions grounded in those limitations. Label hypotheses. "
                  "Do not infer novelty from missing information. Focus: " + focus[:250])
        try:
            with st.spinner("Comparing evidence…"):
                result = answer(prompt, [(t+" "+k[:6], p, b[:600]) for t,p,b,k in hits])
                st.session_state.comparison = (signature, result)
        except errors:
            st.warning("Ollama unavailable. The matrix is still usable.")
    if st.session_state.get("comparison", (None,))[0] == signature:
        st.text(st.session_state.comparison[1])
    reader(hits)
    st.stop()

scope = st.selectbox(f"Search scope · {len(titles)} papers", [""] + list(titles),
                     format_func=lambda k: titles[k] + " · " + k[:6] if k else "All papers")
if scope:
    with connect() as db:
        notes, pdf = db.execute("SELECT notes,pdf FROM papers WHERE id=%s", (scope,)).fetchone()
    st.download_button("Download PDF", pdf, titles[scope], "application/pdf")
    with st.form("organize"+scope):
        folder = st.text_input("Collection", labels[scope][0])
        tag_text = st.text_input("Tags, comma separated", ", ".join(labels[scope][1]))
        if st.form_submit_button("Save organization"):
            new_tags = sorted({t.strip().casefold() for t in tag_text.split(",") if t.strip()})
            with connect() as db:
                db.execute("UPDATE papers SET collection=%s,tags=%s WHERE id=%s",
                           (folder.strip(), new_tags, scope))
            st.rerun()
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
    message = ""
    hits = None
    if summary:
        q = "Summarize objectives, methods, results and limitations. Flag missing information."
        st.caption("Based on up to seven passages sampled across this paper.")
    elif mode == "Semantic":
        try:
            hits = semantic(connect, q, scope, list(titles))
        except errors:
            st.warning("Embedding service unavailable. Using keyword search.")
    if hits is None:
        with connect() as db:
            rows = db.execute("""SELECT title,page,body,p.id FROM passages c JOIN papers p ON p.id=c.paper
                                 WHERE p.id=ANY(%s) ORDER BY c.id""", ([scope] if scope else list(titles),)).fetchall()
        hits = sample(rows) if summary else retrieve(q, rows)
    if not hits:
        st.warning("No matching text. Try a term from the paper.")
    elif ask or summary:
        try:
            with st.spinner("Reading excerpts…"):
                message = answer(q, hits)
        except (OSError, ValueError, KeyError):
            st.warning("Check Ollama connectivity and the llama3.2:3b model. Search results remain available.")
    st.session_state.search_result = ((scope, tuple(titles)), message, hits)
if st.session_state.get("search_result", (None,))[0] == (scope, tuple(titles)):
    _, message, hits = st.session_state.search_result
    if message:
        st.text(message)
    for i, (title, page, body, key) in enumerate(hits, 1):
        with st.container(border=True):
            st.text(f"[{i}]  {title}  ·  PDF page {page}")
            st.text(body)
    reader(hits)
