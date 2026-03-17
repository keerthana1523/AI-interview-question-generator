"""
Tests for the AI Interview Question Generator Flask application.
Run with:  pytest tests/test_app.py -v
"""

import io
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

# Ensure the project root is on the path when running from the repo root
sys.path.insert(0, str(Path(__file__).parent.parent))

from app import (
    app,
    _allowed_file,
    _extract_text_pdf,
    _extract_text_docx,
    generate_questions,
    _build_prompt,
    _generate_fallback,
    JOB_ROLES,
    RESUME_PROMPT_MAX_CHARS,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def client():
    app.config["TESTING"] = True
    app.config["WTF_CSRF_ENABLED"] = False
    with app.test_client() as c:
        yield c


# ---------------------------------------------------------------------------
# Unit tests – helper functions
# ---------------------------------------------------------------------------


class TestAllowedFile:
    def test_pdf_allowed(self):
        assert _allowed_file("resume.pdf") is True

    def test_docx_allowed(self):
        assert _allowed_file("resume.docx") is True

    def test_txt_not_allowed(self):
        assert _allowed_file("resume.txt") is False

    def test_no_extension(self):
        assert _allowed_file("resume") is False

    def test_case_insensitive(self):
        assert _allowed_file("Resume.PDF") is True
        assert _allowed_file("Resume.DOCX") is True


class TestExtractTextDocx:
    def _make_docx_bytes(self, paragraphs: list[str]) -> bytes:
        from docx import Document as _Doc

        doc = _Doc()
        for para in paragraphs:
            doc.add_paragraph(para)
        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()

    def test_extracts_text(self):
        content = ["Hello World", "This is a test resume."]
        docx_bytes = self._make_docx_bytes(content)
        text = _extract_text_docx(docx_bytes)
        assert "Hello World" in text
        assert "This is a test resume." in text

    def test_empty_paragraphs_ignored(self):
        content = ["Line 1", "", "Line 2"]
        docx_bytes = self._make_docx_bytes(content)
        text = _extract_text_docx(docx_bytes)
        assert "Line 1" in text
        assert "Line 2" in text


class TestBuildPrompt:
    def test_contains_job_role(self):
        prompt = _build_prompt("Data Scientist", "resume text", 5, 5)
        assert "Data Scientist" in prompt

    def test_contains_resume_excerpt(self):
        resume = "Python expert with 5 years experience"
        prompt = _build_prompt("Data Scientist", resume, 5, 5)
        assert "Python expert" in prompt

    def test_truncates_long_resume(self):
        long_resume = "x" * (RESUME_PROMPT_MAX_CHARS + 2000)
        prompt = _build_prompt("Data Scientist", long_resume, 5, 5)
        assert "x" * RESUME_PROMPT_MAX_CHARS in prompt
        assert "x" * (RESUME_PROMPT_MAX_CHARS + 1) not in prompt

    def test_contains_counts(self):
        prompt = _build_prompt("Engineer", "text", 7, 3)
        assert "7" in prompt
        assert "3" in prompt


class TestGenerateFallback:
    def test_returns_string(self):
        result = _generate_fallback("Software Engineer", "Python Java AWS", 5, 5)
        assert isinstance(result, str)
        assert len(result) > 50

    def test_contains_job_role(self):
        result = _generate_fallback("Data Scientist", "Python Machine Learning", 3, 3)
        assert "Data Scientist" in result

    def test_respects_technical_count(self):
        result = _generate_fallback("Backend Developer", "Java Spring Boot", 3, 2)
        # Count numbered items in "Technical" section
        import re
        lines = result.split("\n")
        tech_section = False
        tech_count = 0
        for line in lines:
            if "Technical" in line and ("**" in line or line.startswith("#")):
                tech_section = True
            elif "HR" in line and tech_section:
                tech_section = False
            elif tech_section and re.match(r"^\d+\.", line.strip()):
                tech_count += 1
        assert tech_count == 3

    def test_respects_hr_count(self):
        result = _generate_fallback("QA Engineer", "Selenium Pytest", 2, 4)
        import re
        lines = result.split("\n")
        hr_section = False
        hr_count = 0
        for line in lines:
            if "HR" in line:
                hr_section = True
            elif hr_section and re.match(r"^\d+\.", line.strip()):
                hr_count += 1
        assert hr_count == 4


class TestGenerateQuestions:
    def test_uses_fallback_without_api_keys(self):
        """With no real API keys set, generate_questions should call the fallback."""
        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "OPENAI_API_KEY": ""}, clear=False):
            result = generate_questions("Software Engineer", "Python developer", 3, 3)
        assert isinstance(result, str)
        assert len(result) > 0

    def test_uses_gemini_when_key_present(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "real_key_xyz"}, clear=False):
            with patch("app._generate_with_gemini", return_value="Gemini output") as mock_gemini:
                result = generate_questions("DevOps Engineer", "Docker Kubernetes", 2, 2)
        mock_gemini.assert_called_once()
        assert result == "Gemini output"

    def test_uses_openai_when_only_openai_key_present(self):
        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "", "OPENAI_API_KEY": "sk-real_key"},
            clear=False,
        ):
            with patch("app._generate_with_openai", return_value="OpenAI output") as mock_openai:
                result = generate_questions("Data Scientist", "TensorFlow", 2, 2)
        mock_openai.assert_called_once()
        assert result == "OpenAI output"


