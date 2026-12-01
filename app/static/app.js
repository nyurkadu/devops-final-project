const form = document.getElementById("form");
const statusLine = document.getElementById("status");
const list = document.getElementById("messages");

// Read all messages from the backend and show them on the page.
async function loadMessages() {
  const response = await fetch("/api/messages");
  const messages = await response.json();
  list.innerHTML = "";
  for (const m of messages) {
    const li = document.createElement("li");
    li.textContent = m.name + ": " + m.text + " ";
    const time = document.createElement("small");
    time.textContent = "(" + m.created_at + ")";
    li.appendChild(time);
    list.appendChild(li);
  }
}

// Send the form to the backend without reloading the page.
form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const body = {
    name: document.getElementById("name").value,
    text: document.getElementById("text").value,
  };
  const response = await fetch("/api/messages", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (response.ok) {
    statusLine.textContent = "Saved!";
    document.getElementById("text").value = "";
    loadMessages();
  } else {
    statusLine.textContent = "Error: " + response.status;
  }
});

loadMessages();
