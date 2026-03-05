from fastapi import APIRouter, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
from starlette.status import HTTP_302_FOUND
from fastapi.templating import Jinja2Templates
from app.database import SessionLocal
from app.models import Employee
from app.utils.auth_utils import require_role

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

# GET host list
@router.get("/hosts", response_class=HTMLResponse)
def list_hosts(request: Request, db: Session = Depends(get_db)):
    if not require_role(request, ["admin", "security"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    employees = db.query(Employee).order_by(Employee.name).all()
    return templates.TemplateResponse("host_list.html", {"request": request, "employees": employees})

# GET add host form
@router.get("/hosts/add", response_class=HTMLResponse)
def add_host_form(request: Request):
    if not require_role(request, ["admin"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    return templates.TemplateResponse("host_add.html", {"request": request})

# POST add host
@router.post("/hosts/add")
def add_host(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    department: str = Form(""),
    phone: str = Form(""),
    db: Session = Depends(get_db)
):
    if not require_role(request, ["admin"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    
    # Check if email already exists
    if db.query(Employee).filter(Employee.email == email).first():
        return templates.TemplateResponse("host_add.html", {"request": request, "error": "Email already exists for another employee."})
    
    employee = Employee(name=name, email=email, department=department, phone=phone)
    db.add(employee)
    db.commit()
    return RedirectResponse(url="/hosts", status_code=HTTP_302_FOUND)

# GET delete host
@router.get("/hosts/delete/{employee_id}")
def delete_host(request: Request, employee_id: int, db: Session = Depends(get_db)):
    if not require_role(request, ["admin"]):
        return RedirectResponse(url="/login", status_code=HTTP_302_FOUND)
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    if employee:
        db.delete(employee)
        db.commit()
    return RedirectResponse(url="/hosts", status_code=HTTP_302_FOUND) 