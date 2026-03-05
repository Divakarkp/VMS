from fastapi import APIRouter, Request, Form, Depends, Query, status
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from sqlalchemy.orm import Session
from starlette.status import HTTP_302_FOUND
from fastapi.templating import Jinja2Templates
from passlib.hash import bcrypt
from app.database import SessionLocal
from app.models import User, Visitor, Employee, Invitation, InwardOutwardLog, VisitLog, utcnow
from datetime import date, datetime, timedelta
import io
import openpyxl
from app.utils.auth_utils import require_role
from typing import Optional
from pytz import timezone, utc
import os
from sqlalchemy.orm import joinedload

def utc_to_ist(dt):
    if not dt:
        return "-"
    ist = timezone('Asia/Kolkata')
    if dt.tzinfo is None:
        dt = utc.localize(dt)
    else:
        dt = dt.astimezone(utc)
    return dt.astimezone(ist).strftime('%Y-%m-%d %H:%M')

templates = Jinja2Templates(directory="templates")
templates.env.filters['utc_to_ist'] = utc_to_ist

router = APIRouter()

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Utility: Create an admin user (for initial setup)
@router.get("/create-admin")
def create_admin(secret: str, db: Session = Depends(get_db)):
    from passlib.hash import bcrypt
    ADMIN_SECRET = os.environ.get("ADMIN_CREATION_SECRET", "changeme")
    if secret != ADMIN_SECRET:
        return {"error": "Unauthorized"}
    if db.query(User).filter(User.role == "admin").first():
        return {"message": "Admin user already exists."}
    username = "admin"
    password = "admin123"
    user = User(username=username, password_hash=bcrypt.hash(password), role="admin")
    db.add(user)
    db.commit()
    return {"message": f"Admin user created. Username: {username}, Password: {password}"}

# GET login form
@router.get("/login", response_class=HTMLResponse)
def login_form(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "error": None})

# POST login form
@router.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.username == username).first()
    if user is not None and bcrypt.verify(password, str(user.password_hash)):
        request.session["user_id"] = user.id
        request.session["username"] = user.username
        request.session["role"] = user.role
        if user.role == "admin":
            return RedirectResponse(url="/admin/dashboard", status_code=HTTP_302_FOUND)
        elif user.role == "hr":
            return RedirectResponse(url="/hr/dashboard", status_code=HTTP_302_FOUND)
        elif user.role == "employee":
            return RedirectResponse(url="/employee/dashboard", status_code=HTTP_302_FOUND)
        elif user.role == "manager":
            return RedirectResponse(url="/manager/dashboard", status_code=HTTP_302_FOUND)
        elif user.role in ["security", "reception"]:
            return RedirectResponse(url="/security/dashboard", status_code=HTTP_302_FOUND)
        else:
            return RedirectResponse(url="/dashboard", status_code=HTTP_302_FOUND)
    return templates.TemplateResponse("login.html", {"request": request, "error": "Invalid credentials"})

# GET logout
@router.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)

# GET dashboard (protected)
@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    if not request.session.get("user_id"):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    return templates.TemplateResponse("dashboard.html", {"request": request})

