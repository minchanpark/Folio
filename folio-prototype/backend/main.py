import json
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import concepts, discovery, engine
from .library import ROOT, UPLOADS, checked, corpus, db, files, index_pdf, ref, setup


@asynccontextmanager
async def lifespan(app):
    setup()
    with engine.running():
        for doc in files():
            discovery.prepare(doc["id"])
        yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])


@app.middleware("http")
async def origin(req: Request, call_next):
    if req.method != "GET" and req.headers.get("origin") not in (
        None,
        "http://" + req.headers["host"],
    ):
        return Response(status_code=403)
    resp = await call_next(req)
    resp.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.get("/api/library")
def library():
    return files()


@app.get("/api/find")
def find(q: str):
    q = q.strip().casefold()[:180]
    if not q:
        return []
    result = []
    with db() as c:
        for row in c.execute("SELECT doc,n,body FROM pages ORDER BY doc,n"):
            body = " ".join(row["body"].split())
            pos = body.casefold().find(q)
            if pos >= 0:
                result.append(
                    {
                        "doc": row["doc"],
                        "page": row["n"],
                        "text": body[max(pos - 35, 0) : pos + len(q) + 70],
                    }
                )
            if len(result) == 60:
                break
    return result


@app.get("/api/pdf/{key}")
def pdf(key: str):
    try:
        return FileResponse(checked(key), media_type="application/pdf")
    except ValueError:
        raise HTTPException(404)


@app.post("/api/upload")
def upload(file: UploadFile):
    name = Path(file.filename or "").name
    if (
        name.startswith(".")
        or not name.lower().endswith(".pdf")
        or len(name) > 180
        or file.file.read(5) != b"%PDF-"
    ):
        raise HTTPException(400, "PDF 파일을 선택해 주세요.")
    file.file.seek(0)
    dest = UPLOADS / (name[:-4] + ".pdf")
    if dest.exists():
        raise HTTPException(409, "같은 이름의 자료가 있습니다.")
    try:
        with dest.open("xb") as target:
            while chunk := file.file.read(2**20):
                if target.tell() + len(chunk) > 50 * 1024**2:
                    raise ValueError("50 MB 이하의 PDF를 선택해 주세요.")
                target.write(chunk)
        key = index_pdf(dest, dest.name)
        duplicate = checked(key) != dest
        if duplicate:
            dest.unlink()
    except FileExistsError:
        raise HTTPException(409, "중복 파일입니다.")
    except Exception as e:
        dest.unlink(missing_ok=True)
        raise HTTPException(
            400,
            str(e)
            if isinstance(e, ValueError)
            else "암호화되었거나 읽을 수 없는 PDF입니다.",
        )

    result = {"id": key, "duplicate": duplicate, "profiled": discovery.prepare(key)}
    try:
        keys = checked_scope(key, ",".join(d["id"] for d in files()))
        result["connections"] = concepts.upload_links(key, keys)
    except HTTPException as exc:
        # The upload has already committed. Keep it available even if an older file changed.
        result["connection_error"] = exc.detail
    return result


def checked_scope(doc: str, scope: str):
    keys = list(dict.fromkeys(scope.split(",")))
    if doc not in keys:
        raise HTTPException(400)
    try:
        for k in keys:
            checked(k)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    return keys


@app.get("/api/concepts/{doc}/{page}")
def page_concepts(doc: str, page: int, scope: str):
    keys = checked_scope(doc, scope)
    try:
        return {"concepts": concepts.page_links(doc, page, keys)}
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


@app.get("/api/related/{doc}/{page}")
def related(doc: str, page: int, scope: str):
    keys = checked_scope(doc, scope)
    rows = corpus(keys)
    if (doc, page) not in rows:
        raise HTTPException(404)
    text, v = rows[(doc, page)]
    pool = sorted(
        (
            (float(w @ v), k, s)
            for k, (s, w) in rows.items()
            if k[0] != doc and len(s) > 45
        ),
        reverse=True,
    )
    chosen = {}
    for sim, k, s in pool:
        if sim > 0.40 and k[0] not in chosen:
            chosen[k[0]] = ref(k, s)
    return {"body": text, "links": list(chosen.values())[:3]}


class Page(BaseModel):
    doc: str
    page: int = Field(ge=1)


class Ask(Page):
    q: str = Field(min_length=1, max_length=1200)
    thread: str = Field(max_length=55)
    selection: str = Field(default="", max_length=1400)
    other: Page | None = None
    scope: list[str] = Field(min_length=1, max_length=100)
    compare: bool = False


@app.post("/api/ask")
def ask(x: Ask):
    if x.doc not in x.scope or (x.other and x.other.doc not in x.scope):
        raise HTTPException(400)
    return StreamingResponse(engine.turn(x), media_type="application/x-ndjson")


@app.get("/api/history")
def history():
    allowed = {f["id"] for f in files()}
    with db() as c:
        return [
            dict(**json.loads(r["payload"]), id=r["id"], rating=r["rating"], at=r["at"])
            for r in c.execute("SELECT * FROM turns ORDER BY id")
            if set(json.loads(r["payload"])["scope"]) <= allowed
        ]


@app.post("/api/rate/{tid}/{value}")
def rate(tid: int, value: int):
    if value not in (-1, 0, 1):
        raise HTTPException(400)
    with db() as c:
        c.execute("UPDATE turns SET rating=? WHERE id=?", (value, tid))
    return {"rating": value}


for folder in ("cmaps", "standard_fonts", "wasm"):
    app.mount(
        "/pdfjs/" + folder,
        StaticFiles(directory=ROOT / "node_modules/pdfjs-dist" / folder),
    )
app.mount("/", StaticFiles(directory=ROOT / "dist", html=True))
