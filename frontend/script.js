const form = document.getElementById("chat-form");
const input = document.getElementById("user-input");
const messages = document.getElementById("messages");
const modeSelect = document.getElementById("mode");

form.addEventListener("submit", async (e) => {
    e.preventDefault();

    const question = input.value.trim();

    if (!question) return;

    // show user message
    messages.innerHTML += `
        <div>
            <strong>You:</strong> ${question}
        </div>
    `;

    input.value = "";

    try {
        const response = await fetch("http://127.0.0.1:8000/api/chat", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                question: question,
                mode: modeSelect.value
            })
        });

        const data = await response.json();

        console.log("API RESPONSE:", data);

        // show bot reply
        messages.innerHTML += `
            <div>
                <strong>Bot:</strong> ${data.answer}
            </div>
        `;

    } catch (error) {
        console.error(error);

        messages.innerHTML += `
            <div style="color:red;">
                <strong>Error:</strong> Could not connect to backend.
            </div>
        `;
    }

    messages.scrollTop = messages.scrollHeight;
});