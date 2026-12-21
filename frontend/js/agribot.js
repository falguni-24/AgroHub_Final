(function () {
  const API_HOST = window.location.hostname || '127.0.0.1';
  const DEFAULT_API = (window.location.port === '5500' || window.location.port === '5501')
    ? `http://${API_HOST}:8000/api`
    : (API_HOST.endsWith('.vercel.app') && API_HOST !== 'agrohub2-backend.vercel.app')
      ? 'https://agrohub2-backend.vercel.app/api'
      : `${window.location.origin}/api`;
  const API_BASE = window.AGRO_API_BASE || DEFAULT_API;
  const SESSION_KEY = 'agrohub_chat_session';

  function tr(key, fallback) {
    if (window.AgroI18n && window.AgroI18n.t) return window.AgroI18n.t(key);
    return fallback || key;
  }

  function activeLang() {
    if (window.AgroI18n && window.AgroI18n.getLang) return window.AgroI18n.getLang();
    return localStorage.getItem('farmerAssistantLang') || 'en';
  }

  function getSessionId() {
    let id = sessionStorage.getItem(SESSION_KEY);
    if (!id) {
      id = 'sess_' + Math.random().toString(36).slice(2, 10);
      sessionStorage.setItem(SESSION_KEY, id);
    }
    return id;
  }

  function escapeHtml(text) {
    return String(text || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;');
  }

  function formatReply(text) {
    return escapeHtml(text)
      .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
      .replace(/\*(.+?)\*/g, '<em>$1</em>')
      .replace(/\n/g, '<br>');
  }

  function detectPageContext() {
    const districtEl = document.getElementById('districtSelect') || document.getElementById('district') || document.getElementById('cropDistrict');
    const cropEl = document.getElementById('cropSelect') || document.getElementById('crop') || document.getElementById('cropFilter');
    return {
      district: districtEl && districtEl.value ? districtEl.value : null,
      crop: cropEl && cropEl.value ? cropEl.value : null,
      language: activeLang(),
      session_id: getSessionId(),
    };
  }

  function syncBotLocale() {
    const launcher = document.getElementById('agribot-launcher');
    const title = document.getElementById('agribot-title');
    const sub = document.getElementById('agribot-sub');
    const welcome = document.getElementById('agribot-welcome');
    const input = document.getElementById('agribot-input');
    const sendBtn = document.getElementById('agribot-send-btn');
    const sugBox = document.getElementById('agribot-suggestions');

    if (launcher) launcher.textContent = tr('botLauncher', '🤖 AgriBot');
    if (title) title.textContent = tr('botTitle', '🤖 AgriBot Assistant');
    if (sub) sub.textContent = tr('botSub', 'Ask about crops, diseases, weather, prices & schemes');
    if (welcome) welcome.innerHTML = tr('botWelcome', 'Hello! I am <strong>AgriBot</strong>.');
    if (input) input.placeholder = tr('botInputPh', 'Ask an agriculture question...');
    if (sendBtn && !sendBtn.disabled) sendBtn.textContent = tr('botSend', 'Send');
    if (sugBox && !sugBox.dataset.custom) {
      sugBox.innerHTML = [
        tr('botChip1', 'Best crop for Pune?'),
        tr('botChip2', 'Tomato Late Blight treatment'),
        tr('botChip3', 'PM-KISAN & subsidies'),
      ]
        .map((s) => `<button type="button" class="agribot-chip">${escapeHtml(s)}</button>`)
        .join('');
    }
  }

  function initAgriBot() {
    if (document.getElementById('agribot-widget')) return;

    const style = document.createElement('style');
    style.textContent = `
      #agribot-launcher {
        position: fixed; right: 20px; bottom: 20px; z-index: 9998;
        display: inline-flex; align-items: center; gap: 8px;
        background: linear-gradient(135deg, #16a34a, #15803d); color: #fff;
        border: none; border-radius: 999px; padding: 13px 18px;
        font-weight: 700; font-size: 0.95rem; cursor: pointer;
        box-shadow: 0 12px 28px rgba(21, 128, 61, 0.35);
        font-family: inherit; transition: transform 0.18s ease;
      }
      #agribot-launcher:hover { transform: translateY(-2px); }
      #agribot-panel {
        display: none; position: fixed; right: 20px; bottom: 80px; z-index: 9999;
        width: min(380px, calc(100vw - 24px)); height: 500px; max-height: 76vh;
        background: #ffffff; color: #17202c; border-radius: 20px;
        border: 1px solid #d1fae5; box-shadow: 0 22px 55px rgba(15, 42, 28, 0.25);
        flex-direction: column; overflow: hidden; font-family: inherit;
      }
      #agribot-panel.open { display: flex; }
      .agribot-header {
        background: linear-gradient(135deg, #15803d, #16a34a); color: #fff;
        padding: 14px 16px; display: flex; align-items: center; justify-content: space-between;
      }
      .agribot-header h4 { margin: 0; font-size: 1rem; font-weight: 800; }
      .agribot-header small { display: block; opacity: 0.9; font-size: 0.78rem; }
      .agribot-close {
        background: rgba(255,255,255,0.18); border: none; color: #fff;
        width: 32px; height: 32px; border-radius: 50%; cursor: pointer; font-size: 18px;
      }
      .agribot-messages {
        flex: 1; padding: 14px; overflow-y: auto; background: #f8fffa;
        display: flex; flex-direction: column; gap: 10px;
      }
      .agribot-msg {
        max-width: 86%; padding: 10px 13px; border-radius: 14px;
        font-size: 0.88rem; line-height: 1.48; word-wrap: break-word;
      }
      .agribot-msg.bot {
        align-self: flex-start; background: #ffffff; color: #1c3829;
        border: 1px solid #dcfce7;
      }
      .agribot-msg.user {
        align-self: flex-end; background: #16a34a; color: #ffffff;
      }
      .agribot-msg.error {
        align-self: flex-start; background: #fef2f2; color: #991b1b;
        border: 1px solid #fecaca;
      }
      .agribot-suggestions {
        padding: 8px 12px; display: flex; gap: 6px; flex-wrap: wrap;
        background: #f0fdf4; border-top: 1px solid #dcfce7;
      }
      .agribot-chip {
        background: #fff; color: #166534; border: 1px solid #bbf7d0;
        border-radius: 999px; padding: 5px 10px; font-size: 0.76rem;
        font-weight: 600; cursor: pointer;
      }
      .agribot-chip:hover { background: #dcfce7; }
      .agribot-input-row {
        display: flex; gap: 8px; padding: 10px 12px; background: #fff;
        border-top: 1px solid #e2e8f0;
      }
      .agribot-input-row input {
        flex: 1; padding: 10px 12px; border: 1.5px solid #cbd5e1;
        border-radius: 999px; font-size: 0.88rem; outline: none; color: #17202c;
        background: #fff;
      }
      .agribot-input-row input:focus { border-color: #16a34a; }
      .agribot-send-btn {
        background: #16a34a; color: #fff; border: none; border-radius: 999px;
        padding: 0 16px; min-height: 40px; font-weight: 700; cursor: pointer; font-size: 0.86rem;
      }
      .agribot-send-btn:disabled { opacity: 0.6; cursor: wait; }
    `;
    document.head.appendChild(style);

    const wrap = document.createElement('div');
    wrap.id = 'agribot-widget';
    wrap.innerHTML = `
      <button type="button" id="agribot-launcher" aria-label="Open AgriBot Assistant"></button>
      <div id="agribot-panel" role="dialog" aria-label="AgriBot Chatbot">
        <div class="agribot-header">
          <div>
            <h4 id="agribot-title"></h4>
            <small id="agribot-sub"></small>
          </div>
          <button type="button" class="agribot-close" id="agribot-close-btn" aria-label="Close chat">&times;</button>
        </div>
        <div class="agribot-messages" id="agribot-messages">
          <div class="agribot-msg bot" id="agribot-welcome"></div>
        </div>
        <div class="agribot-suggestions" id="agribot-suggestions"></div>
        <form class="agribot-input-row" id="agribot-form">
          <input type="text" id="agribot-input" autocomplete="off" required />
          <button type="submit" class="agribot-send-btn" id="agribot-send-btn"></button>
        </form>
      </div>
    `;
    document.body.appendChild(wrap);
    syncBotLocale();

    const launcher = document.getElementById('agribot-launcher');
    const panel = document.getElementById('agribot-panel');
    const closeBtn = document.getElementById('agribot-close-btn');
    const form = document.getElementById('agribot-form');
    const input = document.getElementById('agribot-input');
    const suggestionsBox = document.getElementById('agribot-suggestions');

    launcher.addEventListener('click', () => {
      panel.classList.toggle('open');
      if (panel.classList.contains('open')) input.focus();
    });
    closeBtn.addEventListener('click', () => panel.classList.remove('open'));

    suggestionsBox.addEventListener('click', (e) => {
      if (e.target.classList.contains('agribot-chip')) {
        sendMessage(e.target.textContent);
      }
    });

    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const q = input.value.trim();
      if (!q) return;
      input.value = '';
      sendMessage(q);
    });
  }

  function appendMsg(content, cls, isHtml = false) {
    const box = document.getElementById('agribot-messages');
    const div = document.createElement('div');
    div.className = `agribot-msg ${cls}`;
    if (isHtml) div.innerHTML = content;
    else div.textContent = content;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
    return div;
  }

  async function sendMessage(text) {
    const panel = document.getElementById('agribot-panel');
    if (panel && !panel.classList.contains('open')) panel.classList.add('open');

    const sendBtn = document.getElementById('agribot-send-btn');
    const input = document.getElementById('agribot-input');
    appendMsg(text, 'user');

    const loadingEl = appendMsg(tr('botThinking', 'AgriBot is analyzing your question...'), 'bot');
    sendBtn.disabled = true;
    input.disabled = true;

    try {
      const headers = { 'Content-Type': 'application/json' };
      const token = localStorage.getItem('agrohub_token');
      if (token) headers['Authorization'] = `Bearer ${token}`;

      const ctx = detectPageContext();
      const res = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          message: text,
          district: ctx.district,
          crop: ctx.crop,
          language: ctx.language,
          session_id: ctx.session_id,
        }),
      });

      const bodyText = await res.text();
      let data = {};
      try { data = bodyText ? JSON.parse(bodyText) : {}; } catch { data = {}; }

      if (!res.ok) {
        throw new Error(data.detail || `Server error (${res.status})`);
      }

      loadingEl.innerHTML = formatReply(data.reply || 'No response generated.');
      if (Array.isArray(data.suggestions) && data.suggestions.length) {
        const sugBox = document.getElementById('agribot-suggestions');
        sugBox.dataset.custom = '1';
        sugBox.innerHTML = data.suggestions
          .slice(0, 3)
          .map((s) => `<button type="button" class="agribot-chip">${escapeHtml(s)}</button>`)
          .join('');
      }
    } catch (err) {
      loadingEl.className = 'agribot-msg error';
      loadingEl.textContent = `AgriBot could not reach the backend API (${err.message}). Make sure the FastAPI server is running on port 8000.`;
    } finally {
      sendBtn.disabled = false;
      sendBtn.textContent = tr('botSend', 'Send');
      input.disabled = false;
      input.focus();
    }
  }

  window.addEventListener('agro:langchange', () => {
    const sugBox = document.getElementById('agribot-suggestions');
    if (sugBox) delete sugBox.dataset.custom;
    syncBotLocale();
  });

  window.AgroBot = {
    ask(question) {
      initAgriBot();
      sendMessage(question);
    },
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initAgriBot);
  } else {
    initAgriBot();
  }
})();
