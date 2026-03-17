/* ── InterviewAI – frontend logic ── */

(function () {
  "use strict";

  /* DOM references */
  const dropZone       = document.getElementById("dropZone");
  const resumeInput    = document.getElementById("resumeInput");
  const dropZoneContent= document.getElementById("dropZoneContent");
  const fileInfo       = document.getElementById("fileInfo");
  const fileName       = document.getElementById("fileName");
  const removeFile     = document.getElementById("removeFile");
  const uploadProgress = document.getElementById("uploadProgress");
  const uploadFill     = document.getElementById("uploadFill");
  const resumePreview  = document.getElementById("resumePreview");
  const previewText    = document.getElementById("previewText");

  const jobRole        = document.getElementById("jobRole");
  const numTechnical   = document.getElementById("numTechnical");
  const numHR          = document.getElementById("numHR");
  const generateBtn    = document.getElementById("generateBtn");
  const btnText        = generateBtn.querySelector(".btn-text");
  const btnSpinner     = generateBtn.querySelector(".btn-spinner");
  const errorMsg       = document.getElementById("errorMsg");

  const outputPlaceholder  = document.getElementById("outputPlaceholder");
  const outputLoading      = document.getElementById("outputLoading");
  const questionsContainer = document.getElementById("questionsContainer");
  const questionsOutput    = document.getElementById("questionsOutput");
  const outputActions      = document.getElementById("outputActions");
  const copyBtn            = document.getElementById("copyBtn");
  const downloadBtn        = document.getElementById("downloadBtn");
  const regenerateBtn      = document.getElementById("regenerateBtn");

  /* State */
  let resumeText = "";
  let generatedRaw = "";

  /* ── Fetch job roles ── */
  fetch("/api/job-roles")
    .then((r) => r.json())
    .then(({ roles }) => {
      roles.forEach((role) => {
        const opt = document.createElement("option");
        opt.value = role;
        opt.textContent = role;
        jobRole.appendChild(opt);
      });
    })
    .catch(() => console.warn("Could not load job roles from API."));

  /* ── Validate readiness ── */
  function updateGenerateBtn() {
    generateBtn.disabled = !(resumeText && jobRole.value);
  }

  jobRole.addEventListener("change", updateGenerateBtn);

  /* ── Drop-zone interactions ── */
  dropZone.addEventListener("click", () => resumeInput.click());
  dropZone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") resumeInput.click();
  });

  dropZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropZone.classList.add("drag-over");
  });
  ["dragleave", "dragend"].forEach((ev) =>
    dropZone.addEventListener(ev, () => dropZone.classList.remove("drag-over"))
  );
  dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropZone.classList.remove("drag-over");
    const files = e.dataTransfer.files;
    if (files.length) handleFile(files[0]);
  });

  resumeInput.addEventListener("change", () => {
    if (resumeInput.files.length) handleFile(resumeInput.files[0]);
  });

  removeFile.addEventListener("click", resetUpload);

  /* ── File handling ── */
  function handleFile(file) {
    const allowed = ["application/pdf",
      "application/vnd.openxmlformats-officedocument.wordprocessingml.document"];
    const ext = file.name.split(".").pop().toLowerCase();
    if (!["pdf", "docx"].includes(ext)) {
      showError("Only PDF and DOCX files are supported.");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      showError("File is too large. Maximum allowed size is 5 MB.");
      return;
    }
    uploadResume(file);
  }

  function uploadResume(file) {
    clearError();
    showUploadProgress();

    const formData = new FormData();
    formData.append("resume", file);

    // Animate progress bar
    let prog = 10;
    uploadFill.style.width = prog + "%";
    const ticker = setInterval(() => {
      prog = Math.min(prog + 12, 85);
      uploadFill.style.width = prog + "%";
    }, 200);

    fetch("/api/upload", { method: "POST", body: formData })
      .then((r) => r.json())
      .then((data) => {
        clearInterval(ticker);
        uploadFill.style.width = "100%";
        setTimeout(() => uploadProgress.classList.add("hidden"), 400);

        if (data.error) {
          showError(data.error);
          resetUpload();
          return;
        }

        resumeText = data.text;
        fileName.textContent = data.filename;

        dropZoneContent.classList.add("hidden");
        fileInfo.classList.remove("hidden");
        previewText.textContent = data.preview + (data.text.length > 500 ? "…" : "");
        resumePreview.classList.remove("hidden");

        updateGenerateBtn();
      })
      .catch(() => {
        clearInterval(ticker);
        hideUploadProgress();
        showError("Upload failed. Please try again.");
      });
  }

  function showUploadProgress() {
    uploadFill.style.width = "0%";
    uploadProgress.classList.remove("hidden");
  }

  function hideUploadProgress() {
    uploadProgress.classList.add("hidden");
  }

  function resetUpload() {
    resumeText = "";
    resumeInput.value = "";
    dropZoneContent.classList.remove("hidden");
    fileInfo.classList.add("hidden");
    resumePreview.classList.add("hidden");
    uploadProgress.classList.add("hidden");
    uploadFill.style.width = "0%";
    updateGenerateBtn();
  }

  /* ── Counter buttons ── */
  document.querySelectorAll(".count-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = document.getElementById(btn.dataset.target);
      const dir = parseInt(btn.dataset.dir, 10);
      const min = parseInt(target.min, 10);
      const max = parseInt(target.max, 10);
      const current = parseInt(target.value, 10) || min;
      target.value = Math.max(min, Math.min(max, current + dir));
    });
  });

  /* ── Generate questions ── */
  generateBtn.addEventListener("click", doGenerate);
  regenerateBtn.addEventListener("click", doGenerate);

  function doGenerate() {
    if (!resumeText || !jobRole.value) return;
    clearError();
    setGenerating(true);
    showState("loading");

    const payload = {
      job_role:      jobRole.value,
      resume_text:   resumeText,
      num_technical: parseInt(numTechnical.value, 10) || 5,
      num_hr:        parseInt(numHR.value, 10) || 5,
    };

    fetch("/api/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    })
      .then((r) => r.json())
      .then((data) => {
        setGenerating(false);
        if (data.error) {
          showError(data.error);
          showState("placeholder");
          return;
        }
        generatedRaw = data.questions;
        renderQuestions(data.questions);
        showState("results");
        outputActions.classList.remove("hidden");
      })
      .catch(() => {
        setGenerating(false);
        showError("An unexpected error occurred. Please try again.");
        showState("placeholder");
      });
  }

  /* ── Render markdown-like output ── */
  function renderQuestions(text) {
    const lines = text.split("\n");
    let html = "";
    let inSection = false;

    lines.forEach((raw) => {
      const line = raw.trim();
      if (!line) return;

      // Section headings: **bold** or ## heading
      if (/^\*\*(.+)\*\*$/.test(line) || /^#{1,3}\s+(.+)/.test(line)) {
        const title = line.replace(/^\*\*|\*\*$/g, "").replace(/^#{1,3}\s+/, "");
        html += `<span class="q-section-title">${escHtml(title)}</span>`;
        inSection = true;
        return;
      }

      // Numbered items: "1. question" or "1) question"
      const numMatch = line.match(/^(\d+)[.)]\s+(.+)/);
      if (numMatch) {
        html += `<div class="q-item"><span class="q-num">${numMatch[1]}.</span><span>${escHtml(numMatch[2])}</span></div>`;
        return;
      }

      // Bold inside text – escape raw line first, then replace **…** markers
      const escapedLine = escHtml(line);
      const withBold = escapedLine.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
      html += `<p>${withBold}</p>`;
    });

    questionsOutput.innerHTML = html;
  }

  function escHtml(str) {
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  /* ── State management ── */
  function showState(state) {
    outputPlaceholder.classList.add("hidden");
    outputLoading.classList.add("hidden");
    questionsContainer.classList.add("hidden");

    if (state === "placeholder") outputPlaceholder.classList.remove("hidden");
    else if (state === "loading")  outputLoading.classList.remove("hidden");
    else if (state === "results")  questionsContainer.classList.remove("hidden");
  }

  function setGenerating(active) {
    generateBtn.disabled = active;
    btnText.classList.toggle("hidden", active);
    btnSpinner.classList.toggle("hidden", !active);
  }

  /* ── Error helpers ── */
  function showError(msg) {
    errorMsg.textContent = msg;
    errorMsg.classList.remove("hidden");
  }
  function clearError() {
    errorMsg.textContent = "";
    errorMsg.classList.add("hidden");
  }

  /* ── Copy to clipboard ── */
  copyBtn.addEventListener("click", () => {
    navigator.clipboard.writeText(generatedRaw).then(() => {
      const orig = copyBtn.innerHTML;
      copyBtn.innerHTML = "✓ Copied!";
      setTimeout(() => { copyBtn.innerHTML = orig; }, 2000);
    });
  });

  /* ── Download as text ── */
  downloadBtn.addEventListener("click", () => {
    const role = jobRole.value.replace(/\s+/g, "_");
    const blob = new Blob([generatedRaw], { type: "text/plain" });
    const url  = URL.createObjectURL(blob);
    const a    = document.createElement("a");
    a.href     = url;
    a.download = `interview_questions_${role}.txt`;
    a.click();
    URL.revokeObjectURL(url);
  });
})();
