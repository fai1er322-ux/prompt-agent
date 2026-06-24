from fastapi import APIRouter
from pydantic import BaseModel
from agent import analyze_and_improve

router = APIRouter(prefix="/api/refine", tags=["refine"])


class RefineRequest(BaseModel):
    prompt: str
    context: str | None = None


@router.post("")
async def refine(req: RefineRequest):
    """One-shot REST API для AI-проектов."""
    message = req.prompt
    if req.context:
        message += f"\n\nДополнительный контекст: {req.context}"

    history = [{"role": "user", "content": message}]
    result = analyze_and_improve(history)

    if result.get("action") == "variants":
        return {"variants": result["variants"]}

    # Второй проход с указанием генерировать несмотря на неясность
    history += [
        {"role": "assistant", "content": str(result)},
        {"role": "user", "content": "Сгенерируй 3 варианта промпта с разумными допущениями для недостающего контекста."}
    ]
    result2 = analyze_and_improve(history)
    return {"variants": result2.get("variants", [])}
