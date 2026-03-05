from fastapi import APIRouter, Request, Form, Depends, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from starlette.status import HTTP_302_FOUND
from fastapi.templating import Jinja2Templates
from datetime import datetime
from app.database import SessionLocal
from app.models import Visitor, VisitLog, Employee
import qrcode
from app.utils.auth_utils import require_role
import os
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)
from sqlalchemy import and_, extract, delete
from app.models import Invitation
from app.models import Employee
from pytz import timezone, utc
import pytz

def utc_to_ist(dt):
    if not dt:
        return "-"
    ist = timezone('Asia/Kolkata')
    if dt.tzinfo is None:
        dt = utc.localize(dt)
    else:
        dt = dt.astimezone(utc)
    return dt.astimezone(ist).strftime('%Y-%m-%d %H:%M')

router = APIRouter()
templates = Jinja2Templates(directory="templates")
templates.env.filters['utc_to_ist'] = utc_to_ist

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

# Notification utility (placeholder)
def notify_host(host, visitor):
    print(f"[NOTIFY] Host {host.name} ({host.email}) notified of visitor {visitor.name} check-in.")

# GET visitor check-in form
@router.get("/visitor-checkin", response_class=HTMLResponse)
def checkin_form(request: Request, db: Session = Depends(get_db)):
    if not require_role(request, ["admin", "security", "reception"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    employees = db.query(Employee).order_by(Employee.name).all()
    # Pre-fill from invitation if present
    visitor_name = request.query_params.get('visitor_name', '')
    purpose = request.query_params.get('purpose', '')
    employee_id = request.query_params.get('employee_id', '')
    invitation_id = request.query_params.get('invitation_id', '')
    return templates.TemplateResponse("visitor_checkin.html", {"request": request, "employees": employees, "visitor_name": visitor_name, "purpose": purpose, "employee_id": employee_id, "invitation_id": invitation_id})

# POST visitor check-in
@router.post("/visitor-checkin")
def checkin_submit(
    request: Request,
    name: str = Form(...),
    mobile: str = Form(...),
    company: str = Form(...),
    address: str = Form(...),
    vehicle_no: str = Form(...),
    purpose: str = Form(...),
    id_proof: str = Form(...),
    id_number: str = Form(None),
    photo_data: str = Form(...),
    employee_id: str = Form(None),
    invitation_id: str = Form(None),
    db: Session = Depends(get_db)
):
    if not require_role(request, ["admin", "security", "reception"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    # Save base64 photo to file
    import base64
    import re
    photo_filename = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_photo.png"
    photo_path = os.path.join(UPLOAD_DIR, photo_filename)
    # Remove base64 header if present
    photo_data_clean = re.sub('^data:image/.+;base64,', '', photo_data)
    with open(photo_path, "wb") as f:
        f.write(base64.b64decode(photo_data_clean))
    # Convert employee_id to int if present and not empty
    employee_id_int = int(employee_id) if employee_id and employee_id.isdigit() else None
    visitor = Visitor(
        name=name,
        mobile=mobile,
        company=company,
        address=address,
        vehicle_no=vehicle_no,
        purpose=purpose,
        id_proof=id_proof,
        id_number=id_number,
        photo=photo_path,
        registered_at=datetime.utcnow()
    )
    db.add(visitor)
    db.commit()
    # Create visit log
    visit_log = VisitLog(visitor_id=visitor.id, employee_id=employee_id_int, checkin_time=datetime.now(pytz.utc), status="active")
    db.add(visit_log)
    db.commit()
    # If invitation_id is present, mark invitation as checked-in
    if invitation_id and invitation_id.isdigit():
        invitation = db.query(Invitation).filter(Invitation.id == int(invitation_id)).first()
        if invitation:
            invitation.status = "checked-in"
            db.commit()
    # Generate QR code for this visit
    qr_data = f"VMS-Visit-{visit_log.id}"
    qr_img = qrcode.make(qr_data)
    qr_filename = f"uploads/visit_qr_{visit_log.id}.png"
    with open(qr_filename, "wb") as qr_file:
        qr_img.save(qr_file)
    setattr(visit_log, 'purpose', qr_filename)
    db.commit()
    # Notify host if assigned
    if employee_id_int:
        employee = db.query(Employee).filter(Employee.id == employee_id_int).first()
        if employee:
            notify_host(employee, visitor)
    return RedirectResponse(url=f"/badge/{visit_log.id}", status_code=HTTP_302_FOUND)

# GET visitor list
@router.get("/visitors", response_class=HTMLResponse)
def list_visitors(request: Request, db: Session = Depends(get_db)):
    if not require_role(request, ["admin", "security", "reception", "employee", "manager"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    from datetime import date, datetime, timedelta
    from fastapi import Query
    # Get query params
    from_date_str = request.query_params.get("from_date")
    to_date_str = request.query_params.get("to_date")
    today_only = request.query_params.get("today")
    today = date.today()
    # Parse dates
    if today_only:
        from_date = datetime.combine(today, datetime.min.time())
        to_date = datetime.combine(today + timedelta(days=1), datetime.min.time())
    elif from_date_str:
        from_date = datetime.strptime(from_date_str, "%Y-%m-%d")
        to_date = datetime.strptime(to_date_str, "%Y-%m-%d") + timedelta(days=1) if to_date_str else datetime.combine(today + timedelta(days=1), datetime.min.time())
    else:
        from_date = datetime.combine(today, datetime.min.time())
        to_date = datetime.combine(today + timedelta(days=1), datetime.min.time())
    # Query visit logs in range
    visit_logs = db.query(VisitLog).filter(
        VisitLog.checkin_time >= from_date,
        VisitLog.checkin_time < to_date
    ).order_by(VisitLog.checkin_time.desc()).all()
    # Get all visitors for these logs
    visitor_ids = [log.visitor_id for log in visit_logs]
    visitors = db.query(Visitor).filter(Visitor.id.in_(visitor_ids)).all() if visitor_ids else []
    # Pass selected dates for form retention
    return templates.TemplateResponse("visitor_list.html", {
        "request": request,
        "visitors": visitors,
        "visit_logs": visit_logs,
        "from_date": from_date_str,
        "to_date": to_date_str
    })

# GET invitations list (add this route if not present)
@router.get("/invitations", response_class=HTMLResponse)
def list_invitations(request: Request, db: Session = Depends(get_db)):
    if not require_role(request, ["admin", "employee", "manager"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    user_id = request.session.get("user_id")
    my_employee = db.query(Employee).filter(Employee.user_id == user_id).first()
    my_invitations = []
    if my_employee:
        my_invitations = db.query(Invitation).filter(Invitation.employee_id == my_employee.id).order_by(Invitation.valid_until.desc()).all()
    return templates.TemplateResponse("invitation_list.html", {"request": request, "my_invitations": my_invitations})

@router.post("/visitors/clear")
def clear_visitors(request: Request, db: Session = Depends(get_db)):
    if not require_role(request, ["admin", "security", "reception"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    db.query(VisitLog).delete()
    db.query(Visitor).delete()
    db.commit()
    return RedirectResponse(url="/visitors", status_code=HTTP_302_FOUND)

# GET visitor check-out
@router.get("/visitors/checkout/{visit_log_id}")
def checkout_visitor(request: Request, visit_log_id: int, db: Session = Depends(get_db)):
    if not require_role(request, ["admin", "security", "reception"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    visit_log = db.query(VisitLog).filter(VisitLog.id == visit_log_id).first()
    if visit_log and not getattr(visit_log, 'checkout_time', None):
        setattr(visit_log, 'checkout_time', datetime.now(pytz.utc))
        setattr(visit_log, 'status', "completed")
        db.commit()
        # Update invitation status if linked
        # Find invitation by visitor name, host, and checked-in status
        from app.models import Invitation, Visitor
        visitor = visit_log.visitor
        employee_id = visit_log.employee_id
        invitation = db.query(Invitation).filter(
            Invitation.visitor_name == visitor.name,
            Invitation.employee_id == employee_id,
            Invitation.status == "checked-in"
        ).first()
        if invitation:
            invitation.status = "checked-out"
            db.commit()
    return RedirectResponse(url="/visitors", status_code=HTTP_302_FOUND)

# Route to display/print badge
@router.get("/badge/{visit_log_id}", response_class=HTMLResponse)
def badge(request: Request, visit_log_id: int, db: Session = Depends(get_db)):
    if not require_role(request, ["admin", "security", "reception"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    log = db.query(VisitLog).filter(VisitLog.id == visit_log_id).first()
    if not log:
        return HTMLResponse("Badge not found", status_code=404)
    visitor = log.visitor
    employee = log.employee
    qr_path = log.purpose  # For now, QR code path is stored in purpose
    return templates.TemplateResponse("badge.html", {"request": request, "visitor": visitor, "employee": employee, "log": log, "qr_path": qr_path}) 