@router.get("/admin/dashboard", response_class=HTMLResponse)
def admin_dashboard(request: Request, db: Session = Depends(get_db)):
    if not require_role(request, ["admin"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    today = date.today()
    total_visitors_today = db.query(Visitor).filter(Visitor.registered_at >= today).count()
    active_visitors = db.query(VisitLog).filter(VisitLog.status.isnot(None), VisitLog.status == "active").count()
    total_employees = db.query(Employee).count()
    total_invitations = db.query(Invitation).count()
    total_inward_outward = db.query(InwardOutwardLog).count()
    # Visitors per day for the last 7 days
    from datetime import timedelta
    labels = []
    data = []
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        count = db.query(Visitor).filter(
            Visitor.registered_at >= day,
            Visitor.registered_at < day + timedelta(days=1)
        ).count()
        labels.append(day.strftime('%a'))
        data.append(count)
    return templates.TemplateResponse("admin_dashboard.html", {
        "request": request,
        "total_visitors_today": total_visitors_today,
        "active_visitors": active_visitors,
        "total_employees": total_employees,
        "total_invitations": total_invitations,
        "total_inward_outward": total_inward_outward,
        "visitors_chart_labels": labels,
        "visitors_chart_data": data
    })

@router.get("/admin/reports", response_class=HTMLResponse)
def admin_reports(
    request: Request,
    report_type: str = Query("visit_logs"),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    employee_id: Optional[str] = Query(None),
    visitor_name: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    from_date: Optional[str] = Query(None),
    to_date: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    if not require_role(request, ["admin"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    logs = []
    employees = db.query(Employee).order_by(Employee.name).all()
    filters = {}
    if report_type == "inward_outward":
        logs_query = db.query(InwardOutwardLog)
        filters["from_date"] = from_date
        filters["to_date"] = to_date
        if from_date:
            try:
                from_dt = datetime.strptime(from_date, "%Y-%m-%d")
                logs_query = logs_query.filter(InwardOutwardLog.timestamp >= from_dt)
            except Exception:
                pass
        if to_date:
            try:
                to_dt = datetime.strptime(to_date, "%Y-%m-%d")
                logs_query = logs_query.filter(InwardOutwardLog.timestamp < (datetime.strptime(to_date, "%Y-%m-%d") + timedelta(days=1)))
            except Exception:
                pass
        logs = logs_query.order_by(InwardOutwardLog.timestamp.desc()).all()
    else:
        query = db.query(VisitLog)
        filters["start_date"] = start_date
        filters["end_date"] = end_date
        filters["employee_id"] = employee_id
        filters["visitor_name"] = visitor_name
        filters["status"] = status
        if start_date:
            query = query.filter(VisitLog.checkin_time >= start_date)
        if end_date:
            query = query.filter(VisitLog.checkin_time <= end_date)
        if employee_id and employee_id.isdigit():
            query = query.filter(VisitLog.employee_id == int(employee_id))
        if visitor_name:
            query = query.join(Visitor).filter(Visitor.name.ilike(f"%{visitor_name}%"))
        if status:
            query = query.filter(VisitLog.status == status)
        logs = query.order_by(VisitLog.checkin_time.desc()).all()
    return templates.TemplateResponse("admin_reports.html", {
        "request": request,
        "logs": logs,
        "employees": employees,
        "filters": filters,
        "report_type": report_type
    })

@router.get("/admin/reports/export/excel")
def export_reports_excel(
    request: Request,
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    employee_id: Optional[str] = Query(None),  # Accept as string
    visitor_name: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    if not require_role(request, ["admin"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    query = db.query(VisitLog)
    if start_date:
        query = query.filter(VisitLog.checkin_time >= start_date)
    if end_date:
        query = query.filter(VisitLog.checkin_time <= end_date)
    if employee_id and employee_id.isdigit():
        query = query.filter(VisitLog.employee_id == int(employee_id))
    if visitor_name:
        query = query.join(Visitor).filter(Visitor.name.ilike(f"%{visitor_name}%"))
    if status:
        query = query.filter(VisitLog.status == status)
    logs = query.order_by(VisitLog.checkin_time.desc()).all()
    # Create Excel workbook
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Visit Logs"
    ws.append(["Visitor", "Employee", "Purpose", "Check-In", "Check-Out", "Status"])
    for log in logs:
        ws.append([
            log.visitor.name if log.visitor else '-',
            log.employee.name if log.employee else '-',
            log.purpose or '-',
            log.checkin_time.strftime('%Y-%m-%d %H:%M') if log.checkin_time is not None else '-',
            log.checkout_time.strftime('%Y-%m-%d %H:%M') if log.checkout_time is not None else '-',
            log.status.capitalize() if log.status is not None and log.status != '' else '-'
        ])
    output = io.BytesIO()
    wb.save(output)
    output.seek(0)
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=visit_logs.xlsx"}
    )

@router.post("/admin/reports/delete")
def delete_report_data(request: Request, report_type: str = Form(...), start_date: str = Form(None), end_date: str = Form(None), from_date: str = Form(None), to_date: str = Form(None), db: Session = Depends(get_db)):
    if not require_role(request, ["admin"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    try:
        if report_type == "visit_logs" and start_date and end_date:
            # Delete visit logs
            db.query(VisitLog).filter(
                VisitLog.checkin_time >= start_date,
                VisitLog.checkin_time <= end_date
            ).delete(synchronize_session=False)
            # Delete invitations (pre-invitations) in the same range
            db.query(Invitation).filter(
                Invitation.valid_until >= start_date,
                Invitation.valid_until <= end_date
            ).delete(synchronize_session=False)
            db.commit()
        elif report_type == "inward_outward" and from_date and to_date:
            from_dt = datetime.strptime(from_date, "%Y-%m-%d")
            to_dt = datetime.strptime(to_date, "%Y-%m-%d") + timedelta(days=1)
            db.query(InwardOutwardLog).filter(
                InwardOutwardLog.timestamp >= from_dt,
                InwardOutwardLog.timestamp < to_dt
            ).delete(synchronize_session=False)
            db.commit()
    except Exception:
        pass
    return RedirectResponse(url="/admin/reports?report_type=" + report_type, status_code=HTTP_302_FOUND)

@router.get("/admin/users", response_class=HTMLResponse)
def admin_users(request: Request, db: Session = Depends(get_db)):
    if not require_role(request, ["admin"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    users = db.query(User).order_by(User.username).all()
    employees = db.query(Employee).options(joinedload(Employee.user)).order_by(Employee.name).all()
    return templates.TemplateResponse("admin_users.html", {"request": request, "users": users, "employees": employees})

@router.post("/admin/users", response_class=HTMLResponse)
def create_user(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    role: str = Form(...),
    email: str = Form(...),
    department: str = Form(...),
    phone: str = Form(...),
    manager_id: str = Form(""),
    is_manager: str = Form(None),
    db: Session = Depends(get_db)
):
    from passlib.hash import bcrypt
    if not require_role(request, ["admin"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    
    # Validate required fields
    if not username or not password or not role or not email or not department or not phone:
        return templates.TemplateResponse("admin_users.html", {"request": request, "users": db.query(User).all(), "employees": db.query(Employee).all(), "error": "All fields are mandatory."})
    
    # Validate role selection
    if role not in ["employee", "manager", "security", "reception", "hr", "admin"]:
        return templates.TemplateResponse("admin_users.html", {"request": request, "users": db.query(User).all(), "employees": db.query(Employee).all(), "error": "Please select a valid role."})
    
    # Check if username already exists
    if db.query(User).filter(User.username == username).first():
        return templates.TemplateResponse("admin_users.html", {"request": request, "users": db.query(User).all(), "employees": db.query(Employee).all(), "error": "Username already exists."})
    
    # Check if email already exists (for all roles)
    if db.query(Employee).filter(Employee.email == email).first():
        return templates.TemplateResponse("admin_users.html", {"request": request, "users": db.query(User).all(), "employees": db.query(Employee).all(), "error": "Email already exists for another employee."})
    
    # Check if phone already exists (for all roles)
    if db.query(Employee).filter(Employee.phone == phone).first():
        return templates.TemplateResponse("admin_users.html", {"request": request, "users": db.query(User).all(), "employees": db.query(Employee).all(), "error": "Phone number already exists for another employee."})
    
    # Validate email format
    import re
    email_regex = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    if not email_regex.match(email):
        return templates.TemplateResponse("admin_users.html", {"request": request, "users": db.query(User).all(), "employees": db.query(Employee).all(), "error": "Please enter a valid email address."})
    
    # Validate phone format (basic)
    phone_regex = re.compile(r'^[\d\s\-\+\(\)]{10,}$')
    if not phone_regex.match(phone):
        return templates.TemplateResponse("admin_users.html", {"request": request, "users": db.query(User).all(), "employees": db.query(Employee).all(), "error": "Please enter a valid phone number (minimum 10 digits)."})
    
    # Create user
    user = User(username=username, password_hash=bcrypt.hash(password), role=role)
    db.add(user)
    db.commit()
    
    # Create Employee record for all roles (since all fields are now mandatory)
    emp_manager_id = int(manager_id) if manager_id and manager_id.isdigit() else None
    emp_is_manager = 1 if is_manager or role == "manager" else 0
    employee = Employee(user_id=user.id, name=username, email=email, department=department, phone=phone, manager_id=emp_manager_id, is_manager=emp_is_manager)
    db.add(employee)
    db.commit()
    
    return RedirectResponse(url="/admin/users", status_code=status.HTTP_303_SEE_OTHER)

@router.post("/admin/users/{user_id}/password", response_class=HTMLResponse)
def change_user_password(
    request: Request,
    user_id: int,
    new_password: str = Form(...),
    db: Session = Depends(get_db)
):
    from passlib.hash import bcrypt
    if not require_role(request, ["admin"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    user = db.query(User).filter(User.id == user_id).first()
    if user:
        setattr(user, 'password_hash', str(bcrypt.hash(new_password)))
        db.commit()
    return RedirectResponse(url="/admin/users", status_code=status.HTTP_303_SEE_OTHER)

@router.post("/admin/users/{user_id}/delete", response_class=HTMLResponse)
def delete_user(
    request: Request,
    user_id: int,
    db: Session = Depends(get_db)
):
    if not require_role(request, ["admin"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return RedirectResponse(url="/admin/users", status_code=status.HTTP_303_SEE_OTHER)
    
    # Prevent admin user deletion
    if user.username == "admin":
        return templates.TemplateResponse("admin_users.html", {
            "request": request, 
            "users": db.query(User).all(), 
            "employees": db.query(Employee).all(), 
            "error": "Cannot delete admin user."
        })
    
    try:
        # Import all required models
        from app.models import LeaveRequest, Invitation, VisitLog, Visitor, InwardOutwardLog
        
        # 1. Delete all leave requests for this user
        leave_requests_deleted = db.query(LeaveRequest).filter(LeaveRequest.user_id == user.id).delete()
        
        # 2. Delete all leave requests where this user is the reviewer
        reviewed_requests_deleted = db.query(LeaveRequest).filter(LeaveRequest.reviewed_by == user.id).delete()
        
        # 3. Find and delete the employee record (all roles now have employee records)
        employee = db.query(Employee).filter(Employee.user_id == user.id).first()
        if employee:
            # 4. Delete all invitations for this employee
            invitations_deleted = db.query(Invitation).filter(Invitation.employee_id == employee.id).delete()
            
            # 5. Delete all visit logs for this employee
            visit_logs_deleted = db.query(VisitLog).filter(VisitLog.employee_id == employee.id).delete()
            
            # 6. Update manager_id for employees who have this user as their manager
            employees_updated = db.query(Employee).filter(Employee.manager_id == employee.id).update({"manager_id": None})
            
            # 7. Delete the employee record
            db.delete(employee)
        
        # 8. Delete the user record
        db.delete(user)
        
        # Commit all changes
        db.commit()
        
        print(f"✅ User '{user.username}' deleted successfully:")
        print(f"  - Leave requests deleted: {leave_requests_deleted}")
        print(f"  - Reviewed requests deleted: {reviewed_requests_deleted}")
        print(f"  - Invitations deleted: {invitations_deleted if 'invitations_deleted' in locals() else 0}")
        print(f"  - Visit logs deleted: {visit_logs_deleted if 'visit_logs_deleted' in locals() else 0}")
        print(f"  - Employees updated (manager removed): {employees_updated if 'employees_updated' in locals() else 0}")
        
    except Exception as e:
        db.rollback()
        print(f"❌ Error deleting user: {e}")
        return templates.TemplateResponse("admin_users.html", {
            "request": request, 
            "users": db.query(User).all(), 
            "employees": db.query(Employee).all(), 
            "error": f"Error deleting user: {str(e)}"
        })
    
    return RedirectResponse(url="/admin/users", status_code=status.HTTP_303_SEE_OTHER)

@router.post("/admin/users/{user_id}/manager", response_class=HTMLResponse)
def update_user_manager(
    request: Request,
    user_id: int,
    manager_id: str = Form(""),
    db: Session = Depends(get_db)
):
    if not require_role(request, ["admin"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    employee = db.query(Employee).filter(Employee.user_id == user_id).first()
    if employee:
        employee.manager_id = int(manager_id) if manager_id and manager_id.isdigit() else None
        db.commit()
    return RedirectResponse(url="/admin/users", status_code=status.HTTP_303_SEE_OTHER)

@router.get("/reset-admin")
def reset_admin(db: Session = Depends(get_db)):
    from passlib.hash import bcrypt
    user = db.query(User).filter(User.username == "admin").first()
    if user:
        user.password_hash = bcrypt.hash("admin123")
        db.commit()
        return {"message": "Admin password reset to admin123"}
    return {"message": "Admin user not found"}

@router.get("/hr/dashboard", response_class=HTMLResponse)
def hr_dashboard(request: Request, db: Session = Depends(get_db)):
    if not require_role(request, ["hr"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    # Example stats: pending leave requests, total employees
    from app.models import LeaveRequest, User
    pending_requests = db.query(LeaveRequest).filter(LeaveRequest.status == "pending").count()
    total_employees = db.query(User).filter(User.role == "employee").count()
    return templates.TemplateResponse("hr_dashboard.html", {"request": request, "pending_requests": pending_requests, "total_employees": total_employees})

@router.get("/employee/dashboard", response_class=HTMLResponse)
def employee_dashboard(request: Request, db: Session = Depends(get_db)):
    if not require_role(request, ["employee"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    from app.models import LeaveRequest, Invitation, Employee
    user_id = request.session.get("user_id")
    my_employee = db.query(Employee).filter(Employee.user_id == user_id).first()
    my_pending = db.query(LeaveRequest).filter(LeaveRequest.user_id == user_id, LeaveRequest.status == "pending").count()
    my_approved = db.query(LeaveRequest).filter(LeaveRequest.user_id == user_id, LeaveRequest.status == "approved").count()
    # Find the Employee record for this user
    my_invitations = []
    if my_employee:
        my_invitations = db.query(Invitation).filter(Invitation.employee_id == my_employee.id).order_by(Invitation.valid_until.desc()).all()
    return templates.TemplateResponse("employee_dashboard.html", {"request": request, "my_pending": my_pending, "my_approved": my_approved, "my_invitations": my_invitations})

@router.get("/manager/dashboard", response_class=HTMLResponse)
def manager_dashboard(request: Request, db: Session = Depends(get_db)):
    if not require_role(request, ["manager"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    # Show the employee dashboard with an extra flag for manager
    from app.models import LeaveRequest, Invitation, Employee
    user_id = request.session.get("user_id")
    my_employee = db.query(Employee).filter(Employee.user_id == user_id).first()
    # Count leave requests for this manager (as an employee)
    my_pending = db.query(LeaveRequest).filter(LeaveRequest.user_id == user_id, LeaveRequest.hr_status == "pending").count()
    my_approved = db.query(LeaveRequest).filter(LeaveRequest.user_id == user_id, LeaveRequest.hr_status == "approved").count()
    # Optionally, count rejected requests if you want to display them
    # my_rejected = db.query(LeaveRequest).filter(LeaveRequest.user_id == user_id, LeaveRequest.hr_status == "rejected").count()
    my_invitations = []
    if my_employee:
        my_invitations = db.query(Invitation).filter(Invitation.employee_id == my_employee.id).order_by(Invitation.valid_until.desc()).all()
    return templates.TemplateResponse("employee_dashboard.html", {"request": request, "my_pending": my_pending, "my_approved": my_approved, "my_invitations": my_invitations, "is_manager": True})

@router.get("/security/dashboard", response_class=HTMLResponse)
def security_dashboard(request: Request, from_date: Optional[str] = Query(None), to_date: Optional[str] = Query(None), db: Session = Depends(get_db)):
    if not require_role(request, ["security", "reception"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    from app.models import VisitLog, Invitation
    from datetime import date, datetime, timedelta
    today = date.today()
    logs_query = db.query(VisitLog)
    if from_date:
        try:
            from_dt = datetime.strptime(from_date, "%Y-%m-%d")
            logs_query = logs_query.filter(VisitLog.checkin_time >= from_dt)
        except Exception:
            pass
    else:
        logs_query = logs_query.filter(VisitLog.checkin_time >= today)
    if to_date:
        try:
            to_dt = datetime.strptime(to_date, "%Y-%m-%d") + timedelta(days=1)
            logs_query = logs_query.filter(VisitLog.checkin_time < to_dt)
        except Exception:
            pass
    todays_visitors = logs_query.count()
    active_visitors = logs_query.filter(VisitLog.status == "active").count()
    all_invitations = db.query(Invitation).order_by(Invitation.valid_until.desc()).all()
    return templates.TemplateResponse("security_dashboard.html", {"request": request, "todays_visitors": todays_visitors, "active_visitors": active_visitors, "all_invitations": all_invitations, "from_date": from_date, "to_date": to_date}) 

@router.get("/api-docs", response_class=HTMLResponse)
def api_docs(request: Request):
    """API Documentation page"""
    return templates.TemplateResponse("api_docs.html", {"request": request})

@router.post("/admin/cleanup-orphaned-leave-requests")
def cleanup_orphaned_leave_requests(request: Request, db: Session = Depends(get_db)):
    if not require_role(request, ["admin"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    # Delete leave_requests where user_id is NULL
    db.execute("DELETE FROM leave_requests WHERE user_id IS NULL")
    # Delete leave_requests where user_id does not exist in users table
    db.execute("DELETE FROM leave_requests WHERE user_id NOT IN (SELECT id FROM users)")
    db.commit()
    return {"message": "Orphaned leave_requests cleaned up."} 