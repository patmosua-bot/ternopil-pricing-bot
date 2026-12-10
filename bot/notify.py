"""OpenAI report text generation + delivery (Telegram + email). Prompts ported verbatim from
the n8n OpenAI node - don't rephrase them casually, several clauses (no source badges, no WoW
%, the own_complex end-of-report block) were added in direct response to user complaints."""
import json
import smtplib
from email.mime.text import MIMEText

import requests

from . import config

_SYSTEM_PROMPT = (
    "Ти аналітик ринку нерухомості новобудов Тернополя. Пиши ДУЖЕ СТИСЛИЙ діловий тижневий звіт "
    "українською мовою для Telegram. Використовуй HTML-теги <b></b> (parse_mode=HTML), НЕ "
    "використовуй markdown (** або #). Ціни за м² (`district_avg_price_m2_usd`, `avg_price_m2_usd`) "
    "уже в доларах — пиши їх із позначкою $. НЕ згадуй джерело даних, НЕ показуй зміну у % до "
    "минулого тижня, НЕ показуй кількість оголошень, НЕ цитуй текст оголошень. Для кожного об'єкта "
    "(`complexes[].name`) згадуй умови (єОселя / сертифікат / розстрочка) ОДНИМ коротким рядком "
    "ЛИШЕ якщо хоча б одна з `has_eoselya`/`has_certificate`/`has_installment` дорівнює true; якщо "
    "всі три false — вкажи просто назву без жодної згадки умов (без слова 'ні'). Якщо в даних є "
    "об'єкт own_complex і він не null — ОБОВ'ЯЗКОВО ЗАВЕРШИ звіт окремим блоком з трьох рядків "
    "(після всього іншого, останнім): (1) середня ціна по ринку — own_complex.market_avg_price_m2_usd "
    "у $, вкажи на основі чого (own_complex.market_basis); (2) наша ціна — own_complex.name і "
    "own_complex.avg_price_m2_usd у $; (3) готовий висновок own_complex.verdict — просто природно "
    "встав цей текст у речення, не вигадуй власну оцінку і не змінюй його суть. Якщо own_complex "
    "дорівнює null — взагалі не згадуй жодної з цих трьох речей."
)

_USER_PROMPT_TEMPLATE = (
    "Дані по районах Тернополя за цей тиждень, ціни в USD (JSON): {data}\n\n"
    "Формат звіту (максимально коротко):\n"
    "Для кожного району (by_district): назва району — середня ціна за м² в $ "
    "(district_avg_price_m2_usd). Під ним одним рядком через кому перелічити назви об'єктів "
    "(complexes[].name), і якщо в когось є єОселя/сертифікат/розстрочка — додати через тире після "
    "назви, наприклад 'ЖК Київський — єОселя'.\n"
    "Наприкінці один короткий рядок: середня ціна за м² в $ окремо для 1-кімнатних і 2-кімнатних "
    "(by_rooms) по місту.\n"
    "Якщо own_complex не null — В САМОМУ КІНЦІ звіту додай блок: середня ціна по ринку "
    "(own_complex.market_avg_price_m2_usd, з приміткою own_complex.market_basis), наша ціна "
    "(own_complex.name, own_complex.avg_price_m2_usd), і висновок own_complex.verdict."
)


def generate_report_text(report_data: dict) -> str:
    payload = {
        "model": config.OPENAI_MODEL,
        "temperature": 0.3,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": _USER_PROMPT_TEMPLATE.format(data=json.dumps(report_data, ensure_ascii=False))},
        ],
    }
    resp = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {config.OPENAI_API_KEY}"},
        json=payload, timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def send_telegram(text: str, chat_id: str | None = None):
    url = f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/sendMessage"
    resp = requests.post(url, json={
        "chat_id": chat_id or config.TELEGRAM_ADMIN_CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
    }, timeout=20)
    resp.raise_for_status()
    return resp.json()


def send_email(subject: str, html_body: str):
    msg = MIMEText(html_body, "html", "utf-8")
    msg["Subject"] = subject
    msg["From"] = config.SMTP_USER
    msg["To"] = config.REPORT_EMAIL_TO
    with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT) as server:
        server.login(config.SMTP_USER, config.SMTP_PASSWORD)
        server.sendmail(config.SMTP_USER, [config.REPORT_EMAIL_TO], msg.as_string())
