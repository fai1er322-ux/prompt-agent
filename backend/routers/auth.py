from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel
from database import get_db
from auth import get_current_user

router = APIRouter(prefix="/api/auth", tags=["auth"])


class AuthRequest(BaseModel):
    email: str
    password: str


@router.post("/signup")
async def signup(req: AuthRequest):
    db = get_db()
    res = db.auth.sign_up({"email": req.email, "password": req.password})
    if res.user is None:
        raise HTTPException(400, "Не удалось зарегистрироваться")
    session = res.session
    return {
        "token": session.access_token if session else None,
        "user": {"id": res.user.id, "email": res.user.email},
        "message": "Проверьте email для подтверждения" if not session else None
    }


@router.post("/login")
async def login(req: AuthRequest):
    db = get_db()
    try:
        res = db.auth.sign_in_with_password({"email": req.email, "password": req.password})
    except Exception as e:
        raise HTTPException(401, "Неверный email или пароль")
    return {
        "token": res.session.access_token,
        "user": {"id": res.user.id, "email": res.user.email}
    }


@router.post("/logout")
async def logout(user: dict = Depends(get_current_user)):
    db = get_db()
    try:
        db.auth.sign_out()
    except Exception:
        pass
    return {"status": "ok"}


@router.get("/me")
async def me(user: dict | None = Depends(get_current_user)):
    if not user:
        return {"user": None}
    return {"user": {"id": user["sub"], "email": user.get("email")}}
