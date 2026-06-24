import uuid
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from auth import get_current_user
from agent import analyze_and_improve, stream_variants
from database import get_db

router = APIRouter(prefix="/api/chat", tags=["chat"])

# In-memory fallback для анонимов (Supabase для авторизованных)
_anon_sessions: dict[str, list[dict]] = {}


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str


def _load_history(session_id: str, user: dict | None) -> list[dict]:
    if user:
        db = get_db()
        rows = db.table("messages").select("role,content").eq("session_id", session_id).order("created_at").execute()
        return [{"role": r["role"], "content": r["content"]} for r in rows.data]
    return _anon_sessions.get(session_id, [])


def _save_message(session_id: str, role: str, content: str, user: dict | None):
    if user:
        db = get_db()
        db.table("messages").insert({"session_id": session_id, "role": role, "content": content}).execute()
    else:
        _anon_sessions.setdefault(session_id, []).append({"role": role, "content": content})


def _create_session(session_id: str, user: dict | None):
    if user:
        db = get_db()
        db.table("sessions").insert({"id": session_id, "user_id": user["sub"]}).execute()
    else:
        _anon_sessions.setdefault(session_id, [])


@router.post("")
async def chat(req: ChatRequest, user: dict | None = Depends(get_current_user)):
    session_id = req.session_id or str(uuid.uuid4())

    # Создаём сессию если новая
    if not req.session_id:
        _create_session(session_id, user)

    _save_message(session_id, "user", req.message, user)
    history = _load_history(session_id, user)

    result = analyze_and_improve(history)
    action = result.get("action", "error")

    if action == "variants":
        variants = result.get("variants", [])
        assistant_msg = "Вот 3 улучшенных варианта промпта:\n" + "\n\n".join(
            f"Вариант {i+1}: {v}" for i, v in enumerate(variants)
        )
        _save_message(session_id, "assistant", assistant_msg, user)
        return {"session_id": session_id, "action": "variants", "variants": variants}

    elif action == "clarify":
        questions = result.get("questions", [])
        assistant_msg = "Мне нужно уточнить несколько деталей:\n" + "\n".join(
            f"{i+1}. {q}" for i, q in enumerate(questions)
        )
        _save_message(session_id, "assistant", assistant_msg, user)
        return {"session_id": session_id, "action": "clarify", "questions": questions}

    return {"session_id": session_id, "action": "error", "message": result.get("message")}


@router.post("/stream")
async def chat_stream(req: ChatRequest, user: dict | None = Depends(get_current_user)):
    session_id = req.session_id or str(uuid.uuid4())

    if not req.session_id:
        _create_session(session_id, user)

    _save_message(session_id, "user", req.message, user)
    history = _load_history(session_id, user)

    result = analyze_and_improve(history)
    action = result.get("action", "error")

    if action == "clarify":
        questions = result.get("questions", [])
        assistant_msg = "Мне нужно уточнить несколько деталей:\n" + "\n".join(
            f"{i+1}. {q}" for i, q in enumerate(questions)
        )
        _save_message(session_id, "assistant", assistant_msg, user)

        import json
        def gen():
            yield f"data: {json.dumps({'action':'clarify','session_id':session_id,'questions':questions}, ensure_ascii=False)}\n\n"
        return StreamingResponse(gen(), media_type="text/event-stream")

    def variant_gen():
        import json
        full_text = ""
        for chunk in stream_variants(history):
            full_text += chunk
            yield f"data: {json.dumps({'chunk': chunk}, ensure_ascii=False)}\n\n"
        _save_message(session_id, "assistant", full_text, user)
        yield f"data: {json.dumps({'action':'done','session_id':session_id}, ensure_ascii=False)}\n\n"

    return StreamingResponse(variant_gen(), media_type="text/event-stream")
