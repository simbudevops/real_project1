
import os
from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from sqlalchemy.orm import Session
from sqlalchemy import select

from .database import Base, engine, get_db
from .models import User, ActivityRecord
from .schemas import (
    RegisterIn,
    LoginIn,
    TokenOut,
    UserOut,
    RecordIn,
    RecordOut,
    ResetIn,
    AIRequest,
    AIPreview,
    AIApproveIn,
)
from .auth import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
)
from .ai_service import build_preview


# --------------------------------------------------
# DATABASE INITIALIZATION
# --------------------------------------------------

Base.metadata.create_all(bind=engine)


# --------------------------------------------------
# FASTAPI APPLICATION
# --------------------------------------------------

app = FastAPI(
    title="Raegan Magical World API",
    version="1.0.0",
)


# --------------------------------------------------
# CORS CONFIGURATION
# --------------------------------------------------

origin = os.getenv(
    "FRONTEND_ORIGIN",
    "http://localhost:5173",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------
# REACT FRONTEND CONFIGURATION
# Docker location: /app/frontend/dist
# --------------------------------------------------

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"
INDEX_FILE = FRONTEND_DIR / "index.html"
ASSETS_DIR = FRONTEND_DIR / "assets"


# --------------------------------------------------
# ROOT ENDPOINT - SERVE REACT WEBPAGE
# --------------------------------------------------

@app.get("/", include_in_schema=False)
def root():
    if INDEX_FILE.exists():
        return FileResponse(INDEX_FILE)

    return {
        "message": "Raegan Magical World API is running",
        "frontend": "React build not found",
    }


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "message": "Raegan Magical World API is running",
    }


# --------------------------------------------------
# USER REGISTRATION
# --------------------------------------------------

@app.post("/api/auth/register", response_model=TokenOut)
def register(
    data: RegisterIn,
    db: Session = Depends(get_db),
):
    existing_user = db.scalar(
        select(User).where(
            User.login_number == data.login_number
        )
    )

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Login number already exists",
        )

    user = User(
        login_number=data.login_number,
        display_name=data.display_name,
        password_hash=hash_password(data.password),
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "access_token": create_access_token(user.id),
        "user": user,
    }


# --------------------------------------------------
# USER LOGIN
# --------------------------------------------------

@app.post("/api/auth/login", response_model=TokenOut)
def login(
    data: LoginIn,
    db: Session = Depends(get_db),
):
    user = db.scalar(
        select(User).where(
            User.login_number == data.login_number
        )
    )

    if not user or not verify_password(
        data.password,
        user.password_hash,
    ):
        raise HTTPException(
            status_code=401,
            detail="Incorrect login number or password",
        )

    return {
        "access_token": create_access_token(user.id),
        "user": user,
    }


# --------------------------------------------------
# RESET PASSWORD
# --------------------------------------------------

@app.post("/api/auth/reset-password")
def reset_password(
    data: ResetIn,
    db: Session = Depends(get_db),
):
    # Safe demo response.
    # Real reset requires verified email/OTP
    # and a one-time token.

    return {
        "message": (
            "If the account exists, follow the password-reset "
            "process configured by your parent/administrator."
        )
    }


# --------------------------------------------------
# CURRENT USER
# --------------------------------------------------

@app.get("/api/auth/me", response_model=UserOut)
def me(
    user: User = Depends(get_current_user),
):
    return user


# --------------------------------------------------
# LIST ACTIVITY RECORDS
# --------------------------------------------------

