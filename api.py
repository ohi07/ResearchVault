"""ResearchVault local discovery API."""
import json
import os
import re
from contextlib import asynccontextmanager
from urllib.parse import quote, urlencode
from urllib.request import urlopen

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from core import answer, retrieve, semantic
from database import connect, initialize
from workspace import chat, fuse, router


@asynccontextmanager
async def lifespan(app):
    with connect() as db:
        initialize(db)
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


@app.middleware("http")
async def local_only(request: Request, call_next):
    origin = request.headers.get("origin")
    if origin and origin != "http://" + request.headers["host"]:
        return JSONResponse({"detail": "Use the local workspace"}, status_code=403)
    if request.method == "POST" and request.headers.get("x-vault") != "local":
        return JSONResponse({"detail": "Missing local header"}, status_code=403)
    return await call_next(request)


class Query(BaseModel):
    text: str = Field(min_length=1, max_length=500, pattern=r"\S")
    key: str = ""
    hybrid: bool = True
    questions: bool = False


@app.post("/api/search")
def search(query: Query):
    with connect() as db:
        rows = db.execute("""SELECT title,page,body,p.id FROM passages c JOIN papers p
            ON p.id=c.paper WHERE (%s::text='' OR p.id=%s) ORDER BY c.id""",
                          (query.key, query.key)).fetchall()
    hits = retrieve(query.text, rows)
    mode = "Keyword"
    if rows and query.hybrid:
        try:
            vectors = semantic(connect, query.text, query.key, list({r[3] for r in rows}))
            if vectors:
                mode = "Hybrid" if hits else "Semantic"
                hits = fuse(hits, vectors)
            else:
                mode = "Keyword · index papers in Library for hybrid results"
        except (ValueError, TypeError, KeyError, OSError):
            mode = "Keyword · embeddings unavailable"
    result = ""
    if hits and query.questions:
        try:
            result = answer("Propose three testable research questions on " + query.text +
                            ". Cite evidence motivating each, specify a metric and baseline, "
                            "and do not claim novelty.", hits)
        except (OSError, ValueError, KeyError, TypeError):
            result = "Ollama unavailable. Review the passages below."
    return {"hits": hits, "mode": mode, "questions": result}


DOI = r"10\.\d{4,9}/[-._;()/:a-zA-Z0-9]+"


def fetch(url):
    with urlopen(url, timeout=10) as response:
        return json.loads(response.read(4000000))


def metadata(doi):
    info = {"doi": doi, "refs": [], "sources": []}
    try:
        work = fetch("https://api.crossref.org/works/" + quote(doi, safe="/"))["message"]
        info.update(title=(work.get("title") or [""])[0],
                    refs=[r["DOI"].lower() for r in work.get("reference", []) if r.get("DOI")])
        info["sources"].append("Crossref")
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    try:
        params = {"api_key": os.getenv("OPENALEX_API_KEY", "")}
        url = "https://api.openalex.org/works/https://doi.org/" + quote(doi, safe="/")
        item = fetch(url + ("?" + urlencode(params) if params["api_key"] else ""))
        info.update(title=item.get("display_name") or info.get("title", ""),
                    year=item.get("publication_year"), citations=item.get("cited_by_count"),
                    authors=[a["author"]["display_name"] for a in item.get("authorships", [])])
        info["sources"].append("OpenAlex")
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    if not info["sources"]:
        raise HTTPException(502, "No provider returned metadata. Check DOI and connectivity.")
    return info


class Lookup(BaseModel):
    doi: str = Field(pattern="^"+DOI+"$", max_length=200)


@app.post("/api/papers/{key}")
def lookup(key: str, body: Lookup):
    with connect() as db:
        if not db.execute("SELECT 1 FROM papers WHERE id=%s", (key,)).fetchone():
            raise HTTPException(404, "Paper missing")
    info = metadata(body.doi.lower())
    with connect() as db:
        db.execute("UPDATE papers SET info=%s::jsonb WHERE id=%s", (json.dumps(info), key))
    return {"sources": info["sources"]}


def library(rows):
    papers = []
    for key, name, info, front, *extra in rows:
        match = re.search(DOI, front or "")
        guess = match.group().rstrip(".,;") if match else ""
        papers.append(dict(id=key, name=name, guess=guess, info=dict(info or {}),
                           collection=extra[0] if extra else "", tags=extra[1] if extra else []))
    for p in papers:
        refs = set(p["info"].pop("refs", []))
        p["links"] = [t["id"] for t in papers if t != p and t["info"].get("doi") in refs]
    return papers


@app.get("/api/papers")
def papers():
    with connect() as db:
        return library(db.execute("""SELECT id,title,info,
            (SELECT body FROM passages WHERE paper=p.id AND page=1 ORDER BY id LIMIT 1), collection, tags
            FROM papers p ORDER BY added DESC""").fetchall())


@app.get("/health")
def health():
    with connect() as db:
        db.execute("SELECT 1")
    return {"ready": True}


app.include_router(router)


@app.post("/api/chat")
def converse(query: Query):
    query.questions = False
    return chat(query, search)


app.mount("/", StaticFiles(directory="web", html=True))
