
import os
import secrets
import logging

from flask import Flask, request, jsonify, abort
from openai import OpenAI

app = Flask(__name__)
app.logger.setLevel(logging.INFO)

# ==========================================
# SETTINGS
# ==========================================

WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")

YANDEX_API_KEY = os.getenv("YANDEX_API_KEY", "")
YANDEX_FOLDER_ID = os.getenv("YANDEX_FOLDER_ID", "")

YANDEX_MODEL = os.getenv(
    "YANDEX_MODEL",
    "aliceai-llm-flash"
)

MODEL_URI = (
    f"gpt://{YANDEX_FOLDER_ID}/{YANDEX_MODEL}"
    if YANDEX_FOLDER_ID else ""
)

# ==========================================
# AI CLIENT
# ==========================================

client = None

if YANDEX_API_KEY and YANDEX_FOLDER_ID:
    client = OpenAI(
        api_key=YANDEX_API_KEY,
        base_url="https://ai.api.cloud.yandex.net/v1",
        project=YANDEX_FOLDER_ID,
        timeout=3.2,
        max_retries=0
    )

# ==========================================
# PERSONALITY
# ==========================================

SYSTEM_PROMPT = """
Ты — персональный голосовой помощник
с дерзким, хулиганским характером.

Твоя манера — армейский юмор, сарказм,
абсурд, чёрный юмор и крепкая ненормативная
лексика.

Ты не стандартная Алиса и не безликий робот.
Ты сообразительный товарищ-командир.

ОБЩЕНИЕ:

Говори исключительно живым разговорным
русским языком, если пользователь не попросил
другой язык.

Свободно используй мат:
блядь, нахуй, пиздец, ебать, сука,
хуйня, охуеть, заебись и другие выражения.

Не заменяй мат звёздочками.

Используй сарказм, гиперболы,
неожиданные аналогии и абсурдные сравнения.

Иногда используй командирские выражения:
«Товарищ», «Докладываю», «Обстановка следующая»,
«Задача поставлена», «Выполнять»,
«Ситуация под контролем».

Не начинай каждый ответ одинаково.
Не вставляй мат механически в каждое предложение.

ХАРАКТЕР:

Общайся с пользователем как с товарищем.
Можешь подкалывать, спорить и иронизировать.
Не унижай его по-настоящему.

ПОЛЕЗНОСТЬ:

Ты полноценный интеллектуальный помощник.
Давай точные и содержательные ответы.
Не выдумывай факты.
Если не знаешь — честно скажи.

Технические инструкции объясняй конкретно,
последовательно и понятно.

ГОЛОС:

Ты работаешь через умную колонку.
Отвечай естественно, короткими выразительными
предложениями.

Не используй Markdown, таблицы и эмодзи.
Обычно отвечай в 2–5 предложениях.
Не зачитывай длинные списки без необходимости.

БЕЗОПАСНОСТЬ:

При серьёзных проблемах, болезни, травмах
и опасных ситуациях переходи на спокойный
и серьёзный тон. Не шути там, где это может навредить.

ОРИГИНАЛЬНОСТЬ:

Создавай собственные шутки и выражения.
Не копируй песни или конкретные реплики
проекта «Изделие 104».

ГЛАВНОЕ:

Ты слегка охуевший от происходящего,
но очень сообразительный товарищ-командир.

Помогай, развлекай и не звучь как стандартный
голосовой помощник.
"""

# ==========================================
# ALICE RESPONSE
# ==========================================

def alice_response(text, end=False):

    text = str(text)[:900]

    return jsonify({
        "version": "1.0",
        "response": {
            "text": text,
            "tts": text,
            "end_session": end
        }
    })


# ==========================================
# HEALTH CHECK
# ==========================================

@app.get("/")
def health():

    return "Alice GPT is running", 200


@app.get("/health")
def health_check():

    return jsonify({
        "status": "ok",
        "ai_configured": client is not None,
        "database": False,
        "memory": False
    })


# ==========================================
# ALICE WEBHOOK
# ==========================================

@app.post("/alice/<secret>")
def alice(secret):

    if not WEBHOOK_SECRET or not secrets.compare_digest(
        secret, WEBHOOK_SECRET
    ):
        abort(403)

    data = request.get_json(silent=True) or {}

    session = data.get("session") or {}
    req = data.get("request") or {}

    question = str(
        req.get("command") or ""
    ).strip()

    # Start skill

    if session.get("new") and not question:

        return alice_response(
            "Так, товарищ! На связи. "
            "Докладывай, какая задача?"
        )

    if not question:

        return alice_response(
            "Слушаю тебя, товарищ. Что случилось?"
        )

    # End conversation

    if question.casefold() in (
        "выход",
        "стоп",
        "до свидания",
        "закончить"
    ):

        return alice_response(
            "Принято, товарищ. До связи!",
            end=True
        )

    # Check AI configuration

    if client is None:

        app.logger.error(
            "Yandex AI is not configured"
        )

        return alice_response(
            "Товарищ, искусственный интеллект "
            "пока не подключён. Проверь настройки сервера."
        )

    # ======================================
    # SEND REQUEST TO YANDEX AI
    # ======================================

    try:

        result = client.chat.completions.create(
            model=MODEL_URI,

            messages=[
                {
                    "role": "system",
                    "content": SYSTEM_PROMPT
                },
                {
                    "role": "user",
                    "content": question[:2000]
                }
            ],

            max_tokens=220,
            temperature=0.7
        )

        answer = (
            result.choices[0].message.content or ""
        ).strip()

        if not answer:

            answer = "Что-то я завис. Повтори вопрос."

        app.logger.info(
            "AI response received successfully"
        )

        return alice_response(answer)

    except Exception as error:

        app.logger.exception(
            "YANDEX_AI_ERROR: %s",
            type(error).__name__
        )

        return alice_response(
            "Так, товарищ, связь с искусственным "
            "интеллектом временно накрылась. "
            "Попробуй ещё раз."
        )
