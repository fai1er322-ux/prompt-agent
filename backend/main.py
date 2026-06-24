import os
import uuid
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv
from agent import analyze_and_improve, stream_variants

load_dotenv()

app = FastAPI(title="Prompt Engineering Agent", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory session store: session_id -> list of messages
sessions: dict[str, list[dict]] = {}


class ChatRequest(BaseModel):
    session_id: str | None = None
    message: str


class RefineRequest(BaseModel):
    prompt: str
    context: str | None = None


class SessionResponse(BaseModel):
    session_id: str
    action: str
    questions: list[str] | None = None
    variants: list[str] | None = None
    message: str | None = None


@app.get("/", response_class=HTMLResponse)
async def serve_ui():
    with open(os.path.join(os.path.dirname(__file__), "../frontend/index.html")) as f:
        return f.read()


@app.post("/chat", response_model=SessionResponse)
async def chat(req: ChatRequest):
    """
    Multi-turn chat endpoint. Maintains session state.
    - First message: analyze the rough prompt
    - If clarifying: user answers questions, then generate variants
    """
    session_id = req.session_id or str(uuid.uuid4())

    if session_id not in sessions:
        sessions[session_id] = []

    sessions[session_id].append({"role": "user", "content": req.message})

    result = analyze_and_improve(sessions[session_id])

    action = result.get("action", "error")

    if action == "variants":
        variants = result.get("variants", [])
        assistant_msg = f"Вот 3 улучшенных варианта промпта:\n" + "\n\n".join(
            f"Вариант {i+1}: {v}" for i, v in enumerate(variants)
        )
        sessions[session_id].append({"role": "assistant", "content": assistant_msg})
        return SessionResponse(
            session_id=session_id,
            action="variants",
            variants=variants,
        )
    elif action == "clarify":
        questions = result.get("questions", [])
        assistant_msg = "Мне нужно уточнить несколько деталей:\n" + "\n".join(
            f"{i+1}. {q}" for i, q in enumerate(questions)
        )
        sessions[session_id].append({"role": "assistant", "content": assistant_msg})
        return SessionResponse(
            session_id=session_id,
            action="clarify",
            questions=questions,
        )
    else:
        raise HTTPException(status_code=500, detail=result.get("message", "Unknown error"))


@app.post("/chat/stream")
async def chat_stream(req: ChatRequest):
    """
    Streaming version of /chat. Returns SSE stream.
    Use when you want real-time output for variant generation.
    """
    session_id = req.session_id or str(uuid.uuid4())

    if session_id not in sessions:
        sessions[session_id] = []

    sessions[session_id].append({"role": "user", "content": req.message})

    # First do a quick analysis to decide action
    result = analyze_and_improve(sessions[session_id])
    action = result.get("action", "error")

    if action == "clarify":
        questions = result.get("questions", [])
        assistant_msg = "Мне нужно уточнить несколько деталей:\n" + "\n".join(
            f"{i+1}. {q}" for i, q in enumerate(questions)
        )
        sessions[session_id].append({"role": "assistant", "content": assistant_msg})

        def clarify_gen():
            yield f"data: {{'action':'clarify','session_id':'{session_id}','questions':{questions}}}\n\n"

        return StreamingResponse(clarify_gen(), media_type="text/event-stream")

    elif action == "variants":
        # Stream the variants
        collected = []

        def variant_gen():
            full_text = ""
            for chunk in stream_variants(sessions[session_id]):
                full_text += chunk
                yield f"data: {chunk}\n\n"
            sessions[session_id].append({"role": "assistant", "content": full_text})
            yield f"data: [DONE]\n\n"

        return StreamingResponse(variant_gen(), media_type="text/event-stream")

    else:
        raise HTTPException(status_code=500, detail="Agent error")


@app.post("/refine")
async def refine(req: RefineRequest):
    """
    One-shot REST API: takes a prompt (+ optional context), returns 3 variants immediately.
    Ideal for AI backend integrations.
    """
    message = req.prompt
    if req.context:
        message += f"\n\nДополнительный контекст: {req.context}"

    history = [{"role": "user", "content": message}]
    result = analyze_and_improve(history)

    if result.get("action") == "variants":
        return {"variants": result["variants"]}

    # If still unclear, do a second pass with instruction to generate anyway
    history.append({
        "role": "assistant",
        "content": str(result)
    })
    history.append({
        "role": "user",
        "content": "Please generate 3 prompt variants based on what you have. Make reasonable assumptions for any missing context."
    })
    result2 = analyze_and_improve(history)
    return {"variants": result2.get("variants", [])}


@app.delete("/session/{session_id}")
async def clear_session(session_id: str):
    """Clear a session's conversation history."""
    if session_id in sessions:
        del sessions[session_id]
    return {"status": "cleared"}


@app.get("/health")
async def health():
    return {"status": "ok"}
