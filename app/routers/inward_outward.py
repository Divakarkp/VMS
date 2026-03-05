from fastapi import APIRouter, Request, Form, Depends, UploadFile, File, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from starlette.status import HTTP_302_FOUND
from fastapi.templating import Jinja2Templates
from datetime import datetime, timedelta
import os
from app.database import SessionLocal
from app.models import InwardOutwardLog, utcnow
from app.utils.auth_utils import require_role
from pytz import timezone, utc

router = APIRouter()
templates = Jinja2Templates(directory="templates")
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def require_login(request: Request):
    if not request.session.get("user_id"):
        return False
    return True

def utc_to_ist(dt):
    if not dt:
        return "-"
    ist = timezone('Asia/Kolkata')
    if dt.tzinfo is None:
        dt = utc.localize(dt)
    else:
        dt = dt.astimezone(utc)
    return dt.astimezone(ist).strftime('%Y-%m-%d %H:%M')

templates.env.filters['utc_to_ist'] = utc_to_ist

# GET inward/outward logs
@router.get("/inward-outward", response_class=HTMLResponse)
def list_logs(request: Request, from_date: str = Query(None), to_date: str = Query(None), db: Session = Depends(get_db)):
    if not require_role(request, ["admin", "security"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    logs_query = db.query(InwardOutwardLog)
    selected_from = None
    selected_to = None
    if from_date:
        try:
            selected_from = datetime.strptime(from_date, "%Y-%m-%d")
            logs_query = logs_query.filter(InwardOutwardLog.timestamp >= selected_from)
        except Exception:
            pass
    if to_date:
        try:
            selected_to = datetime.strptime(to_date, "%Y-%m-%d")
            # Add one day to include the end date fully
            logs_query = logs_query.filter(InwardOutwardLog.timestamp < (selected_to + timedelta(days=1)))
        except Exception:
            pass
    logs = logs_query.order_by(InwardOutwardLog.timestamp.desc()).all()
    return templates.TemplateResponse("inward_outward.html", {"request": request, "logs": logs, "from_date": from_date, "to_date": to_date})

# GET add log form
@router.get("/inward-outward/add", response_class=HTMLResponse)
def add_log_form(request: Request):
    if not require_role(request, ["admin", "security"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    return templates.TemplateResponse("inward_outward_add.html", {"request": request})

# POST add log
@router.post("/inward-outward/add")
def add_log(
    request: Request,
    type: str = Form(...),
    description: str = Form(...),
    quantity: int = Form(0),
    vendor: str = Form(""),
    purpose: str = Form(""),
    document: UploadFile = File(None),
    db: Session = Depends(get_db)
):
    if not require_role(request, ["admin", "security"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    file_path = None
    if document:
        ext = os.path.splitext(document.filename)[1]
        safe_name = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{document.filename}"
        file_location = os.path.join(UPLOAD_DIR, safe_name)
        with open(file_location, "wb") as f:
            f.write(document.file.read())
        file_path = file_location
    log = InwardOutwardLog(
        type=type,
        description=description,
        quantity=quantity,
        vendor=vendor,
        purpose=purpose,
        document_url=file_path,
        timestamp=utcnow()
    )
    db.add(log)
    db.commit()
    return RedirectResponse(url="/inward-outward", status_code=HTTP_302_FOUND)

@router.post("/inward-outward/delete")
def delete_logs(request: Request, from_date: str = Form(...), to_date: str = Form(...), db: Session = Depends(get_db)):
    if not require_role(request, ["admin"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    try:
        start = datetime.strptime(from_date, "%Y-%m-%d")
        end = datetime.strptime(to_date, "%Y-%m-%d") + timedelta(days=1)
        db.query(InwardOutwardLog).filter(InwardOutwardLog.timestamp >= start, InwardOutwardLog.timestamp < end).delete(synchronize_session=False)
        db.commit()
    except Exception:
        pass
    return RedirectResponse(url="/inward-outward", status_code=HTTP_302_FOUND) 