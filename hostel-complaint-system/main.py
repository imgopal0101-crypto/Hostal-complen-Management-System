from fastapi import FastAPI, Request, Form, Depends
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from passlib.context import CryptContext
from starlette.middleware.sessions import SessionMiddleware

import models
from database import engine, SessionLocal, Base

# Create tables
Base.metadata.create_all(bind=engine)

app = FastAPI()

app.add_middleware(
    SessionMiddleware,
    secret_key="super-secret-key-change-this"
)

# Static + Templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# Database dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# Home → Login page
@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


# Register page
@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    return templates.TemplateResponse("register.html", {"request": request})

# Login page
@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


# Register user
@app.post("/register")
def register(
    name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    role: str = Form(...),
    db: Session = Depends(get_db)
):
    hashed_password = pwd_context.hash(password)

    user = models.User(
        name=name,
        email=email,
        password=hashed_password,
        role=role
    )

    db.add(user)
    db.commit()

    return RedirectResponse("/", status_code=303)


# Login
@app.post("/login")
def login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db)
):
    user = db.query(models.User).filter(models.User.email == email).first()

    if not user or not pwd_context.verify(password, user.password):
        return {"error": "Invalid credentials"}

    # ✅ Store user in session
    request.session["user_id"] = user.id
    request.session["role"] = user.role

    if user.role == "admin":
        return RedirectResponse("/admin", status_code=303)
    else:
        return RedirectResponse(f"/student/{user.id}", status_code=303)
    
# Logout
@app.get("/logout")
def logout(request: Request):
    request.session.clear()  # ✅ remove session
    return RedirectResponse("/", status_code=303)

# Student Dashboard
@app.get("/student/{user_id}", response_class=HTMLResponse)
def student_dashboard(user_id: int, request: Request, db: Session = Depends(get_db)):
    complaints = db.query(models.Complaint).filter(models.Complaint.student_id == user_id).all()

    return templates.TemplateResponse(
        "student.html",
        {"request": request, "complaints": complaints, "user_id": user_id}
    )


# Raise complaint
@app.post("/complaint/{user_id}")
def raise_complaint(
    user_id: int,
    title: str = Form(...),
    category: str = Form(...),
    description: str = Form(...),
    db: Session = Depends(get_db)
):
    complaint = models.Complaint(
        title=title,
        category=category,
        description=description,
        student_id=user_id
    )

    db.add(complaint)
    db.commit()

    return RedirectResponse(f"/student/{user_id}", status_code=303)


# Admin Dashboard
@app.get("/admin", response_class=HTMLResponse)
def admin_dashboard(request: Request, db: Session = Depends(get_db)):
    complaints = db.query(models.Complaint).join(models.User).all()
   
    return templates.TemplateResponse(
        "admin.html",
        {"request": request, "complaints": complaints}
    )


# Update complaint
@app.post("/update/{complaint_id}")
def update_status(
    complaint_id: int,
    status: str = Form(...),
    remarks: str = Form(...),
    db: Session = Depends(get_db)
):
    if not status.strip():
        return {"error": "Status cannot be empty"}
    if not remarks.strip():
        return {"error": "Remarks cannot be empty"}
    complaint = db.query(models.Complaint).filter(models.Complaint.id == complaint_id).first()

    complaint.status = status
    complaint.remarks = remarks

    db.commit()

    return RedirectResponse("/admin", status_code=303)