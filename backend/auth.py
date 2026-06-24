import os
from fastapi import Header, HTTPException
from jose import jwt, JWTError

SUPABASE_JWT_SECRET = os.environ.get("SUPABASE_JWT_SECRET", "")

def get_current_user(authorization: str | None = Header(default=None)) -> dict | None:
    """Возвращает payload JWT или None если анонимный."""
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.split(" ", 1)[1]
    try:
        payload = jwt.decode(token, SUPABASE_JWT_SECRET, algorithms=["HS256"],
                             options={"verify_aud": False})
        return payload
    except JWTError:
        raise HTTPException(status_code=401, detail="Неверный токен")

def require_user(authorization: str | None = Header(default=None)) -> dict:
    user = get_current_user(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Требуется авторизация")
    return user
