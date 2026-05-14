/* OncoLens — chat.js */
'use strict';

const chatFab      = document.getElementById('chat-fab');
const chatWindow   = document.getElementById('chat-window');
const chatClose    = document.getElementById('chat-close');
const chatMessages = document.getElementById('chat-messages');
const chatInput    = document.getElementById('chat-input');
const chatSend     = document.getElementById('chat-send');

if (!chatFab) {
  // User not logged in — no chatbot
} else {
  chatFab.addEventListener('click', () => {
    chatWindow.classList.toggle('open');
    if (chatWindow.classList.contains('open')) chatInput.focus();
  });

  chatClose.addEventListener('click', () => chatWindow.classList.remove('open'));

  chatSend.addEventListener('click', sendMessage);
  chatInput.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); sendMessage(); }
  });

  async function sendMessage() {
    const text = chatInput.value.trim();
    if (!text) return;

    appendBubble(text, 'user');
    chatInput.value = '';
    chatSend.disabled = true;

    // Typing indicator
    const typingId = appendBubble('…', 'bot typing');

    try {
      const res  = await fetch('/chat', {
        method:  'POST',
        headers: { 'Content-Type': 'application/json' },
        body:    JSON.stringify({ message: text }),
      });
      const data = await res.json();
      document.getElementById(typingId).remove();
      appendBubble(data.reply, 'bot');
    } catch {
      document.getElementById(typingId).remove();
      appendBubble('Sorry, I couldn\'t reach the server. Please try again.', 'bot');
    } finally {
      chatSend.disabled = false;
      chatInput.focus();
    }
  }

  function appendBubble(text, cls) {
    const id = 'bubble-' + Date.now();
    const baseClass = cls.includes('bot') ? 'bot' : 'user';
    chatMessages.insertAdjacentHTML('beforeend', `
      <div class="chat-bubble ${baseClass}" id="${id}" style="${cls.includes('typing') ? 'opacity:0.6;' : ''}">${text}</div>
    `);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    return id;
  }
}
