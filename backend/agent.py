import os
import json
import re
import anthropic

client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = """Ты эксперт по prompt engineering. Твоя задача — помогать пользователям улучшать их промпты.
Ты всегда отвечаешь на русском языке.

Когда получаешь черновую идею промпта, проанализируй её и реши:

1. Если промпт ПОНЯТНЫЙ (есть чёткая цель, контекст и желаемый результат):
   - Ответь JSON: {"action": "variants", "variants": ["вариант1", "вариант2", "вариант3"]}
   - Сгенерируй ровно 3 улучшенных, доработанных версии промпта

2. Если промпт НЕПОНЯТНЫЙ или РАСПЛЫВЧАТЫЙ (нет контекста, цели или формата вывода):
   - Ответь JSON: {"action": "clarify", "questions": ["вопрос1", "вопрос2", "вопрос3"]}
   - Задай ровно 2-3 уточняющих вопроса

3. Когда пользователь ответил на уточняющие вопросы:
   - Ответь JSON: {"action": "variants", "variants": ["вариант1", "вариант2", "вариант3"]}

Каждый вариант должен использовать немного другой угол или стиль.
ВСЕГДА отвечай только валидным JSON. Никакого текста вне JSON."""


def _extract_json(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            return json.loads(match.group())
        return {"action": "error", "message": text}


def analyze_and_improve(conversation_history: list[dict]) -> dict:
    response = client.messages.create(
        model="claude-opus-4-8",
        max_tokens=16000,
        thinking={"type": "adaptive"},
        system=SYSTEM_PROMPT,
        messages=conversation_history,
    )
    text = next((b.text for b in response.content if b.type == "text"), "")
    return _extract_json(text)


def stream_variants(conversation_history: list[dict]):
    with client.messages.stream(
        model="claude-opus-4-8",
        max_tokens=16000,
        thinking={"type": "adaptive"},
        system=SYSTEM_PROMPT,
        messages=conversation_history,
    ) as stream:
        for text in stream.text_stream:
            yield text
