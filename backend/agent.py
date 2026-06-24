import os
import json
import anthropic

client = anthropic.Anthropic(api_key=os.environ.get("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = """Ты эксперт по prompt engineering. Твоя задача — помогать пользователям улучшать их промпты.

Когда получаешь черновую идею промпта, проанализируй её и реши:

1. Если промпт ПОНЯТНЫЙ (есть чёткая цель, контекст и желаемый результат):
   - Ответь JSON: {"action": "variants", "variants": ["вариант1", "вариант2", "вариант3"]}
   - Сгенерируй ровно 3 улучшенных, доработанных версии промпта

2. Если промпт НЕПОНЯТНЫЙ или РАСПЛЫВЧАТЫЙ (нет контекста, цели или формата вывода):
   - Ответь JSON: {"action": "clarify", "questions": ["вопрос1", "вопрос2", "вопрос3"]}
   - Задай ровно 2-3 уточняющих вопроса, чтобы получить недостающий контекст

3. Когда пользователь ответил на уточняющие вопросы:
   - Ответь JSON: {"action": "variants", "variants": ["вариант1", "вариант2", "вариант3"]}
   - Сгенерируй ровно 3 улучшенных варианта промпта с учётом всего контекста

Варианты должны быть значительно лучше оригинала — конкретнее, чётче и эффективнее.
Каждый вариант должен использовать немного другой угол или стиль.

ВСЕГДА отвечай только валидным JSON. Никакого текста вне JSON."""


def analyze_and_improve(conversation_history: list[dict]) -> dict:
    """
    Takes conversation history and returns either clarifying questions or prompt variants.
    conversation_history: list of {"role": "user"|"assistant", "content": "..."}
    """
    response = client.messages.create(
        model="claude-opus-4-8",
        max_tokens=16000,
        thinking={"type": "adaptive"},
        system=SYSTEM_PROMPT,
        messages=conversation_history,
    )

    # Extract text from response
    text_content = ""
    for block in response.content:
        if block.type == "text":
            text_content = block.text
            break

    try:
        result = json.loads(text_content)
        return result
    except json.JSONDecodeError:
        # Try to extract JSON from the text
        import re
        json_match = re.search(r'\{.*\}', text_content, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
        return {
            "action": "error",
            "message": "Failed to parse agent response",
            "raw": text_content
        }


def stream_variants(conversation_history: list[dict]):
    """
    Streams the final variant generation for better UX.
    Yields chunks of text.
    """
    with client.messages.stream(
        model="claude-opus-4-8",
        max_tokens=16000,
        thinking={"type": "adaptive"},
        system=SYSTEM_PROMPT,
        messages=conversation_history,
    ) as stream:
        for text in stream.text_stream:
            yield text
