"""Single-user library and research workflows."""
import hashlib
import io
import json

from fastapi import APIRouter, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field

from core import answer, citation, extract, index_missing, sample
from database import connect
from review import csv_export, matrix, project, render

router = APIRouter(prefix="/api")
LIMIT = 40 * 1024 * 1024


@router.post("/upload")
def upload(file: UploadFile):
    data = file.file.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise HTTPException(413, "PDF exceeds 40 MiB.")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(422, "Expected a PDF.")
    key = hashlib.sha256(data).hexdigest()
    try:
        chunks = extract(data)
    except Exception as exc:
        raise HTTPException(422, "Cannot read text. Check encryption or apply OCR.") from exc
    with connect() as db:
        created = db.execute("""INSERT INTO papers(id,title,pdf) VALUES (%s,%s,%s)
            ON CONFLICT DO NOTHING RETURNING id""", (key, file.filename or "paper.pdf", data)).fetchone()
        if created:
            db.cursor().executemany("INSERT INTO passages(paper,page,body) VALUES (%s,%s,%s)",
                                    [(key, page, text) for page, text in chunks])
    return {"id": key, "created": bool(created)}


@router.post("/index")
def build_index():
    try:
        index_missing(connect)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(503, "Check nomic-embed-text and retry to resume.") from exc
    return {"ready": True}


def paper(key):
    with connect() as db:
        row = db.execute("SELECT title,pdf FROM papers WHERE id=%s", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Paper not found")
    return row


@router.get("/pdf/{key}")
def pdf(key: str):
    return Response(paper(key)[1], media_type="application/pdf",
                    headers={"Content-Disposition": "inline", "Cache-Control": "no-store"})


@router.get("/bib/{key}")
def bib(key: str):
    title, data = paper(key)
    return Response(citation(data, key, title)[1], media_type="text/plain",
                    headers={"Content-Disposition": "attachment; filename=paper.bib"})


class Preview(BaseModel):
    key: str
    page: int = Field(ge=1)
    text: str = Field(max_length=50000)


@router.post("/preview")
def preview(body: Preview):
    data = paper(body.key)[1]
    try:
        image, found = render(data, body.page, body.text)
        output = io.BytesIO()
        image.save(output, format="PNG")
    except Exception as exc:
        raise HTTPException(422, "Open the original PDF to check this page.") from exc
    return Response(output.getvalue(), media_type="image/png",
                    headers={"X-Match": str(int(found))})


class Details(BaseModel):
    notes: str
    collection: str
    tags: list[str]


@router.get("/details/{key}")
def details(key: str):
    with connect() as db:
        row = db.execute("SELECT notes,collection,tags FROM papers WHERE id=%s", (key,)).fetchone()
    if not row:
        raise HTTPException(404, "Paper not found")
    return Details(notes=row[0], collection=row[1], tags=row[2])


@router.post("/details/{key}")
def save(key: str, body: Details):
    tags = sorted({t.strip().casefold() for t in body.tags if t.strip()})
    with connect() as db:
        db.execute("UPDATE papers SET notes=%s,collection=%s,tags=%s WHERE id=%s",
                   (body.notes, body.collection.strip(), tags, key))
    return {"saved": True}


def generate(prompt, hits):
    try:
        return answer(prompt, hits)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise HTTPException(503, "Start Ollama and pull llama3.2:3b to continue.") from exc


def passages(key):
    with connect() as db:
        rows = db.execute("""SELECT title,page,body,p.id FROM passages c JOIN papers p
            ON p.id=c.paper WHERE p.id=%s ORDER BY c.id""", (key,)).fetchall()
    if not rows:
        raise HTTPException(404, "Paper has no passages")
    return rows


@router.post("/summary/{key}")
def summary(key: str):
    hits = sample(passages(key))
    return {"hits": hits, "questions": generate(
        "Summarize goals, methods, findings and limitations using only these excerpts.", hits)}


class Compare(BaseModel):
    keys: list[str] = Field(min_length=2, max_length=4)
    focus: str = Field(max_length=250, default="")
    action: str = "matrix"


@router.post("/compare")
def compare(body: Compare):
    if len(set(body.keys)) != len(body.keys):
        raise HTTPException(422, "Choose distinct papers.")
    table, hits = matrix({key: passages(key) for key in body.keys}, body.focus)
    if body.action == "csv":
        return Response(csv_export(table), media_type="text/csv")
    if body.action == "zip":
        refs = {}
        for key in body.keys:
            title, data = paper(key)
            refs[key] = citation(data, key, title)[1]
        return Response(project(table, refs), media_type="application/zip")
    analysis = ""
    if body.action == "gaps" and hits:
        analysis = generate("Compare results and limitations. Label potential gaps as hypotheses. "
                            "Never infer novelty from missing evidence. Focus: " + body.focus,
                            [(t, p, b[:600]) for t, p, b, _ in hits])
    return {"table": table, "hits": hits, "questions": analysis}


@router.get("/history")
def history(key: str = "", before: int = 9223372036854775807):
    with connect() as db:
        rows = db.execute("""SELECT id,question,response,evidence FROM chat_turns
            WHERE scope=%s AND id<%s ORDER BY id DESC LIMIT 20""", (key, before)).fetchall()
    return [dict(id=i, question=q, response=a, hits=h) for i, q, a, h in reversed(rows)]


def fuse(*lists):
    scores = {}
    for rows in lists:
        for rank, row in enumerate(dict.fromkeys(rows), 1):
            scores[row] = scores.get(row, 0) + 1 / (60 + rank)
    return sorted(scores, key=scores.get, reverse=True)[:7]


def chat(query, search):
    prior = history(query.key)[-3:]
    context = [(t["question"], t["response"][:400]) for t in prior]
    hits = search(query)["hits"]
    if prior and (not hits or len(query.text.split()) <= 7):
        earlier = [tuple(r) for r in prior[-1]["hits"]]
        hits = fuse(hits[:4], earlier[:3])
    if not hits:
        raise HTTPException(422, "No evidence found. Try a keyword from your papers.")
    prompt = ("Use previous turns only to interpret the question. Cite only current excerpts. "
              "Conversation: " + json.dumps(context) + "\nQuestion: " + query.text)
    response = generate(prompt, hits)
    with connect() as db:
        turn = db.execute("""INSERT INTO chat_turns(scope,question,response,evidence)
            VALUES (%s,%s,%s,%s::jsonb) RETURNING id""",
                          (query.key, query.text, response, json.dumps(hits))).fetchone()[0]
    return dict(id=turn, question=query.text, response=response, hits=hits)
