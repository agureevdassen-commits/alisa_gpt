
import os
import secrets
from flask import Flask, request, jsonify, abort
from openai import OpenAI

app = Flask(__name__)

client = OpenAI(
    api_key=os.environ["OPENAI_API_KEY"],
    timeout=3.0,
    max_retries=0
)

MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
WEBHOOK_SECRET = os.environ["WEBHOOK_SECRET"]

SYSTEM_PROMPT = """
Ты персональный голосовой ИИ-помощник.
Отвечай на русском языке, если пользователь
не попросил другой язык.
Общайся естественно и по существу.
Учитывай предыдущие реплики разговора.
Не используй Markdown, таблицы и эмодзи.
Твой ответ будет озвучен умной колонкой.
Отвечай не длиннее 700 символов.
Если не знаешь ответ, скажи об этом.
"""

def alice_response(text, history=None, end=False):
    return jsonify({
        "version": "1.0",
        "response": {
            "text": text[:900],
            "tts": text[:900],
            "end_session": end
        },
        "session_state": {
            "history": history or []
        }
    })

@app.get("/")
def health():
    return "Alice GPT is running"

@app.post("/alice/<secret>")
def alice(secret):
    if not secrets.compare_digest(
        secret, WEBHOOK_SECRET
    ):
        abort(403)

    data = request.get_json()
    session = data.get("session", {})
    req = data.get("request", {})
    question = req.get("command", "").strip()

    history = (
        data.get("state", {})
        .get("session", {})
        .get("history", [])
    )

    if session.get("new"):
        history = []

    if question.lower() in (
        "выход", "стоп", "до свидания",
        "закончить"
    ):
        return alice_response(
            "До встречи!", end=True
        )

    if not question:
        return alice_response(
            "Привет! Я твой персональный "
            "помощник. Что хочешь узнать?",
            history
        )

    if question.lower() in (
        "очисти память", "новый разговор"
    ):
        return alice_response(
            "Начинаем новый разговор."
        )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT}
    ]

    messages.extend(history[-6:])
    messages.append({
        "role": "user",
        "content": question[:2000]
    })

    try:
        result = client.responses.create(
            model=MODEL,
            input=messages,
            max_output_tokens=220,
            store=False
        )

        answer = result.output_text.strip()[:900]

        if not answer:
            answer = "Попробуй уточнить вопрос."

        history.append({
            "role": "user",
            "content": question[:500]
        })

        history.append({
            "role": "assistant",
            "content": answer[:700]
        })

        return alice_response(
            answer, history[-4:]
        )

    except Exception as error:
        app.logger.warning(
            "OpenAI error: %s",
            type(error).__name__
        )
        return alice_response(
            "Не удалось быстро получить ответ. "
            "Попробуй задать вопрос ещё раз.",
            history
        )
