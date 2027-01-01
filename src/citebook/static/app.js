const messages = document.getElementById("messages");
const sourcesEl = document.getElementById("sources");
const form = document.getElementById("ask-form");
const questionEl = document.getElementById("question");
const healthEl = document.getElementById("health");

function addMessage(text, cls) {
  const div = document.createElement("div");
  div.className = `msg ${cls}`;
  div.textContent = text;
  messages.appendChild(div);
  messages.scrollTop = messages.scrollHeight;
  return div;
}

function renderSources(citations) {
  sourcesEl.innerHTML = "";
  if (!citations || !citations.length) {
    sourcesEl.innerHTML = "<p class='hint'>No sources returned.</p>";
    return;
  }
  for (const c of citations) {
    const el = document.createElement("div");
    el.className = "source";
    const stale = c.stale ? "<div class='stale'>This source may be outdated.</div>" : "";
    el.innerHTML = `
      <strong>${escapeHtml(c.title)}</strong>
      <div>Section: ${escapeHtml(c.section || "n/a")} · Page ${escapeHtml(String(c.page))}</div>
      <div><a href="${escapeHtml(c.url)}" target="_blank" rel="noopener">Open official source</a></div>
      ${stale}
      <p>${escapeHtml(c.excerpt || "")}</p>
    `;
    sourcesEl.appendChild(el);
  }
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

async function refreshHealth() {
  try {
    const res = await fetch("/health");
    const data = await res.json();
    healthEl.textContent = `${data.status} · ${data.documents} docs · ${data.chunks} chunks · ${data.llm_backend}`;
  } catch {
    healthEl.textContent = "health check failed";
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = questionEl.value.trim();
  if (!question) return;
  addMessage(question, "user");
  questionEl.value = "";
  const bot = addMessage("", "bot");
  sourcesEl.innerHTML = "<p class='hint'>Retrieving…</p>";

  const res = await fetch("/ask", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, stream: true }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    bot.textContent = err.detail || "Request failed";
    return;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop();
    for (const part of parts) {
      const line = part.replace(/^data: /, "");
      if (!line) continue;
      const payload = JSON.parse(line);
      if (payload.event === "citations") renderSources(payload.citations);
      if (payload.event === "token") bot.textContent += payload.text;
      if (payload.event === "replace") bot.textContent = payload.text;
    }
  }
});

refreshHealth();
