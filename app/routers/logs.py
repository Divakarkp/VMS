from fastapi import APIRouter, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from starlette.status import HTTP_302_FOUND
from fastapi.templating import Jinja2Templates
from datetime import datetime, timedelta
from app.database import SessionLocal
from app.models import Invitation, VisitLog, Employee, Visitor
from app.utils.auth_utils import require_role
from pytz import timezone, utc
import pytz

router = APIRouter()
templates = Jinja2Templates(directory="templates")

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
    # If dt is naive, assume it's UTC
    if dt.tzinfo is None:
        dt = utc.localize(dt)
    else:
        dt = dt.astimezone(utc)
    return dt.astimezone(ist).strftime('%Y-%m-%d %H:%M')

templates.env.filters['utc_to_ist'] = utc_to_ist

# GET visit logs
@router.get("/visit-logs", response_class=HTMLResponse)
def visit_logs(request: Request, db: Session = Depends(get_db)):
    if not require_role(request, ["admin", "employee", "manager"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    from_date_str = request.query_params.get("from_date")
    to_date_str = request.query_params.get("to_date")
    role = request.session.get("role")
    user_id = request.session.get("user_id")
    query = db.query(VisitLog)
    if role in ["employee", "manager"]:
        my_employee = db.query(Employee).filter(Employee.user_id == user_id).first()
        if my_employee:
            query = query.filter(VisitLog.employee_id == my_employee.id)
        else:
            query = query.filter(False)  # No logs if not found
    if from_date_str:
        from_dt = datetime.strptime(from_date_str, "%Y-%m-%d")
        query = query.filter(VisitLog.checkin_time >= from_dt)
    if to_date_str:
        to_dt = datetime.strptime(to_date_str, "%Y-%m-%d") + timedelta(days=1)
        query = query.filter(VisitLog.checkin_time < to_dt)
    logs = query.order_by(VisitLog.checkin_time.desc()).all()
    return templates.TemplateResponse("visit_logs.html", {"request": request, "visit_logs": logs, "from_date": from_date_str, "to_date": to_date_str})

# GET pre-invite form
@router.get("/invite", response_class=HTMLResponse)
def invite_form(request: Request, db: Session = Depends(get_db)):
    role = request.session.get("role")
    user_id = request.session.get("user_id")
    if not require_role(request, ["admin", "employee", "manager"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    
    # Get current user's employee record
    current_employee = None
    if role in ["employee", "manager"]:
        current_employee = db.query(Employee).filter(Employee.user_id == user_id).first()
        employees = [current_employee] if current_employee else []
    else:
        employees = db.query(Employee).order_by(Employee.name).all()
    
    # Get invitations for the current user
    invitations = []
    if role in ["employee", "manager"]:
        if current_employee:
            invitations = db.query(Invitation).filter(Invitation.employee_id == current_employee.id).order_by(Invitation.id.desc()).all()
    else:
        invitations = db.query(Invitation).order_by(Invitation.id.desc()).all()
    
    return templates.TemplateResponse("invite_form.html", {
        "request": request, 
        "employees": employees,
        "current_employee": current_employee,
        "role": role,
        "invitations": invitations
    })

# POST pre-invite
@router.post("/invite")
def invite_submit(
    request: Request,
    employee_id: int = Form(...),
    visitor_name: str = Form(...),
    purpose: str = Form(""),
    valid_until: str = Form(""),
    db: Session = Depends(get_db)
):
    if not require_role(request, ["admin", "employee", "manager"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    
    # Parse valid_until datetime safely
    valid_until_dt = None
    if valid_until:
        try:
            valid_until_dt = datetime.strptime(valid_until, "%Y-%m-%dT%H:%M")
        except ValueError:
            # If datetime parsing fails, try just date
            try:
                valid_until_dt = datetime.strptime(valid_until, "%Y-%m-%d")
            except ValueError:
                print(f"Warning: Could not parse valid_until: {valid_until}")
                valid_until_dt = None
    
    invitation = Invitation(
        employee_id=employee_id,
        visitor_name=visitor_name,
        purpose=purpose,
        valid_until=valid_until_dt,
        pre_qr_code="QR_PLACEHOLDER",
        status="pending"
    )
    db.add(invitation)
    db.commit()
    
    return RedirectResponse(url="/invite", status_code=HTTP_302_FOUND)

# GET all invitations
@router.get("/invitations", response_class=HTMLResponse)
def list_invitations(request: Request, db: Session = Depends(get_db)):
    role = request.session.get("role")
    user_id = request.session.get("user_id")
    if not require_role(request, ["admin", "employee", "manager", "security"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    
    if role in ["employee", "manager"]:
        my_employee = db.query(Employee).filter(Employee.user_id == user_id).first()
        if my_employee:
            invitations = db.query(Invitation).filter(Invitation.employee_id == my_employee.id).order_by(Invitation.id.desc()).all()
        else:
            invitations = []
    elif role == "security":
        invitations = db.query(Invitation).filter(Invitation.status == "pending").order_by(Invitation.id.desc()).all()
    else:
        invitations = db.query(Invitation).order_by(Invitation.id.desc()).all()
    
    return templates.TemplateResponse("invitation_list.html", {"request": request, "invitations": invitations, "role": role})

@router.get("/invitations/checkin/{invitation_id}")
def checkin_invitation(request: Request, invitation_id: int, db: Session = Depends(get_db)):
    if not require_role(request, ["security"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    invitation = db.query(Invitation).filter(Invitation.id == invitation_id).first()
    if not invitation or invitation.status != "pending":
        return RedirectResponse(url="/invitations", status_code=HTTP_302_FOUND)
    # Redirect to visitor check-in form with invitation data as query params
    from urllib.parse import urlencode
    params = urlencode({
        'visitor_name': invitation.visitor_name,
        'purpose': invitation.purpose,
        'employee_id': invitation.employee_id,
        'invitation_id': invitation.id
    })
    return RedirectResponse(url=f"/visitor-checkin?{params}", status_code=HTTP_302_FOUND) 