# Моніторинг новобудов Тернопіль — Python-версія

Те саме, що й робочий процес n8n: раз на годину перевіряє, чи настав обраний час, і якщо так —
збирає ціни з DIM.RIA (безкоштовні публічні endpoint'и, без api_key і без лімітів), Lider.org.ua,
Telegram-каналу й курсу НБУ, формує звіт через OpenAI і надсилає його в Telegram та на пошту.
Окремий маленький вебсервіс (`webhook/`) відповідає на команди `/start /help /report /status`.

Дані (історія цін, налаштування, кеш бота) лишаються в тих самих Google Таблицях, що й зараз.

---

## 0. Що вам знадобиться зробити самостійно

Я не можу створювати акаунти чи ключі від вашого імені — ось що саме потрібно зробити руками,
решту (код, конфігурацію) вже підготовлено нижче.

| Що | Навіщо |
|---|---|
| Новий GitHub-акаунт (окремий від особистого) | Тут житиме код і тут само запускатиметься щогодинна перевірка |
| Новий OpenAI API-ключ | Старий ключ зберігався лише в n8n і його звідти не дістати |
| Ключ сервісного акаунту Google (JSON) | Для читання/запису тих самих Google Таблиць |
| Акаунт на [render.com](https://render.com) (можна той самий GitHub-акаунт для входу) | Хостить маленький сервіс для команд боту |
| Персональний токен GitHub (Personal Access Token) | Щоб сервіс на Render міг "натиснути" кнопку запуску звіту в GitHub Actions |

Дані, які вже є і нічого створювати не треба: Telegram bot token, пошта-відправник
`ternopil.pricing.bot@gmail.com` з паролем додатку, адреса отримувача `archibud.te@gmail.com`.

---

## 1. GitHub: репозиторій

1. Зареєструйте новий GitHub-акаунт (якщо ще нема окремого для бота).
2. New repository → назва на кшталт `ternopil-pricing-bot` → **Private** → Create.
3. Завантажте всі файли з цієї теки у репозиторій. Найпростіше — через веб-інтерфейс:
   "Add file" → "Upload files" → перетягніть усю теку (GitHub сам розкладе підпапки).
   Якщо є git локально:
   ```bash
   cd ternopil-pricing-bot
   git init
   git add .
   git commit -m "Initial Python version"
   git branch -M main
   git remote add origin https://github.com/<ваш-акаунт>/ternopil-pricing-bot.git
   git push -u origin main
   ```

### Секрети репозиторію

Settings → Secrets and variables → Actions → "New repository secret" для кожного з них:

| Назва | Значення |
|---|---|
| `TELEGRAM_BOT_TOKEN` | токен бота (той самий, що й зараз) |
| `TELEGRAM_ADMIN_CHAT_ID` | `8008058830` |
| `OPENAI_API_KEY` | новий ключ з platform.openai.com/api-keys |
| `SMTP_USER` | `ternopil.pricing.bot@gmail.com` |
| `SMTP_PASSWORD` | пароль додатку Gmail (16 символів без пробілів) |
| `REPORT_EMAIL_TO` | `archibud.te@gmail.com` |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | весь вміст JSON-файлу ключа (крок 2) одним рядком |

---

## 2. Google: ключ сервісного акаунту

Потрібен файл-ключ для акаунту, який вже має доступ до трьох таблиць
(`b2b-auto@b2b-automaized.iam.gserviceaccount.com`), **або** новий сервісний акаунт, якщо до
Google Cloud Console того проєкту немає доступу.

**Якщо є доступ до Google Cloud Console цього проєкту:**
console.cloud.google.com → IAM & Admin → Service Accounts → знайти `b2b-auto@...` → Keys →
Add Key → Create new key → JSON → завантажиться файл.

**Якщо доступу нема (простіше й надійніше для нового бота):**
1. Створити новий проєкт у Google Cloud Console.
2. Enable API → увімкнути **Google Sheets API**.
3. IAM & Admin → Service Accounts → Create Service Account → будь-яка назва.
4. Keys → Add Key → JSON → завантажиться файл.
5. Відкрити кожну з трьох таблиць нижче → Share → вставити email нового сервісного акаунту
   (виглядає як `щось@проєкт.iam.gserviceaccount.com`) з правом **Editor**:
   - Історія цін: `16IXnM6gzU3rr0SWkFN0pYOPqUF4I82UJ27QpUpToiyo`
   - Налаштування звіту: `1Tcsm_g702yGUmF9HIZhV1WuMZg7xczwbrVgxGBzFMrY`
   - Бот — стан: `1DZUfQ2OIG-k4w01Ph9dNB7L73ynpaI52pVNqHFFsVEE`

Вміст завантаженого JSON-файлу — це і є значення секрету `GOOGLE_SERVICE_ACCOUNT_JSON` вище.

**Перевірте заголовки (перший рядок) таблиці "Бот — стан"** — там мають бути колонки
`last_report_text` і `last_report_at` (додайте, якщо їх там ще нема; це єдині дві колонки, які
Python-версія читає/пише в цій таблиці).

---

## 3. Перший тест звіту

GitHub → ваш репозиторій → Actions → "Hourly price report check" → **Run workflow** (кнопка
праворуч) → Run. Це примусовий запуск (`--force`), не чекає на годину зі сторінки Налаштування.

Прогін займає кілька хвилин (ті самі ~20 запитів до DIM.RIA, тепер без жодних лімітів). Якщо все
добре — прийде повідомлення в Telegram і лист на пошту. Якщо ні — відкрийте цей прогін в Actions,
там повний лог python-помилки.

Після цього щогодинний запуск (`35 * * * *` — хвилина 35 щогодини) вже не треба нічого робити,
GitHub сам усе виконає; `report.py` сам вирішує, чи це та година, яку вказано в таблиці
Налаштування.

---

## 4. Render: сервіс для команд боту

1. render.com → New → **Blueprint** → підключити той самий GitHub-репозиторій
   (Render сам прочитає `render.yaml`) → Apply.
2. Після створення сервісу: Environment → додати змінні:
   - `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ADMIN_CHAT_ID` — ті самі значення
   - `GITHUB_TOKEN` — персональний токен (GitHub → Settings → Developer settings → Personal
     access tokens → Fine-grained → дати лише право "Actions: Read and write" саме на цей
     репозиторій)
   - `GITHUB_REPO` — `ваш-акаунт/ternopil-pricing-bot`
3. Environment → **Secret Files** → додати файл з назвою `service-account.json`, вміст — той
   самий JSON-ключ з кроку 2.
4. Після деплою Render дасть адресу типу `https://ternopil-bot-webhook.onrender.com`.

### Увімкнути вебхук у Telegram

Спершу переконайтесь, що СТАРИЙ бот у n8n вимкнений (опитування і вебхук на одному токені
одночасно не працюють — Telegram дозволяє лише щось одне). Потім один раз виконайте (підставте
свою адресу з Render і токен бота):

```bash
curl "https://api.telegram.org/bot<ТОКЕН>/setWebhook?url=https://ternopil-bot-webhook.onrender.com/telegram-webhook"
```

Команди `/start`, `/help`, `/report`, `/status` одразу мають запрацювати.

**Важливий нюанс безкоштовного тарифу Render:** сервіс "засинає" після ~15 хв без запитів і
прокидається десь за 30-60 секунд на перше повідомлення після тиші — Telegram сам повторить
доставку, тож команда не губиться, просто перша відповідь після паузи повільніша.

---

## 5. Що робити зі старим n8n

Коли нова версія підтверджено пропрацює кілька днів — вимкніть (Deactivate) обидва старих
workflow в n8n, щоб не було двох паралельних звітів. Самі Google Таблиці чіпати не треба, вони
спільні для обох версій.

---

## Структура файлів

```
bot/
  config.py          — усі налаштування з змінних середовища
  sheets.py          — читання/запис трьох Google Таблиць
  currency.py        — конвертація $/грн у USD
  geocode.py         — визначення району (Nominatim + обхід для сіл-супутників)
  aggregate.py       — дедуплікація + складання даних звіту (district/rooms/own_complex)
  notify.py          — текст звіту через OpenAI + надсилання в Telegram/на пошту
  report.py          — головний сценарій (запускає GitHub Actions)
  sources/
    dimria.py         — DIM.RIA (вільні endpoint'и, без api_key)
    lider.py          — Lider.org.ua
    telegram_channel.py — публічний Telegram-канал
    nbu.py            — курс НБУ
webhook/
  app.py             — Flask-сервіс команд боту (хоститься на Render)
.github/workflows/report.yml — щогодинний запуск звіту
render.yaml          — опис сервісу для Render
```
