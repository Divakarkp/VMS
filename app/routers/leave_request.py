from fastapi import APIRouter, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from starlette.status import HTTP_302_FOUND
from fastapi.templating import Jinja2Templates
from datetime import datetime, timedelta
from app.database import SessionLocal
from app.models import LeaveRequest, User, Employee
from app.utils.auth_utils import require_role
from pytz import timezone, utc

router = APIRouter()
templates = Jinja2Templates(directory="templates")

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

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_current_user(request: Request, db: Session):
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    return db.query(User).filter(User.id == user_id).first()

# Employee: View and submit leave/permission requests
@router.get("/leave-request", response_class=HTMLResponse)
def leave_request_page(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None or user.role not in ["employee", "manager"]:
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    filter_from_date = request.query_params.get("filter_from_date")
    filter_to_date = request.query_params.get("filter_to_date")
    query = db.query(LeaveRequest).filter(LeaveRequest.user_id == user.id)
    if filter_from_date:
        from_dt = datetime.strptime(filter_from_date, "%Y-%m-%d")
        query = query.filter(LeaveRequest.from_date >= from_dt)
    if filter_to_date:
        to_dt = datetime.strptime(filter_to_date, "%Y-%m-%d") + timedelta(days=1)
        query = query.filter(LeaveRequest.from_date < to_dt)
    requests = query.order_by(LeaveRequest.requested_at.desc()).all()
    return templates.TemplateResponse("leave_request.html", {
        "request": request,
        "requests": requests,
        "user": user,
        "filter_from_date": filter_from_date,
        "filter_to_date": filter_to_date
    })

@router.post("/leave-request", response_class=HTMLResponse)
def submit_leave_request(
    request: Request,
    type: str = Form(...),
    from_date: str = Form(...),
    to_date: str = Form(None),
    from_time: str = Form(None),
    to_time: str = Form(None),
    half_day_type: str = Form(None),
    reason: str = Form(...),
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if user is None or user.role not in ["employee", "manager"]:
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    from_dt = datetime.strptime(from_date, "%Y-%m-%d")
    to_dt = datetime.strptime(to_date, "%Y-%m-%d") if to_date else None
    
    # If the user is a manager, their requests go directly to HR
    if user.role == "manager":
        manager_id = None
        manager_status = 'skipped'
        hr_status = 'pending'
    else:
        # For regular employees, find their manager
        employee = db.query(Employee).filter(Employee.user_id == user.id).first()
        manager_id = employee.manager_id if employee else None
        if manager_id:
            manager_status = 'pending'
            hr_status = 'pending'
        else:
            manager_status = 'skipped'
            hr_status = 'pending'
            
    leave = LeaveRequest(
        user_id=user.id,
        manager_id=manager_id,
        type=type,
        from_date=from_dt,
        to_date=to_dt,
        from_time=from_time,
        to_time=to_time,
        half_day_type=half_day_type,
        reason=reason,
        manager_status=manager_status,
        hr_status=hr_status,
        status='pending',
        requested_at=datetime.utcnow()
    )
    db.add(leave)
    db.commit()
    return RedirectResponse(url="/leave-request", status_code=HTTP_302_FOUND)

# Admin/Manager: View and review all requests
@router.get("/leave-requests/all", response_class=HTMLResponse)
def all_leave_requests(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None or user.role not in ["admin", "hr"]:
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    requests = db.query(LeaveRequest).filter(
        ((LeaveRequest.manager_status == "approved") | (LeaveRequest.manager_status == "skipped")),
        LeaveRequest.hr_status == "pending"
    ).order_by(LeaveRequest.requested_at.desc()).all()
    return templates.TemplateResponse("leave_requests_admin.html", {"request": request, "requests": requests, "user": user})

@router.post("/leave-request/{request_id}/review", response_class=HTMLResponse)
def review_leave_request(
    request: Request,
    request_id: int,
    action: str = Form(...),  # 'approve' or 'reject'
    remarks: str = Form(None),
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if user is None or user.role not in ["admin", "hr"]:
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    leave = db.query(LeaveRequest).filter(LeaveRequest.id == request_id).first()
    if leave is not None and leave.status == "pending":
        leave.status = "approved" if action == "approve" else "rejected"
        leave.reviewed_by = user.id
        leave.reviewed_at = datetime.utcnow()
        leave.remarks = remarks
        db.commit()
    return RedirectResponse(url="/leave-requests/all", status_code=HTTP_302_FOUND)

@router.get("/manager/leave-requests", response_class=HTMLResponse)
def manager_leave_requests(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None or user.role not in ["manager", "employee"]:
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    # Find manager's employee record
    manager_emp = db.query(Employee).filter(Employee.user_id == user.id).first()
    if not manager_emp:
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    # Show all requests from direct reports (pending, approved, rejected)
    requests = db.query(LeaveRequest).filter(
        LeaveRequest.manager_id == manager_emp.id
    ).order_by(LeaveRequest.requested_at.desc()).all()
    return templates.TemplateResponse("leave_requests_manager.html", {"request": request, "requests": requests, "user": user})

@router.post("/manager/leave-request/{request_id}/review", response_class=HTMLResponse)
def manager_review_leave_request(
    request: Request,
    request_id: int,
    action: str = Form(...),  # 'approve' or 'reject'
    remarks: str = Form(None),
    db: Session = Depends(get_db)
):
    user = get_current_user(request, db)
    if user is None or user.role not in ["manager", "employee"]:
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    manager_emp = db.query(Employee).filter(Employee.user_id == user.id).first()
    leave = db.query(LeaveRequest).filter(LeaveRequest.id == request_id, LeaveRequest.manager_id == manager_emp.id).first()
    if leave is not None and leave.manager_status == "pending":
        if action == "approve":
            leave.manager_status = "approved"
            leave.hr_status = "pending"
        else:
            leave.manager_status = "rejected"
            leave.hr_status = "skipped"
        leave.manager_remarks = remarks
        leave.manager_reviewed_at = datetime.utcnow()
        db.commit()
    return RedirectResponse(url="/manager/leave-requests", status_code=HTTP_302_FOUND) 