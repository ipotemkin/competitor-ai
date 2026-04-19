# 🔍 Мониторинг конкурентов - AI Ассистент

MVP приложение для анализа конкурентной среды с поддержкой мультимодальности (текст и изображения).

![Python](https://img.shields.io/badge/Python-3.9+-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)
![OpenAI](https://img.shields.io/badge/OpenAI-GPT--4o-purple.svg)

## 📋 Описание

Приложение позволяет:
- **Анализировать текст конкурентов** — получать структурированную аналитику с сильными/слабыми сторонами, уникальными предложениями и рекомендациями
- **Анализировать изображения** — баннеры, скриншоты, PDF (первая страница), оценки дизайна и рекомендации
- **Парсить сайты** — Selenium, скриншот страницы и AI-анализ по URL
- **Хранить историю** — последние 10 запросов сохраняются для быстрого доступа

## 🚀 Быстрый старт

### 1. Клонирование и установка зависимостей

```bash
# Клонируйте репозиторий
cd competitor-monitor

# Создайте виртуальное окружение
python -m venv venv

# Активируйте окружение
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Установите зависимости
pip install -r requirements.txt
```

### 2. Настройка переменных окружения

Создайте файл `.env` в корне проекта (используйте `env.example.txt` как шаблон):

```env
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-4o-mini
OPENAI_VISION_MODEL=gpt-4o-mini
```

### 3. Запуск приложения

```bash
# Запуск сервера
python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Приложение будет доступно по адресу: http://localhost:8000

## 📂 Примеры из папки `data`

В каталоге [data/](data/) лежат тестовые материалы: PDF-файлы для анализа как изображения и список URL для парсинга.

Ниже — **скриншоты веб-интерфейса** (файлы из [docs/](docs/)): разбор сайта **https://libcat.ru/**, он же есть в [data/landings.txt](data/landings.txt). Тот же вид карточек результата вы получите и при загрузке соответствующего PDF из `data/*.pdf` через «Анализ изображений».

![Парсинг libcat.ru — форма и вкладка](docs/example_libcat_ru_1.png)

![Парсинг libcat.ru — блок результатов](docs/example_libcat_ru_2.png)

![Парсинг libcat.ru — детали анализа](docs/example_libcat_ru_3.png)

### Анализ изображения / PDF (`POST /analyze_image`)

Файлы `*.pdf` в `data/` — это страницы лендингов; API конвертирует **первую страницу** в изображение и отправляет в vision-модель.

Из корня проекта (сервер должен быть запущен на порту 8000):

```bash
curl -s -X POST "http://localhost:8000/analyze_image" \
  -F "file=@data/knigavuhe.org.pdf" | python -m json.tool
```

Другие готовые примеры:

- `data/libcat.ru.pdf`
- `data/hitmotop.me.pdf`
- `data/readli.net.pdf`
- `data/yakniga.org.pdf`
- `data/avidreaders.ru.pdf`

### Парсинг сайта (`POST /parse_demo`)

Список URL — в [data/landings.txt](data/landings.txt). Парсинг открывает страницу в headless Chrome, делает скриншот и передаёт контекст в vision-модель (при ошибке скриншота возможен fallback на текстовый анализ).

**Пример запроса** (как в [docs.md](docs.md), раздел «Парсинг сайта»):

```bash
curl -s -X POST "http://localhost:8000/parse_demo" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://libcat.ru/"}' | python -m json.tool
```

Другой быстрый вариант:

```bash
curl -s -X POST "http://localhost:8000/parse_demo" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://knigavuhe.org/"}' | python -m json.tool
```

**Форма ответа** (успех):

```json
{
  "success": true,
  "data": {
    "url": "https://libcat.ru/",
    "title": "...",
    "h1": "...",
    "first_paragraph": "...",
    "analysis": {
      "strengths": ["..."],
      "weaknesses": ["..."],
      "unique_offers": ["..."],
      "recommendations": ["..."],
      "summary": "..."
    }
  },
  "error": null
}
```

Полная схема полей и остальные эндпоинты — в [docs.md](docs.md).

Скриншоты интерфейса для этого сценария — в начале раздела «Примеры из папки `data`».

Ещё адреса из `data/landings.txt`: `https://hitmotop.me/`, `https://readli.net`, `https://yakniga.org`, `https://avidreaders.ru/`.

## 📁 Структура проекта

```
competitor-monitor/
├── backend/
│   ├── __init__.py
│   ├── main.py              # FastAPI приложение
│   ├── config.py            # Конфигурация
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py       # Pydantic модели
│   └── services/
│       ├── __init__.py
│       ├── openai_service.py    # Работа с OpenAI API
│       ├── parser_service.py    # Парсинг веб-страниц
│       └── history_service.py   # Управление историей
├── frontend/
│   ├── index.html           # HTML страница
│   ├── styles.css           # Стили
│   └── app.js               # JavaScript логика
├── data/                    # Примеры: PDF для анализа, landings.txt с URL
├── docs/                    # Скриншоты примеров парсинга (libcat.ru)
├── requirements.txt         # Зависимости Python
├── env.example.txt          # Пример .env файла
├── history.json             # Файл истории (создаётся автоматически)
├── README.md                # Этот файл
└── docs.md                  # Документация API
```

## 🔧 Функциональность

### Анализ текста (`/analyze_text`)
- Принимает текст конкурента (минимум 10 символов)
- Возвращает:
  - Сильные стороны
  - Слабые стороны
  - Уникальные предложения
  - Рекомендации по улучшению
  - Общее резюме

### Анализ изображений (`/analyze_image`)
- Форматы: PNG, JPG, GIF, WEBP, PDF (анализируется первая страница PDF)
- Возвращает: описание, инсайты, оценку визуального стиля, блок метрик (дизайн, анимация, реклама, типы контента), рекомендации

### Парсинг сайтов (`/parse_demo`)
- URL сайта; парсинг через Selenium (Chrome)
- Извлекает title, h1, первый абзац, скриншот страницы
- AI-анализ по скриншоту и контексту (те же метрики, что для визуального сценария)

### История (`/history`)
- Хранит последние 10 запросов
- Сохраняет тип запроса, краткое описание, время

## 🛠️ Технологии

- **Backend**: FastAPI, Python 3.9+
- **AI**: OpenAI GPT-4o-mini (или GPT-4.1)
- **Frontend**: Vanilla JS, CSS3
- **Парсинг**: Selenium, Chrome; PDF-рендер: PyMuPDF
- **Валидация**: Pydantic

## 📖 API Документация

После запуска сервера доступна интерактивная документация:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

Подробная документация API в файле [docs.md](docs.md)

## ⚠️ Требования

- Python 3.9+
- OpenAI API ключ с доступом к GPT-4o-mini или GPT-4.1
- Интернет-соединение для работы AI и парсинга

## 📝 Лицензия

MIT License

