import hashlib
import hmac
import json
import re
import secrets
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import Depends, FastAPI, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, PlainTextResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from gxp.audit import verify_chain
from gxp.db.session import session
from gxp.investigate import investigate
from gxp.review import assessment_for, authenticate, reviewer, sign
from gxp.runtime import runtime

ROOT = Path(__file__).parent
templates = Jinja2Templates(directory=ROOT/"templates")
security = HTTPBasic()
secret = secrets.token_bytes(32)


def claim_parts(text, hits):
    sources = {f"[C{h['chunk_id']}]":h for h in hits}
    return [("source",sources[s]) if s in sources else ("text",s)
            for s in re.split(r"(\[C\d+\])",text)]


templates.env.filters["claim_parts"] = claim_parts


@asynccontextmanager
async def lifespan(app):
    with runtime() as services:
        app.state.services = services
        yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None,
              telemetry={"auto_configure":False,"tracing":False,"metrics":False,"logs":False})
app.mount("/static", StaticFiles(directory=ROOT/"static"), name="static")


def database(request):
    return session(request.app.state.services.settings.database_path)


def identity(request: Request, credentials: HTTPBasicCredentials=Depends(security)):
    with database(request) as db:
        try:
            return authenticate(db,credentials.username,credentials.password), credentials.username
        except PermissionError:
            raise HTTPException(401,"Sign in required",headers={"WWW-Authenticate":"Basic"})


def token(user):
    return hmac.new(secret,str(user[0]).encode(),hashlib.sha256).hexdigest()


def check_token(user, value):
    if not secrets.compare_digest(token(user),value):
        raise HTTPException(403,"Form expired")


def page(request,user,**values):
    with database(request) as db:
        broken = verify_chain(db)
    return templates.TemplateResponse(request=request,name="desk.html",context=dict(
        user=user,csrf=token(user),broken=broken,**values))


@app.exception_handler(PermissionError)
async def denied(request, exc):
    return PlainTextResponse("Record unavailable",status_code=403)


@app.exception_handler(ValueError)
async def invalid(request, exc):
    return PlainTextResponse(str(exc),status_code=422)


@app.get("/",response_class=HTMLResponse)
def desk(request:Request,user=Depends(identity)):
    with database(request) as db:
        ids = db.execute("SELECT assessment_id FROM assessment ORDER BY assessment_id DESC")
        records = []
        for (i,) in ids:
            try:
                status, *_ = assessment_for(db,user[0],i)
                records.append((i,status))
            except PermissionError:
                continue
    return page(request,user,view="intake",records=records)


@app.post("/intake")
def intake(request:Request,csrf:str=Form(), report:str=Form(""), occurred:date|None=Form(None),
           upload:UploadFile|None=None,user=Depends(identity)):
    check_token(user,csrf)
    if upload and upload.filename:
        if report.strip():
            raise ValueError("Choose pasted text or a file")
        report = upload.file.read(12001).decode("utf-8-sig")
    s = request.app.state.services
    with database(request) as db:
        i,_,_ = investigate(db,user[0],report,occurred,s.client,s.search,s.prompts,s.thresholds)
    return RedirectResponse(f"/record/{i}",303)


@app.get("/record/{i}")
def record(request:Request,i:int,user=Depends(identity)):
    with database(request) as db:
        status,evidence,_,_ = assessment_for(db,user[0],i)
        original, extraction = db.execute("""SELECT raw_text,extraction_json FROM deviation
            JOIN assessment USING(deviation_id) WHERE assessment_id=?""",(i,)).fetchone()
        can_sign = reviewer(db,user[0]) and status=="under_review"
        signed = db.execute("""SELECT username,decision,signed_at,signature_meaning,comment,edited_text
            FROM review JOIN app_user ON reviewer_user_id=user_id WHERE assessment_id=?""",(i,)).fetchone()
    return page(request,user,view="record",i=i,status=status,e=evidence,can_sign=can_sign,signed=signed,
                original=original,fields=json.loads(extraction)["fields"])


@app.post("/record/{i}/review")
def review(request:Request,i:int,csrf:str=Form(),password:str=Form(),decision:str=Form(),meaning:str=Form(),
           comment:str=Form(""),edited:str=Form(""),user=Depends(identity)):
    check_token(user,csrf)
    with database(request) as db:
        sign(db,user[1],password,i,decision,meaning,comment,edited)
    return RedirectResponse(f"/record/{i}",303)


@app.get("/audit")
def audit(request:Request,user=Depends(identity)):
    with database(request) as db:
        if not reviewer(db,user[0]):
            raise PermissionError()
        events = db.execute("SELECT seq,ts_utc,event_type,actor FROM audit_event ORDER BY seq DESC LIMIT 200").fetchall()
    return page(request,user,view="audit",events=events)


@app.get("/registry")
def registry(request:Request,user=Depends(identity)):
    with database(request) as db:
        rows = db.execute("SELECT model_id,sha256,licence FROM model_registry UNION ALL "
                          "SELECT prompt_id,sha256,'prompt' FROM prompt_registry").fetchall()
    return page(request,user,view="registry",rows=rows)


@app.get("/evaluation")
def evaluation(request:Request,user=Depends(identity)):
    path = Path("eval/report.md")
    return page(request,user,view="evaluation",report=path.read_text("utf-8") if path.exists() else "Awaiting evaluation.")