@app.get("/api/records", response_model=list[RecordOut])
def list_records(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return list(
        db.scalars(
            select(ActivityRecord)
            .where(ActivityRecord.owner_id == user.id)
            .order_by(ActivityRecord.created_at.desc())
        )
    )


# --------------------------------------------------
# CREATE ACTIVITY RECORD
# --------------------------------------------------

@app.post(
    "/api/records",
    response_model=RecordOut,
    status_code=201,
)
def create_record(
    data: RecordIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    record = ActivityRecord(
        **data.model_dump(),
        owner_id=user.id,
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    return record


# --------------------------------------------------
# UPDATE ACTIVITY RECORD
# --------------------------------------------------

@app.put(
    "/api/records/{record_id}",
    response_model=RecordOut,
)
def update_record(
    record_id: int,
    data: RecordIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    record = db.scalar(
        select(ActivityRecord).where(
            ActivityRecord.id == record_id,
            ActivityRecord.owner_id == user.id,
        )
    )

    if not record:
        raise HTTPException(
            status_code=404,
            detail="Record not found",
        )

    for key, value in data.model_dump().items():
        setattr(record, key, value)

    db.commit()
    db.refresh(record)

    return record


# --------------------------------------------------
# DELETE ACTIVITY RECORD
# --------------------------------------------------

@app.delete("/api/records/{record_id}")
def delete_record(
    record_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    record = db.scalar(
        select(ActivityRecord).where(
            ActivityRecord.id == record_id,
            ActivityRecord.owner_id == user.id,
        )
    )

    if not record:
        raise HTTPException(
            status_code=404,
            detail="Record not found",
        )

    db.delete(record)
    db.commit()

    return {
        "message": "Record deleted",
    }


# --------------------------------------------------
# AI PREVIEW
# --------------------------------------------------

@app.post(
    "/api/ai/preview",
    response_model=AIPreview,
)
async def ai_preview(
    data: AIRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    records = db.scalars(
        select(ActivityRecord).where(
            ActivityRecord.owner_id == user.id
        )
    ).all()

    safe_records = [
        {
            "id": record.id,
            "category": record.category,
            "title": record.title,
            "details": record.details,
        }
        for record in records
    ]

    try:
        preview = await build_preview(
            data.instruction,
            safe_records,
        )

    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "AI is unavailable. Check that Ollama is running "
                "and the configured model is installed."
            ),
        ) from exc

    if preview.action not in {
        "create",
        "update",
        "delete",
    }:
        raise HTTPException(
            status_code=422,
            detail=(
                preview.explanation
                or "Could not understand the instruction"
            ),
        )

    if preview.action in {"update", "delete"}:
        match = db.scalar(
            select(ActivityRecord).where(
                ActivityRecord.id == preview.record_id,
                ActivityRecord.owner_id == user.id,
            )
        )

        if not match:
            raise HTTPException(
                status_code=422,
                detail=(
                    "AI selected a record that does not "
                    "exist in your account"
                ),
            )

    if preview.action == "create" and not (
        preview.category and preview.title
    ):
        raise HTTPException(
            status_code=422,
            detail="AI preview is missing a category or title",
        )

    return preview


# --------------------------------------------------
# AI APPROVE CHANGE
# --------------------------------------------------

@app.post("/api/ai/approve")
def approve_ai_change(
    data: AIApproveIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if data.action == "create":

        if not data.category or not data.title:
            raise HTTPException(
                status_code=422,
                detail="Category and title are required",
            )

        record = ActivityRecord(
            owner_id=user.id,
            category=data.category,
            title=data.title,
            details=data.details or "",
        )

        db.add(record)

    elif data.action in {"update", "delete"}:

        record = db.scalar(
            select(ActivityRecord).where(
                ActivityRecord.id == data.record_id,
                ActivityRecord.owner_id == user.id,
            )
        )

        if not record:
            raise HTTPException(
                status_code=404,
                detail="Record not found",
            )

        if data.action == "delete":
            db.delete(record)

        else:
            if data.category is not None:
                record.category = data.category

            if data.title is not None:
                record.title = data.title

            if data.details is not None:
                record.details = data.details

    else:
        raise HTTPException(
            status_code=422,
            detail="Unsupported action",
        )

    db.commit()

    return {
        "message": "Approved change saved permanently",
        "action": data.action,
    }


# --------------------------------------------------
# SERVE REACT STATIC ASSETS
# --------------------------------------------------

if ASSETS_DIR.exists():
    app.mount(
        "/assets",
        StaticFiles(directory=ASSETS_DIR),
        name="assets",
    )


# --------------------------------------------------
# REACT SPA FALLBACK
# Keep this at the bottom of the file.
# --------------------------------------------------

@app.get("/{full_path:path}", include_in_schema=False)
def frontend_fallback(full_path: str):

    requested_file = FRONTEND_DIR / full_path

    if requested_file.is_file():
        return FileResponse(requested_file)

    if INDEX_FILE.exists():
        return FileResponse(INDEX_FILE)

    raise HTTPException(
        status_code=404,
        detail="Frontend build not found",
    )
