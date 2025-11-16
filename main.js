const box = document.getElementById("chat-box");
async function loadHistory() {
    const res = await fetch("/history");
    const data = await res.json();
    data.forEach(msg => {
        const cls = msg.sender === "user" ? "user" : "bot";
        const sender = msg.sender === "user" ? "You" : "AI";
        appendMessage(sender, msg.text, cls);
    });
}

async function sendMessage() {
  const input = document.getElementById("user-input");
  const msg = input.value.trim();
  if (!msg) return;
  appendMessage("You", msg, "user");
  input.value = "";
  const res = await fetch("/send", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message: msg })
  });
  const data = await res.json();
  appendMessage("AI", data.reply, "bot");
}
systempromptTEXTAREA = document.getElementById('systemPrompt')
async function newChat() {
  const systemprompt = systempromptTEXTAREA.value;
  const res = await fetch("/newChat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ system_prompt: systemprompt })
  });
  box.innerHTML = ''
  loadHistory()
}

function appendMessage(sender, text, cls) {
  
  const div = document.createElement("div");
  div.className = "msg-line"; 
  div.innerHTML = `<div class="message ${cls}">
        <p>${sender}</p>
        <div class='message-box'>${text}</div>
      </div>`;
  box.appendChild(div);
  box.scrollTop = box.scrollHeight;
}

const bar = document.getElementById('right-bar');
const settingsButton = document.getElementById('settings');
let coolDown = 0
function openS() {
  bar.style.display = 'block'
  coolDown = Date.now() + 1000;
}
document.addEventListener('click', function(event) {
  if (bar && !bar.contains(event.target) && event.target !== bar) {
      if (!settingsButton.contains(event.target) && event.target !== settingsButton){
        bar.style.display = 'none'
      }
      }
});

// Load history on page load
window.onload = loadHistory;