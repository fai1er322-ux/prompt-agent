from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from auth import get_current_user, require_user
from database import get_db

router = APIRouter(prefix="/api/prompts", tags=["prompts"])

CATEGORIES = ["Общее", "Код", "Маркетинг", "Контент", "Аналитика", "Изображения", "Обучение", "Бизнес"]


class PromptCreate(BaseModel):
    title: str
    content: str
    category: str = "Общее"
    is_public: bool = False


class PromptUpdate(BaseModel):
    title: str | None = None
    content: str | None = None
    category: str | None = None
    is_public: bool | None = None


@router.get("/library")
async def get_library(
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    user: dict | None = Depends(get_current_user)
):
    """Публичная библиотека промптов."""
    db = get_db()
    q = db.table("prompts").select("*, profiles(username)").eq("is_public", True)
    if category:
        q = q.eq("category", category)
    if search:
        q = q.ilike("title", f"%{search}%")
    result = q.order("likes", desc=True).limit(50).execute()
    return {"prompts": result.data, "categories": CATEGORIES}


@router.get("/my")
async def get_my_prompts(user: dict = Depends(require_user)):
    """Личные промпты пользователя."""
    db = get_db()
    result = db.table("prompts").select("*").eq("user_id", user["sub"]).order("created_at", desc=True).execute()
    return {"prompts": result.data}


@router.post("")
async def create_prompt(data: PromptCreate, user: dict = Depends(require_user)):
    db = get_db()
    result = db.table("prompts").insert({
        "user_id": user["sub"],
        "title": data.title,
        "content": data.content,
        "category": data.category,
        "is_public": data.is_public,
    }).execute()
    return result.data[0]


@router.patch("/{prompt_id}")
async def update_prompt(prompt_id: str, data: PromptUpdate, user: dict = Depends(require_user)):
    db = get_db()
    updates = data.model_dump(exclude_none=True)
    if not updates:
        raise HTTPException(400, "Нечего обновлять")
    result = db.table("prompts").update(updates).eq("id", prompt_id).eq("user_id", user["sub"]).execute()
    if not result.data:
        raise HTTPException(404, "Промпт не найден")
    return result.data[0]


@router.delete("/{prompt_id}")
async def delete_prompt(prompt_id: str, user: dict = Depends(require_user)):
    db = get_db()
    db.table("prompts").delete().eq("id", prompt_id).eq("user_id", user["sub"]).execute()
    return {"status": "deleted"}


@router.post("/{prompt_id}/like")
async def toggle_like(prompt_id: str, user: dict = Depends(require_user)):
    db = get_db()
    existing = db.table("prompt_likes").select("*").eq("user_id", user["sub"]).eq("prompt_id", prompt_id).execute()

    if existing.data:
        db.table("prompt_likes").delete().eq("user_id", user["sub"]).eq("prompt_id", prompt_id).execute()
        db.table("prompts").update({"likes": db.rpc("decrement", {"x": 1})}).eq("id", prompt_id).execute()
        # Простой декремент через raw update
        prompt = db.table("prompts").select("likes").eq("id", prompt_id).single().execute()
        new_likes = max(0, prompt.data["likes"] - 1)
        db.table("prompts").update({"likes": new_likes}).eq("id", prompt_id).execute()
        return {"liked": False, "likes": new_likes}
    else:
        db.table("prompt_likes").insert({"user_id": user["sub"], "prompt_id": prompt_id}).execute()
        prompt = db.table("prompts").select("likes").eq("id", prompt_id).single().execute()
        new_likes = prompt.data["likes"] + 1
        db.table("prompts").update({"likes": new_likes}).eq("id", prompt_id).execute()
        return {"liked": True, "likes": new_likes}
