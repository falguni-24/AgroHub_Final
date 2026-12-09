(function () {
  const TOKEN_KEY = 'agrohub_token';
  const USER_KEY = 'agrohub_user';
  const API_HOST = window.location.hostname || '127.0.0.1';
  const DEFAULT_API = window.location.port === '5500'
    ? `http://${API_HOST}:8000/api`
    : (API_HOST.endsWith('.vercel.app') && API_HOST !== 'agrohub2-backend.vercel.app')
      ? 'https://agrohub2-backend.vercel.app/api'
      : `${window.location.origin}/api`;
  const API_BASE = window.AGRO_API_BASE || DEFAULT_API;

  let isRegisterMode = false;

  function tr(key, fallback) {
    if (window.AgroI18n && window.AgroI18n.t) return window.AgroI18n.t(key);
    return fallback || key;
  }

  function getStoredUser() {
    try {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  async function authFetch(endpoint, method = 'GET', body = null) {
    if (window.AgroAPI && window.AgroAPI.apiRequest) {
      return window.AgroAPI.apiRequest(endpoint, method, body);
    }
    const headers = { 'Content-Type': 'application/json' };
    const token = localStorage.getItem(TOKEN_KEY);
    if (token) headers['Authorization'] = `Bearer ${token}`;

    const res = await fetch(`${API_BASE}${endpoint}`, {
      method,
      headers,
      body: body !== null ? JSON.stringify(body) : null,
    });
    const text = await res.text();
    let data = {};
    try { data = text ? JSON.parse(text) : {}; } catch { data = { detail: text }; }
    if (!res.ok) {
      throw new Error(data.detail || data.message || `Error ${res.status}`);
    }
    return data;
  }

  function ensureAuthModal() {
    if (document.getElementById('agroAuthModal')) return;

    const style = document.createElement('style');
    style.textContent = `
      .agro-auth-overlay {
        display: none; position: fixed; inset: 0; z-index: 10050;
        background: rgba(12, 28, 18, 0.58); backdrop-filter: blur(4px);
        align-items: center; justify-content: center; padding: 18px;
      }
      .agro-auth-overlay.open { display: flex; }
      .agro-auth-box {
        width: min(430px, 100%); background: #ffffff; color: #17202c;
        border-radius: 20px; padding: 26px; position: relative;
        box-shadow: 0 24px 60px rgba(0,0,0,0.25); font-family: inherit;
      }
      .agro-auth-close {
        position: absolute; top: 14px; right: 16px; border: none; background: none;
        font-size: 26px; line-height: 1; cursor: pointer; color: #64748b;
      }
      .agro-auth-title { font-size: 1.35rem; font-weight: 800; color: #14532d; margin: 0 0 6px; }
      .agro-auth-sub { font-size: 0.92rem; color: #52606d; margin: 0 0 16px; }
      .agro-auth-input {
        width: 100%; padding: 12px 14px; margin-bottom: 10px;
        border: 1.5px solid #cbd5e1; border-radius: 12px; font-size: 0.95rem;
        outline: none; box-sizing: border-box; background: #fff; color: #17202c;
      }
      .agro-auth-input:focus { border-color: #16a34a; box-shadow: 0 0 0 3px rgba(22,163,74,0.15); }
      .agro-auth-msg {
        display: none; padding: 10px 12px; border-radius: 10px;
        font-size: 0.88rem; font-weight: 600; margin-bottom: 12px;
      }
      .agro-auth-msg.error { display: block; background: #fee2e2; color: #991b1b; border: 1px solid #fecaca; }
      .agro-auth-msg.success { display: block; background: #dcfce7; color: #166534; border: 1px solid #bbf7d0; }
      .agro-auth-submit {
        width: 100%; min-height: 44px; padding: 12px 16px; border: none; border-radius: 999px;
        background: linear-gradient(135deg, #16a34a, #15803d); color: #fff;
        font-weight: 700; font-size: 0.96rem; cursor: pointer;
      }
      .agro-auth-submit:disabled { opacity: 0.65; cursor: wait; }
      .agro-auth-switch { margin-top: 14px; text-align: center; font-size: 0.9rem; color: #475569; }
      .agro-auth-switch a { color: #15803d; font-weight: 700; text-decoration: underline; cursor: pointer; }
      .agro-user-pill {
        display: inline-flex; align-items: center; gap: 8px; flex-wrap: wrap;
        background: rgba(22, 163, 74, 0.14); border: 1px solid rgba(22, 163, 74, 0.35);
        padding: 5px 10px; border-radius: 999px; font-size: 0.88rem; font-weight: 700;
        color: #14532d;
      }
      .agro-logout-btn {
        border: none; border-radius: 999px; padding: 6px 12px; cursor: pointer;
        background: #dc2626; color: #fff; font-weight: 700; font-size: 0.82rem;
      }
    `;
    document.head.appendChild(style);

    const modal = document.createElement('div');
    modal.id = 'agroAuthModal';
    modal.className = 'agro-auth-overlay';
    modal.innerHTML = `
      <div class="agro-auth-box" role="dialog" aria-modal="true" aria-labelledby="agroAuthTitle">
        <button type="button" class="agro-auth-close" id="agroAuthCloseBtn" aria-label="Close">&times;</button>
        <h3 class="agro-auth-title" id="agroAuthTitle"></h3>
        <p class="agro-auth-sub" id="agroAuthSub"></p>
        <div id="agroAuthMsg" class="agro-auth-msg"></div>
        <form id="agroAuthForm">
          <input type="email" id="agroAuthEmail" class="agro-auth-input" required />
          <input type="text" id="agroAuthUsername" class="agro-auth-input" style="display:none;" />
          <input type="text" id="agroAuthFullName" class="agro-auth-input" style="display:none;" />
          <input type="password" id="agroAuthPassword" class="agro-auth-input" required />
          <button type="submit" id="agroAuthSubmitBtn" class="agro-auth-submit"></button>
        </form>
        <div class="agro-auth-switch">
          <span id="agroAuthSwitchPrompt"></span>
          <a id="agroAuthToggleLink"></a>
        </div>
      </div>
    `;
    document.body.appendChild(modal);

    document.getElementById('agroAuthCloseBtn').addEventListener('click', closeLoginModal);
    modal.addEventListener('click', (e) => {
      if (e.target === modal) closeLoginModal();
    });
    document.getElementById('agroAuthToggleLink').addEventListener('click', (e) => {
      e.preventDefault();
      setAuthMode(!isRegisterMode);
    });
    document.getElementById('agroAuthForm').addEventListener('submit', handleModalSubmit);
  }

  function syncModalCopy() {
    if (!document.getElementById('agroAuthModal')) return;
    document.getElementById('agroAuthTitle').textContent = isRegisterMode
      ? tr('authTitleReg', 'Create Farmer Account')
      : tr('authTitleLogin', 'Welcome Back');
    document.getElementById('agroAuthSub').textContent = isRegisterMode
      ? tr('authSubReg', 'Register to save crop predictions, disease scans & AgriBot history')
      : tr('authSubLogin', 'Sign in to your Agro-Hub farming account');
    document.getElementById('agroAuthEmail').placeholder = tr('authEmailPh', 'Email address');
    document.getElementById('agroAuthUsername').placeholder = tr('authUsernamePh', 'Username (e.g. farmer_raj)');
    document.getElementById('agroAuthFullName').placeholder = tr('authFullNamePh', 'Full Name');
    document.getElementById('agroAuthPassword').placeholder = tr('authPasswordPh', 'Password (min 6 characters)');
    document.getElementById('agroAuthSubmitBtn').textContent = isRegisterMode
      ? tr('authSubmitReg', 'Create Account')
      : tr('authSubmitLogin', 'Login');
    document.getElementById('agroAuthSwitchPrompt').textContent = isRegisterMode
      ? tr('authPromptReg', 'Already have an account?')
      : tr('authPromptLogin', "Don't have an account?");
    document.getElementById('agroAuthToggleLink').textContent = isRegisterMode
      ? tr('authLinkLogin', 'Login')
      : tr('authLinkReg', 'Create Account');
  }

  function showAuthMsg(text, type) {
    const msgEl = document.getElementById('agroAuthMsg');
    if (!msgEl) return;
    if (!text) {
      msgEl.className = 'agro-auth-msg';
      msgEl.textContent = '';
      return;
    }
    msgEl.className = `agro-auth-msg ${type}`;
    msgEl.textContent = text;
  }

  function setAuthMode(register) {
    isRegisterMode = !!register;
    ensureAuthModal();
    document.getElementById('agroAuthUsername').style.display = isRegisterMode ? 'block' : 'none';
    document.getElementById('agroAuthFullName').style.display = isRegisterMode ? 'block' : 'none';
    document.getElementById('agroAuthUsername').required = isRegisterMode;
    syncModalCopy();
    showAuthMsg('', '');
  }

  function openLoginModal(register = false) {
    ensureAuthModal();
    setAuthMode(register);
    document.getElementById('agroAuthModal').classList.add('open');
  }

  function closeLoginModal() {
    const modal = document.getElementById('agroAuthModal');
    if (modal) modal.classList.remove('open');
    const legacy = document.getElementById('loginModal');
    if (legacy) {
      legacy.classList.remove('open');
      if (legacy.style) legacy.style.display = 'none';
    }
  }

  async function handleModalSubmit(e) {
    e.preventDefault();
    const email = document.getElementById('agroAuthEmail').value.trim();
    const password = document.getElementById('agroAuthPassword').value;
    const username = document.getElementById('agroAuthUsername').value.trim();
    const fullName = document.getElementById('agroAuthFullName').value.trim();
    const btn = document.getElementById('agroAuthSubmitBtn');

    if (!email || !password) {
      showAuthMsg(tr('authErrMissing', 'Please enter both email and password.'), 'error');
      return;
    }
    if (isRegisterMode && password.length < 6) {
      showAuthMsg(tr('authErrPassLen', 'Password must be at least 6 characters long.'), 'error');
      return;
    }
    if (isRegisterMode && !username) {
      showAuthMsg(tr('authErrUsername', 'Please choose a username.'), 'error');
      return;
    }

    btn.disabled = true;
    btn.textContent = isRegisterMode
      ? tr('authCreating', 'Creating account...')
      : tr('authLoggingIn', 'Logging in...');
    showAuthMsg('', '');

    try {
      let data;
      if (isRegisterMode) {
        data = await authFetch('/auth/register', 'POST', {
          email,
          username,
          full_name: fullName || username,
          password,
        });
      } else {
        data = await authFetch('/auth/login', 'POST', { email, password });
      }

      if (data.access_token) localStorage.setItem(TOKEN_KEY, data.access_token);
      if (data.user) localStorage.setItem(USER_KEY, JSON.stringify(data.user));

      showAuthMsg(data.message || tr('authSuccess', 'Authentication successful!'), 'success');
      renderUser(data.user);
      setTimeout(() => closeLoginModal(), 800);
    } catch (err) {
      showAuthMsg(err.message || 'Authentication failed.', 'error');
    } finally {
      btn.disabled = false;
      syncModalCopy();
    }
  }

  async function logout() {
    try {
      await authFetch('/auth/logout', 'POST');
    } catch {
      // ignore network error
    }
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    renderUser(null);
  }

  function renderUser(user) {
    const userArea = document.getElementById('userArea');
    if (userArea) {
      if (user) {
        const displayName = user.full_name || user.username || user.email;
        userArea.innerHTML = `
          <div class="agro-user-pill">
            <span>👤 ${escapeHtml(displayName)}</span>
            <button type="button" class="agro-logout-btn" onclick="logout()">${escapeHtml(tr('btnLogout', 'Logout'))}</button>
          </div>
        `;
      } else {
        userArea.innerHTML = `<button type="button" class="btn btn-primary" id="loginBtn" onclick="openLoginModal()">${escapeHtml(tr('btnLogin', '👤 Login'))}</button>`;
      }
    }
  }

  function escapeHtml(value) {
    return String(value || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  async function initAuth() {
    ensureAuthModal();
    syncModalCopy();
    const cached = getStoredUser();
    renderUser(cached);

    const token = localStorage.getItem(TOKEN_KEY);
    if (token) {
      try {
        const freshUser = await authFetch('/auth/me', 'GET');
        localStorage.setItem(USER_KEY, JSON.stringify(freshUser));
        renderUser(freshUser);
      } catch (err) {
        if (err.message.toLowerCase().includes('token') || err.message.includes('401')) {
          localStorage.removeItem(TOKEN_KEY);
          localStorage.removeItem(USER_KEY);
          renderUser(null);
        }
      }
    }
  }

  window.addEventListener('agro:langchange', () => {
    syncModalCopy();
    renderUser(getStoredUser());
  });

  window.openLoginModal = openLoginModal;
  window.openModal = openLoginModal;
  window.closeLoginModal = closeLoginModal;
  window.closeModal = closeLoginModal;
  window.logout = logout;
  window.getCurrentUser = async function () {
    const token = localStorage.getItem(TOKEN_KEY);
    if (!token) return null;
    try {
      return await authFetch('/auth/me', 'GET');
    } catch {
      return getStoredUser();
    }
  };
  window.getAuthHeader = async function () {
    const headers = { 'Content-Type': 'application/json' };
    const token = localStorage.getItem(TOKEN_KEY);
    if (token) headers['Authorization'] = `Bearer ${token}`;
    return headers;
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initAuth);
  } else {
    initAuth();
  }
})();
