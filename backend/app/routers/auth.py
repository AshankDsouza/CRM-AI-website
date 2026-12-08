import sqlite3

from fastapi import APIRouter, Depends, HTTPException, status

from ..database import get_db, utcnow
from ..models import User
from ..schemas import Token, UserCreate, UserLogin, UserOut
from ..security import create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", response_model=Token, status_code=status.HTTP_201_CREATED)
def signup(data: UserCreate, db: sqlite3.Connection = Depends(get_db)):
    email = data.email.lower()
    if db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    row = db.execute(
        "INSERT INTO users (email, full_name, hashed_password, created_at) VALUES (?, ?, ?, ?) RETURNING *",
        (email, data.full_name.strip(), hash_password(data.password), utcnow()),
    ).fetchone()
    db.commit()
    user = User(**row)
    return Token(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.post("/login", response_model=Token)
def login(data: UserLogin, db: sqlite3.Connection = Depends(get_db)):
    row = db.execute("SELECT * FROM users WHERE email = ?", (data.email.lower(),)).fetchone()
    if row is None or not verify_password(data.password, row["hashed_password"]):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    user = User(**row)
    return Token(access_token=create_access_token(user.id), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return UserOut.model_validate(user)
