"""
AI Interview Question Generator – Flask backend.

Endpoints
---------
GET  /                       Serve the single-page frontend
GET  /api/job-roles          Return the list of supported job roles
POST /api/upload             Parse an uploaded resume (PDF or DOCX) and return its text
POST /api/generate           Generate personalised interview questions
"""

import io
import os
import re
import textwrap
from pathlib import Path

import pdfplumber
from docx import Document
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request
from flask_cors import CORS

load_dotenv()

app = Flask(__name__)
CORS(app)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "change-me")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB upload limit

UPLOAD_FOLDER = Path(__file__).parent / "uploads"
UPLOAD_FOLDER.mkdir(exist_ok=True)

ALLOWED_EXTENSIONS = {"pdf", "docx"}

# Placeholder prefix used in .env.example — keys starting with this are ignored
_PLACEHOLDER_KEY_PREFIX = "your_"

# Maximum number of resume characters sent to the AI prompt
RESUME_PROMPT_MAX_CHARS = 3000

# ---------------------------------------------------------------------------
# Job roles catalogue
# ---------------------------------------------------------------------------
JOB_ROLES = [
    "Software Engineer",
    "Frontend Developer",
    "Backend Developer",
    "Full Stack Developer",
    "Data Scientist",
    "Machine Learning Engineer",
    "DevOps Engineer",
    "Cloud Engineer",
    "Data Analyst",
    "Product Manager",
    "Cybersecurity Engineer",
    "QA / Test Engineer",
    "Mobile Developer (iOS/Android)",
    "Database Administrator",
    "Site Reliability Engineer",
]

# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------


def _allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _extract_text_pdf(file_bytes: bytes) -> str:
    text_parts = []
    with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts)


def _extract_text_docx(file_bytes: bytes) -> str:
    doc = Document(io.BytesIO(file_bytes))
    return "\n".join(para.text for para in doc.paragraphs if para.text.strip())


def _extract_resume_text(file_bytes: bytes, filename: str) -> str:
    ext = filename.rsplit(".", 1)[1].lower()
    if ext == "pdf":
        return _extract_text_pdf(file_bytes)
    if ext == "docx":
        return _extract_text_docx(file_bytes)
    raise ValueError(f"Unsupported file type: {ext}")


# ---------------------------------------------------------------------------
# AI question generation
# ---------------------------------------------------------------------------


def _generate_with_gemini(prompt: str) -> str:
    import google.generativeai as genai

    genai.configure(api_key=os.environ["GEMINI_API_KEY"])
    model = genai.GenerativeModel("gemini-1.5-flash")
    response = model.generate_content(prompt)
    return response.text


