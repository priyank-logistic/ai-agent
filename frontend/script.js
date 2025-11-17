// API Configuration
const API_BASE_URL = "http://localhost:8000";
const SESSION_ID = `session_${Date.now()}_${Math.random()
  .toString(36)
  .substr(2, 9)}`;

// DOM Elements
const chatMessages = document.getElementById("chatMessages");
const messageInput = document.getElementById("messageInput");
const sendButton = document.getElementById("sendButton");

// Initialize
document.addEventListener("DOMContentLoaded", () => {
  messageInput.focus();
});

// Send message on button click
sendButton.addEventListener("click", sendMessage);

// Send message on Enter key
messageInput.addEventListener("keypress", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});

// Auto-resize input (optional)
messageInput.addEventListener("input", () => {
  messageInput.style.height = "auto";
  messageInput.style.height = messageInput.scrollHeight + "px";
});

// Send message function
async function sendMessage() {
  const text = messageInput.value.trim();
  if (!text) return;

  // Add user message to chat
  addMessage(text, "user");

  // Clear input
  messageInput.value = "";
  messageInput.style.height = "auto";

  // Disable send button
  sendButton.disabled = true;

  // Show typing indicator
  const typingId = showTypingIndicator();

  try {
    const response = await fetch(`${API_BASE_URL}/api/appointment`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        message: text,
        session_id: SESSION_ID,
      }),
    });

    const data = await response.json();

    // Remove typing indicator
    removeTypingIndicator(typingId);

    // Handle different response statuses
    let message = data.message || "Sorry, I didn't understand that.";

    // If conflict, show suggested times
    if (data.status === "conflict" && data.suggested_times) {
      message += "\n\nSuggested times:";
      data.suggested_times.forEach((time) => {
        message += `\n• ${time}`;
      });
    }

    // Add status indicator
    if (data.status === "booked") {
      message = `✅ ${message}`;
    } else if (data.status === "rescheduled") {
      message = `🔄 ${message}`;
    } else if (data.status === "canceled") {
      message = `❌ ${message}`;
    } else if (data.status === "conflict") {
      message = `⚠️ ${message}`;
    }

    // Add bot response
    addMessage(message, "bot");

    // Scroll to bottom
    scrollToBottom();
  } catch (error) {
    removeTypingIndicator(typingId);
    addMessage(
      `❌ Error: ${error.message}\n\nMake sure the backend server is running on ${API_BASE_URL}`,
      "bot"
    );
    scrollToBottom();
  } finally {
    sendButton.disabled = false;
    messageInput.focus();
  }
}

// Add message to chat
function addMessage(text, type) {
  const messageDiv = document.createElement("div");
  messageDiv.className = `message ${type}-message`;

  const contentDiv = document.createElement("div");
  contentDiv.className = "message-content";

  // Format message (support line breaks)
  const formattedText = text
    .split("\n")
    .map((line) => {
      if (line.trim() === "") return "<br>";
      return `<p>${escapeHtml(line)}</p>`;
    })
    .join("");

  contentDiv.innerHTML = formattedText;

  const timeDiv = document.createElement("div");
  timeDiv.className = "message-time";
  timeDiv.textContent = getCurrentTime();

  messageDiv.appendChild(contentDiv);
  messageDiv.appendChild(timeDiv);

  chatMessages.appendChild(messageDiv);
  scrollToBottom();
}

// Show typing indicator
function showTypingIndicator() {
  const typingDiv = document.createElement("div");
  typingDiv.className = "message bot-message typing-indicator";
  typingDiv.id = `typing-${Date.now()}`;

  typingDiv.innerHTML = `
    <div class="message-content">
      <div class="typing-indicator">
        <span></span>
        <span></span>
        <span></span>
      </div>
    </div>
  `;

  chatMessages.appendChild(typingDiv);
  scrollToBottom();
  return typingDiv.id;
}

// Remove typing indicator
function removeTypingIndicator(id) {
  const typing = document.getElementById(id);
  if (typing) {
    typing.remove();
  }
}

// Get current time
function getCurrentTime() {
  const now = new Date();
  return now.toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  });
}

// Scroll to bottom
function scrollToBottom() {
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

// Escape HTML
function escapeHtml(text) {
  const div = document.createElement("div");
  div.textContent = text;
  return div.innerHTML;
}
