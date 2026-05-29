let currentMode = "rag";

// ── MODE SELECTION ─────────────────────────────────────
function setMode(mode, btn) {
    currentMode = mode;
    document.querySelectorAll(".mode-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
}

// ── QUICK SEND ─────────────────────────────────────────
function sendQuick(text) {
    document.getElementById("user-input").value = text;
    sendMessage();
}

// ── CLEAR CHAT ─────────────────────────────────────────
function clearChat() {
    const messages = document.getElementById("messages");
    messages.innerHTML = `
        <div class="message bot-message">
            <div class="avatar bot-avatar">🤖</div>
            <div class="bubble bot-bubble">
                <p>Chat cleared! Ask me anything about placement records from 2023–2025.</p>
                <div class="bubble-time">Just now</div>
            </div>
        </div>`;
}

// ── TIME HELPER ────────────────────────────────────────
function getTime() {
    return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

// ── FORMAT BOT ANSWER ──────────────────────────────────
function formatAnswer(text) {
    // Detect numbered list like "1. Company\n2. Company"
    const lines = text.split("\n").filter(l => l.trim());

    const isNumberedList = lines.filter(l => /^\d+\.\s/.test(l.trim())).length > 3;

    if (isNumberedList) {
        const intro = lines.filter(l => !/^\d+\.\s/.test(l.trim())).join("<br>");
        const items = lines
            .filter(l => /^\d+\.\s/.test(l.trim()))
            .map(l => `<div class="company-item">${l.trim()}</div>`)
            .join("");
        return `<p>${intro}</p><div class="company-list">${items}</div>`;
    }

    // Normal text — replace newlines with <br>
    return "<p>" + lines.join("</p><p>") + "</p>";
}

// ── MAIN SEND ──────────────────────────────────────────
async function sendMessage() {
    const input   = document.getElementById("user-input");
    const sendBtn = document.getElementById("send-btn");
    const messages = document.getElementById("messages");
    const typing  = document.getElementById("typing");

    const question = input.value.trim();
    if (!question) return;

    // Add user bubble
    messages.innerHTML += `
        <div class="message user-message">
            <div class="avatar user-avatar">U</div>
            <div class="bubble user-bubble">
                ${question}
                <div class="bubble-time">${getTime()}</div>
            </div>
        </div>`;

    input.value = "";
    input.disabled = true;
    sendBtn.disabled = true;
    typing.style.display = "flex";
    messages.scrollTop = messages.scrollHeight;

    try {
        const response = await fetch("http://127.0.0.1:8000/api/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ question, mode: currentMode })
        });

        const data = await response.json();
        const formatted = formatAnswer(data.answer || "No response received.");

        messages.innerHTML += `
            <div class="message bot-message">
                <div class="avatar bot-avatar">🤖</div>
                <div class="bubble bot-bubble">
                    ${formatted}
                    <div class="bubble-time">${getTime()} · ${currentMode === "rag" ? "RAG" : "Zero Shot"}</div>
                </div>
            </div>`;

    } catch (err) {
        messages.innerHTML += `
            <div class="message bot-message">
                <div class="avatar bot-avatar">🤖</div>
                <div class="bubble bot-bubble" style="border-color:#ef4444;">
                    <p>⚠️ Could not connect to backend. Make sure <code>app.py</code> is running.</p>
                    <div class="bubble-time">${getTime()}</div>
                </div>
            </div>`;
    }

    typing.style.display = "none";
    input.disabled = false;
    sendBtn.disabled = false;
    input.focus();
    messages.scrollTop = messages.scrollHeight;
}

// ── ENTER KEY ──────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("user-input").addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });
});