# ---------------------------------------------------------------------------
# Integration tests – Flask routes
# ---------------------------------------------------------------------------


class TestIndexRoute:
    def test_get_index(self, client):
        resp = client.get("/")
        assert resp.status_code == 200
        assert b"InterviewAI" in resp.data or b"Interview" in resp.data


class TestJobRolesRoute:
    def test_returns_list(self, client):
        resp = client.get("/api/job-roles")
        assert resp.status_code == 200
        data = json.loads(resp.data)
        assert "roles" in data
        assert isinstance(data["roles"], list)
        assert len(data["roles"]) > 0

    def test_roles_are_strings(self, client):
        resp = client.get("/api/job-roles")
        data = json.loads(resp.data)
        for role in data["roles"]:
            assert isinstance(role, str)

    def test_known_role_present(self, client):
        resp = client.get("/api/job-roles")
        data = json.loads(resp.data)
        assert "Software Engineer" in data["roles"]


class TestUploadRoute:
    def _make_docx_bytes(self, paragraphs: list[str]) -> bytes:
        from docx import Document as _Doc

        doc = _Doc()
        for para in paragraphs:
            doc.add_paragraph(para)
        buf = io.BytesIO()
        doc.save(buf)
        return buf.getvalue()

    def test_no_file_returns_400(self, client):
        resp = client.post("/api/upload")
        assert resp.status_code == 400

    def test_empty_filename_returns_400(self, client):
        data = {"resume": (io.BytesIO(b""), "")}
        resp = client.post("/api/upload", data=data, content_type="multipart/form-data")
        assert resp.status_code == 400

    def test_unsupported_extension_returns_415(self, client):
        data = {"resume": (io.BytesIO(b"hello"), "resume.txt")}
        resp = client.post("/api/upload", data=data, content_type="multipart/form-data")
        assert resp.status_code == 415

    def test_valid_docx_upload(self, client):
        docx_bytes = self._make_docx_bytes(["John Doe", "Python Developer", "5 years exp"])
        data = {"resume": (io.BytesIO(docx_bytes), "resume.docx")}
        resp = client.post("/api/upload", data=data, content_type="multipart/form-data")
        assert resp.status_code == 200
        result = json.loads(resp.data)
        assert "text" in result
        assert "preview" in result
        assert "John Doe" in result["text"]

    def test_empty_file_returns_400(self, client):
        data = {"resume": (io.BytesIO(b""), "resume.docx")}
        resp = client.post("/api/upload", data=data, content_type="multipart/form-data")
        assert resp.status_code == 400


class TestGenerateRoute:
    def test_missing_job_role_returns_400(self, client):
        resp = client.post(
            "/api/generate",
            json={"resume_text": "some text"},
        )
        assert resp.status_code == 400

    def test_missing_resume_text_returns_400(self, client):
        resp = client.post(
            "/api/generate",
            json={"job_role": "Software Engineer"},
        )
        assert resp.status_code == 400

    def test_valid_request_returns_questions(self, client):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "OPENAI_API_KEY": ""}, clear=False):
            resp = client.post(
                "/api/generate",
                json={
                    "job_role": "Software Engineer",
                    "resume_text": "Python developer with 3 years experience in Django and React.",
                    "num_technical": 3,
                    "num_hr": 2,
                },
            )
        assert resp.status_code == 200
        data = json.loads(resp.data)
        assert "questions" in data
        assert len(data["questions"]) > 0

    def test_invalid_counts_handled(self, client):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "OPENAI_API_KEY": ""}, clear=False):
            resp = client.post(
                "/api/generate",
                json={
                    "job_role": "Data Scientist",
                    "resume_text": "ML engineer",
                    "num_technical": "bad",
                    "num_hr": None,
                },
            )
        assert resp.status_code == 400

    def test_counts_clamped_to_max(self, client):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "", "OPENAI_API_KEY": ""}, clear=False):
            resp = client.post(
                "/api/generate",
                json={
                    "job_role": "Backend Developer",
                    "resume_text": "Java Spring Boot developer",
                    "num_technical": 100,
                    "num_hr": 100,
                },
            )
        assert resp.status_code == 200
