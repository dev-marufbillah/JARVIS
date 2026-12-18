const title = document.getElementById("screen-title");
document.querySelectorAll(".nav-item").forEach(button => button.addEventListener("click", () => {
  document.querySelectorAll(".nav-item,.screen").forEach(el => el.classList.remove("active"));
  button.classList.add("active");
  document.getElementById(button.dataset.screen).classList.add("active");
  title.textContent = button.textContent;
}));

async function refreshStatus() {
  try {
    const response = await fetch("/api/status");
    const data = await response.json();
    document.getElementById("cpu").textContent = data.cpu + "%";
    document.getElementById("ram").textContent = data.ram + "%";
    document.getElementById("disk").textContent = data.disk + "%";
    document.getElementById("mic").textContent = data.microphone;
    document.getElementById("session-info").textContent = `${data.assistant} · ${data.provider} · ${data.model}`;
    document.getElementById("monitor-text").textContent = `CPU ${data.cpu}% · RAM ${data.ram}% · Disk ${data.disk}% · Microphone ${data.microphone}`;
  } catch (_) {
    document.getElementById("online-status").textContent = "Offline";
  }
}

document.querySelectorAll(".action,.danger").forEach(button => button.addEventListener("click", async () => {
  const response = await fetch("/api/action", {method:"POST",headers:{ "Content-Type":"application/json" },body:JSON.stringify({action:button.dataset.action})});
  const data = await response.json();
  alert(data.reply || data.error);
}));

const form = document.getElementById("chat-form");
const input = document.getElementById("chat-input");
const messages = document.getElementById("messages");
form.addEventListener("submit", async event => {
  event.preventDefault();
  const message = input.value.trim();
  if (!message) return;
  input.value = "";
  messages.insertAdjacentHTML("beforeend", `<div class="message user">${escapeHtml(message)}</div>`);
  const response = await fetch("/api/chat", {method:"POST",headers:{ "Content-Type":"application/json" },body:JSON.stringify({message})});
  const data = await response.json();
  messages.insertAdjacentHTML("beforeend", `<div class="message jarvis">${escapeHtml(data.reply || data.error)}</div>`);
  messages.scrollTop = messages.scrollHeight;
});

function escapeHtml(text) {
  const node = document.createElement("div");
  node.textContent = text;
  return node.innerHTML;
}

refreshStatus();
setInterval(refreshStatus, 5000);
