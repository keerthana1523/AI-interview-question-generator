# AI Interview Question Generator

An AI-powered web application that generates personalised **technical** and **HR/behavioural** interview questions from an uploaded resume and a selected job role.

---

## Features

- 📄 **Resume upload** – supports PDF and DOCX (up to 5 MB)
- 🎯 **Job role selection** – 15 popular tech/business roles
- 🤖 **AI-generated questions** – powered by Google Gemini (primary), OpenAI (fallback), or built-in templates (demo mode)
- ⚙️ **Customisable question counts** – 1–10 technical and 1–10 HR questions
- 📋 **Copy & download** – export questions as plain text
- 🔁 **Regenerate** – get a fresh set of questions with one click
- 📱 **Responsive UI** – works on desktop and mobile

---

## Tech Stack

| Layer    | Technology |
|----------|-----------|
| Backend  | Python 3.12 · Flask 3 · Flask-CORS |
| AI       | Google Gemini 1.5 Flash / OpenAI GPT-3.5-turbo |
| Parsing  | pdfplumber (PDF) · python-docx (DOCX) |
| Frontend | Vanilla HTML · CSS3 · JavaScript (ES6) |
| Testing  | pytest |

---

## Quick Start

### 1 · Clone the repository

```bash
git clone https://github.com/keerthana1523/AI-interview-question-generator.git
cd AI-interview-question-generator
```

### 2 · Create a virtual environment and install dependencies

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3 · Configure your API key (optional)

Copy `.env.example` to `.env` and fill in **at least one** key:

```bash
cp .env.example .env
```

```
GEMINI_API_KEY=your_gemini_api_key_here   # https://aistudio.google.com/app/apikey
OPENAI_API_KEY=your_openai_api_key_here   # https://platform.openai.com/api-keys
```

> **No API key?**  The app still works – it falls back to a built-in template engine that generates questions from resume keywords.

### 4 · Run the app

```bash
python app.py
```

Open [http://localhost:5000](http://localhost:5000) in your browser.

### 5 · Production deployment (Gunicorn)

```bash
gunicorn -w 4 -b 0.0.0.0:8000 app:app
```

---

## API Reference

| Method | Endpoint         | Description |
|--------|------------------|-------------|
| GET    | `/`              | Serve the single-page frontend |
| GET    | `/api/job-roles` | Return the list of supported job roles |
| POST   | `/api/upload`    | Upload and parse a resume (multipart/form-data, field: `resume`) |
| POST   | `/api/generate`  | Generate interview questions (JSON body) |

### POST `/api/upload`

**Request:** `multipart/form-data` with field `resume` (PDF or DOCX).

**Response (200):**
```json
{
  "filename": "john_doe_resume.pdf",
  "preview": "John Doe\nSoftware Engineer...",
  "text": "<full extracted text>"
}
```

### POST `/api/generate`

**Request body:**
```json
{
  "job_role":      "Software Engineer",
  "resume_text":   "<extracted resume text>",
  "num_technical": 5,
  "num_hr":        5
}
```

**Response (200):**
```json
{
  "questions": "**Technical Questions**\n1. ..."
}
```

---

## Running Tests

```bash
pytest tests/ -v
```

---

## Project Structure

```
AI-interview-question-generator/
├── app.py               # Flask application & API
├── requirements.txt     # Python dependencies
├── .env.example         # Environment variable template
├── templates/
│   └── index.html       # Single-page frontend
├── static/
│   ├── style.css        # Styles
│   └── script.js        # Frontend logic
├── tests/
│   └── test_app.py      # pytest test suite
└── uploads/             # Temporary upload directory (auto-created)
```

---

## Environment Variables

| Variable      | Description |
|---------------|-------------|
| `GEMINI_API_KEY` | Google Gemini API key (preferred AI provider) |
| `OPENAI_API_KEY` | OpenAI API key (secondary AI provider) |
| `SECRET_KEY`  | Flask secret key (change in production) |
| `FLASK_ENV`   | `development` or `production` |

---

## License

[MIT](LICENSE)
