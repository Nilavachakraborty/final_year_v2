const messagesDiv = document.getElementById("messages");
const form = document.getElementById("chat-form");
const input = document.getElementById("user-input");

function addMessage(text, sender = "user") {
  const msg = document.createElement("div");
  msg.classList.add("message", sender);
  msg.textContent = text;
  messagesDiv.appendChild(msg);
  messagesDiv.scrollTop = messagesDiv.scrollHeight;
}

async function sendQuestion(question) {
  addMessage(question, "user");
  input.value = "";

  // Show typing indicator
  const loadingMsg = document.createElement("div");
  loadingMsg.classList.add("message", "bot", "loading");
  loadingMsg.textContent = "Thinking...";
  messagesDiv.appendChild(loadingMsg);
  messagesDiv.scrollTop = messagesDiv.scrollHeight;

  try {
    const res = await fetch("/api/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ question }),
    });

    const data = await res.json();
    loadingMsg.remove();

    addMessage(data.answer, "bot");

    // Optional: show small debug sources at bottom
    if (data.sources && data.sources.length > 0) {
      const srcText = data.sources
        .map(
          (s, idx) =>
            `${idx + 1}. ${s.year || ""} ${s.department || ""} - ${
              s.company || ""
            }`
        )
        .join("\n");

      const srcMsg = document.createElement("div");
      srcMsg.classList.add("message", "bot", "sources");
      srcMsg.textContent = "Sources:\n" + srcText;
      messagesDiv.appendChild(srcMsg);
      messagesDiv.scrollTop = messagesDiv.scrollHeight;
    }
  } catch (err) {
    console.error(err);
    loadingMsg.remove();
    addMessage("Error: Unable to contact the server.", "bot");
  }
}

form.addEventListener("submit", (e) => {
  e.preventDefault();
  const text = input.value.trim();
  if (!text) return;
  sendQuestion(text);
});
