async function sendMessage() {
    const userMessage = document.getElementById("message").value;

    const response = await fetch("http://localhost:5000/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            message: userMessage,
            session_id: "user123",
            history: []
        })
    });

    const data = await response.json();
    document.getElementById("chatbox").innerHTML += "<p><b>You:</b> " + userMessage + "</p>";
    document.getElementById("chatbox").innerHTML += "<p><b>Bot:</b> " + data.response + "</p>";
}
