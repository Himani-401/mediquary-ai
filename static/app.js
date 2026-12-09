const sessionId = localStorage.getItem("mediquary_session") || crypto.randomUUID();
localStorage.setItem("mediquary_session", sessionId);
const documentsEl = document.getElementById("documents");
const chatEl = document.getElementById("chat");
const questionEl = document.getElementById("question");
const noticeEl = document.getElementById("notice");
const fileInput = document.getElementById("fileInput");
let documents = [];

function notice(text, error=true) {
  noticeEl.textContent = text;
  noticeEl.style.color = error ? "#b04a55" : "#3b8d65";
  setTimeout(() => { if (noticeEl.textContent === text) noticeEl.textContent = ""; }, 5000);
}

function renderDocuments() {
  documentsEl.innerHTML = documents.map((d, i) =>
    `<div class="document"><span class="document-name" title="${d.filename}">${d.filename}</span><button data-index="${i}" title="Delete">×</button></div>`
  ).join("");
}

async function upload(file) {
  if (!file) return;
  notice("Uploading and processing PDF...", false);
  const form = new FormData();
  form.append("session_id", sessionId);
  form.append("file", file);
  try {
    const response = await fetch("/api/upload", { method:"POST", body:form });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Upload failed.");
    documents.push(data);
    renderDocuments();
    notice(`Uploaded ${data.filename}: ${data.page_count} pages, ${data.chunk_count} chunks`, false);
  } catch (error) {
    notice(error.message);
  }
}

async function sendQuestion(question) {
  if (!question.trim()) return;
  if (!documents.length) { notice("Upload at least one PDF first."); return; }
  chatEl.querySelector(".welcome")?.remove();
  chatEl.insertAdjacentHTML("beforeend", `<div class="message user">${escapeHtml(question)}</div><div class="message assistant progress">Analyzing document...</div>`);
  chatEl.scrollTop = chatEl.scrollHeight;
  try {
    const response = await fetch("/api/chat", {
      method:"POST",
      headers:{ "Content-Type":"application/json" },
      body:JSON.stringify({session_id:sessionId, document_ids:documents.map(d=>d.document_id), question})
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || "Question failed.");
    const progress = chatEl.querySelector(".progress");
    progress.classList.remove("progress");
    progress.innerHTML = `<div>${escapeHtml(data.answer).replace(/\n/g,"<br>")}</div>${renderCitations(data.citations)}`;
  } catch (error) {
    const progress = chatEl.querySelector(".progress");
    if (progress) progress.remove();
    notice(error.message);
  }
  chatEl.scrollTop = chatEl.scrollHeight;
}

function renderCitations(citations) {
  if (!citations?.length) return "";
  return `<div class="citations"><strong>Sources</strong>${citations.map(c =>
    `<div class="citation">${escapeHtml(c.filename)} — Page ${c.page}<br>${escapeHtml(c.excerpt)}</div>`
  ).join("")}</div>`;
}

function escapeHtml(value) {
  const div = document.createElement("div");
  div.textContent = value;
  return div.innerHTML;
}

document.getElementById("uploadOpen").addEventListener("click", () => fileInput.click());
fileInput.addEventListener("change", () => upload(fileInput.files[0]));
document.getElementById("chatForm").addEventListener("submit", (event) => {
  event.preventDefault();
  sendQuestion(questionEl.value);
  questionEl.value = "";
});
document.querySelectorAll(".suggestions button").forEach(button => {
  button.addEventListener("click", () => sendQuestion(button.textContent));
});
documentsEl.addEventListener("click", async (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  const doc = documents[Number(button.dataset.index)];
  const response = await fetch(`/api/documents/${doc.document_id}?session_id=${encodeURIComponent(sessionId)}`, {method:"DELETE"});
  if (response.ok) { documents.splice(Number(button.dataset.index),1); renderDocuments(); notice("Document deleted.", false); }
  else notice("Document could not be deleted.");
});
document.getElementById("clearSession").addEventListener("click", () => {
  documents = [];
  renderDocuments();
  chatEl.innerHTML = `<div class="welcome"><div class="welcome-icon">M</div><h2>How can I help you understand this report?</h2><p>Upload a PDF to begin.</p></div>`;
  notice("Conversation cleared.", false);
});
window.addEventListener("dragenter", () => document.getElementById("dropOverlay").style.display="grid");
document.getElementById("dropOverlay").addEventListener("dragleave", () => document.getElementById("dropOverlay").style.display="none");
document.getElementById("dropOverlay").addEventListener("dragover", event => event.preventEvent?.());
document.getElementById("dropOverlay").addEventListener("drop", event => {
  event.preventDefault();
  document.getElementById("dropOverlay").style.display="none";
  upload(event.dataTransfer.files[0]);
});