def _generate_with_openai(prompt: str) -> str:
    from openai import OpenAI

    client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[
            {
                "role": "system",
                "content": "You are an expert technical interviewer who crafts insightful and role-specific interview questions.",
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0.7,
    )
    return response.choices[0].message.content


def _generate_fallback(
    job_role: str,
    resume_text: str,
    num_technical: int,
    num_hr: int,
) -> str:
    """
    Template-based question generation used when no AI API key is configured.
    The questions are generic but still personalised using keywords extracted
    from the resume.
    """
    # Pull some keywords from the resume to personalise the questions
    words = re.findall(r"[A-Za-z]{4,}", resume_text)
    freq: dict[str, int] = {}
    skip = {
        "with", "that", "have", "this", "from", "they", "will", "your", "been",
        "more", "also", "into", "than", "then", "some", "when", "were", "what",
        "which", "there", "their", "about", "would", "could", "should",
    }
    for w in words:
        lw = w.lower()
        if lw not in skip:
            freq[lw] = freq.get(lw, 0) + 1
    top_keywords = sorted(freq, key=freq.get, reverse=True)[:5]  # type: ignore[arg-type]
    kw_str = ", ".join(top_keywords) if top_keywords else job_role.lower()

    technical_templates = [
        f"Can you walk us through your experience with {kw_str} and how you applied it in a past project?",
        f"What design patterns have you used while working as a {job_role}?",
        f"How do you approach debugging a complex issue in a production system?",
        f"Describe a challenging technical problem you solved recently and the approach you took.",
        f"How do you ensure code quality and maintainability in your projects?",
        f"Explain the difference between horizontal and vertical scaling and when you would use each.",
        f"How do you stay up to date with new technologies relevant to the {job_role} role?",
        f"What CI/CD tools have you used, and how have they improved your workflow?",
        f"Describe your experience with version control and collaborative development workflows.",
        f"How would you optimise a slow database query in a production application?",
    ]

    hr_templates = [
        "Tell me about yourself and your professional journey so far.",
        f"Why are you interested in the {job_role} position at our company?",
        "Describe a situation where you had to work under tight deadlines. How did you handle it?",
        "How do you handle disagreements with colleagues or managers?",
        "What are your greatest strengths and areas for improvement?",
        "Where do you see yourself professionally in the next five years?",
        "Tell me about a time you failed and what you learned from the experience.",
        "How do you prioritise tasks when you have multiple competing deadlines?",
        "Describe your ideal work environment and team culture.",
        "What motivates you to perform at your best?",
    ]

    tech_qs = "\n".join(
        f"{i + 1}. {q}" for i, q in enumerate(technical_templates[:num_technical])
    )
    hr_qs = "\n".join(
        f"{i + 1}. {q}" for i, q in enumerate(hr_templates[:num_hr])
    )

    return textwrap.dedent(f"""\
        **Technical Questions for {job_role}**

        {tech_qs}

        **HR / Behavioural Questions**

        {hr_qs}
    """)


def _build_prompt(
    job_role: str,
    resume_text: str,
    num_technical: int,
    num_hr: int,
) -> str:
    truncated = resume_text[:RESUME_PROMPT_MAX_CHARS]
    return textwrap.dedent(f"""\
        You are an expert technical interviewer.  Based on the resume excerpt below,
        generate {num_technical} technical interview questions and {num_hr} HR/behavioural
        interview questions tailored for the role of **{job_role}**.

        Format your response exactly like this:
        **Technical Questions**
        1. <question>
        2. <question>
        ...

        **HR / Behavioural Questions**
        1. <question>
        2. <question>
        ...

        Make the technical questions specific to the skills, tools, and experience
        mentioned in the resume.  Make the HR questions reflect the candidate's
        background and career goals where applicable.

        Resume:
        ---
        {truncated}
        ---
    """)


def generate_questions(
    job_role: str,
    resume_text: str,
    num_technical: int = 5,
    num_hr: int = 5,
) -> str:
    prompt = _build_prompt(job_role, resume_text, num_technical, num_hr)

    gemini_key = os.getenv("GEMINI_API_KEY", "")
    openai_key = os.getenv("OPENAI_API_KEY", "")

    if gemini_key and not gemini_key.startswith(_PLACEHOLDER_KEY_PREFIX):
        return _generate_with_gemini(prompt)
    if openai_key and not openai_key.startswith(_PLACEHOLDER_KEY_PREFIX):
        return _generate_with_openai(prompt)
    return _generate_fallback(job_role, resume_text, num_technical, num_hr)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/job-roles")
def job_roles():
    return jsonify({"roles": JOB_ROLES})


@app.post("/api/upload")
def upload_resume():
    if "resume" not in request.files:
        return jsonify({"error": "No file part in the request."}), 400

    file = request.files["resume"]
    if file.filename == "":
        return jsonify({"error": "No file selected."}), 400

    if not _allowed_file(file.filename):
        return jsonify({"error": "Only PDF and DOCX files are supported."}), 415

    file_bytes = file.read()
    if len(file_bytes) == 0:
        return jsonify({"error": "Uploaded file is empty."}), 400

    try:
        text = _extract_resume_text(file_bytes, file.filename)
    except Exception as exc:
        return jsonify({"error": f"Could not parse file: {exc}"}), 422

    if not text.strip():
        return jsonify({"error": "No readable text found in the uploaded file."}), 422

    # Return a preview (first 500 chars) plus the full text for question generation
    return jsonify(
        {
            "filename": file.filename,
            "preview": text[:500].strip(),
            "text": text,
        }
    )


@app.post("/api/generate")
def generate():
    data = request.get_json(force=True, silent=True) or {}

    job_role = (data.get("job_role") or "").strip()
    resume_text = (data.get("resume_text") or "").strip()

    if not job_role:
        return jsonify({"error": "job_role is required."}), 400
    if not resume_text:
        return jsonify({"error": "resume_text is required."}), 400

    try:
        num_technical = max(1, min(int(data.get("num_technical", 5)), 10))
        num_hr = max(1, min(int(data.get("num_hr", 5)), 10))
    except (TypeError, ValueError):
        return jsonify({"error": "num_technical and num_hr must be integers."}), 400

    try:
        result = generate_questions(job_role, resume_text, num_technical, num_hr)
    except Exception as exc:
        return jsonify({"error": f"Question generation failed: {exc}"}), 500

    return jsonify({"questions": result})


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    debug_mode = os.getenv("FLASK_ENV", "production") == "development"
    app.run(debug=debug_mode, port=5000)
