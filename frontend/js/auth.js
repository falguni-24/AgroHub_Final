(function () {
  const TOKEN_KEY = 'agrohub_token';
  const USER_KEY = 'agrohub_user';
  const DISTRICT_KEY = 'agrohub_district';
  const API_HOST = window.location.hostname || '127.0.0.1';
  const DEFAULT_API = (window.location.port === '5500' || window.location.port === '5501')
    ? `http://${API_HOST}:8000/api`
    : (API_HOST.endsWith('.vercel.app') && API_HOST !== 'agrohub2-backend.vercel.app')
      ? 'https://agrohub2-backend.vercel.app/api'
      : `${window.location.origin}/api`;
  const API_BASE = window.AGRO_API_BASE || DEFAULT_API;

  const MAHARASHTRA_DISTRICTS = [
    'Pune',
    'Nashik',
    'Nagpur',
    'Kolhapur',
    'Sangli',
    'Satara',
    'Solapur',
    'Ahilyanagar',
    'Chhatrapati Sambhajinagar',
    'Jalgaon',
    'Amravati',
    'Wardha',
    'Yavatmal',
    'Latur',
    'Nanded',
    'Akola',
    'Buldhana',
    'Dhule',
    'Nandurbar',
    'Parbhani',
    'Dharashiv',
    'Ratnagiri',
    'Mumbai',
  ];

  let isRegisterMode = true;
  let isGateLocked = false;

  function tr(key, fallback) {
    if (window.AgroI18n && window.AgroI18n.t) return window.AgroI18n.t(key);
    return fallback || key;
  }

  function activeLang() {
    if (window.AgroI18n && window.AgroI18n.getLang) return window.AgroI18n.getLang();
    return localStorage.getItem('farmerAssistantLang') || 'en';
  }

  function getStoredUser() {
    try {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function hasSession() {
    return !!localStorage.getItem(TOKEN_KEY);
  }

  function escapeHtml(value) {
    return String(value || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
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

  function applyPreferredDistrict(district) {
    if (!district) return;
    localStorage.setItem(DISTRICT_KEY, district);
    ['districtSelect', 'district', 'cropDistrict'].forEach((id) => {
      const el = document.getElementById(id);
      if (!el) return;
      const match = [...el.options].find((o) => o.value.toLowerCase() === district.toLowerCase());
      if (match) el.value = match.value;
    });
  }

  function syncBodyLock() {
    document.body.classList.toggle('agro-auth-locked', isGateLocked);
    const modal = document.getElementById('agroAuthModal');
    const closeBtn = document.getElementById('agroAuthCloseBtn');
    if (modal) modal.classList.toggle('gate-locked', isGateLocked);
    if (closeBtn) closeBtn.style.display = isGateLocked ? 'none' : 'inline-flex';
  }

  function ensureAuthModal() {
    if (document.getElementById('agroAuthModal')) return;

    const style = document.createElement('style');
    style.id = 'agroAuthStyles';
    style.textContent = `
      body.agro-auth-locked {
        overflow: hidden !important;
      }
      .agro-auth-overlay {
        display: none; position: fixed; inset: 0; z-index: 10050;
        background: rgba(10, 32, 19, 0.72); backdrop-filter: blur(8px);
        -webkit-backdrop-filter: blur(8px);
        align-items: center; justify-content: center; padding: 16px;
        overflow-y: auto;
      }
      .agro-auth-overlay.gate-locked {
        background: linear-gradient(135deg, rgba(12, 42, 24, 0.88), rgba(20, 83, 45, 0.84));
        backdrop-filter: blur(12px);
        -webkit-backdrop-filter: blur(12px);
      }
      .agro-auth-overlay.open { display: flex; }
      .agro-auth-box {
        width: min(470px, 100%); max-height: calc(100vh - 32px); overflow-y: auto;
        background: #ffffff; color: #17202c;
        border: 1px solid #d1fae5; border-radius: 24px; padding: 24px 26px 22px;
        position: relative; box-shadow: 0 28px 70px rgba(0, 0, 0, 0.34);
        font-family: "DM Sans", "Poppins", system-ui, sans-serif;
        text-align: left;
      }
      .agro-auth-topbar {
        display: flex; align-items: center; justify-content: space-between; gap: 10px;
        margin-bottom: 14px; flex-wrap: wrap;
      }
      .agro-auth-badge {
        display: inline-flex; align-items: center; gap: 6px;
        background: #ecfdf5; color: #15803d; border: 1px solid #bbf7d0;
        border-radius: 999px; padding: 5px 12px; font-size: 0.78rem; font-weight: 800;
      }
      .agro-auth-top-controls {
        display: inline-flex; align-items: center; gap: 8px; margin-left: auto;
      }
      .agro-auth-lang {
        border: 1px solid #cbd5e1; background: #f8fafc; color: #1e293b;
        border-radius: 999px; padding: 5px 10px; font-size: 0.8rem; font-weight: 600;
        cursor: pointer; outline: none;
      }
      .agro-auth-close {
        display: inline-flex; align-items: center; justify-content: center;
        width: 32px; height: 32px; border: 1px solid #e2e8f0; border-radius: 50%;
        background: #f8fafc; font-size: 20px; line-height: 1; cursor: pointer; color: #475569;
      }
      .agro-auth-tabs {
        display: grid; grid-template-columns: 1fr 1fr; gap: 6px;
        background: #f1f5f9; padding: 4px; border-radius: 14px; margin-bottom: 16px;
      }
      .agro-auth-tab {
        border: none; border-radius: 10px; padding: 9px 12px;
        font-size: 0.88rem; font-weight: 700; cursor: pointer;
        background: transparent; color: #475569; transition: all 0.16s ease;
      }
      .agro-auth-tab.active {
        background: #ffffff; color: #14532d;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.08);
      }
      .agro-auth-title {
        font-size: 1.42rem; font-weight: 800; color: #14532d;
        margin: 0 0 4px; line-height: 1.25;
      }
      .agro-auth-sub {
        font-size: 0.9rem; color: #475569; margin: 0 0 16px; line-height: 1.45;
      }
      .agro-auth-field { margin-bottom: 11px; }
      .agro-auth-label {
        display: block; font-size: 0.82rem; font-weight: 700; color: #1e293b;
        margin-bottom: 5px;
      }
      .agro-auth-input, .agro-auth-select {
        width: 100%; padding: 11px 13px;
        border: 1.5px solid #cbd5e1; border-radius: 12px; font-size: 0.94rem;
        outline: none; box-sizing: border-box; background: #ffffff; color: #17202c;
        transition: border-color 0.15s ease, box-shadow 0.15s ease;
      }
      .agro-auth-input::placeholder { color: #94a3b8; }
      .agro-auth-input:focus, .agro-auth-select:focus {
        border-color: #16a34a; box-shadow: 0 0 0 3px rgba(22, 163, 74, 0.16);
      }
      .agro-pass-wrap { position: relative; display: flex; align-items: center; }
      .agro-pass-wrap .agro-auth-input { padding-right: 68px; }
      .agro-pass-toggle {
        position: absolute; right: 8px; top: 50%; transform: translateY(-50%);
        border: 1px solid #cbd5e1; background: #f8fafc; color: #334155;
        border-radius: 8px; padding: 4px 9px; font-size: 0.76rem; font-weight: 700;
        cursor: pointer;
      }
      .agro-auth-msg {
        display: none; padding: 10px 12px; border-radius: 11px;
        font-size: 0.86rem; font-weight: 600; margin-bottom: 12px; line-height: 1.4;
      }
      .agro-auth-msg.error { display: block; background: #fee2e2; color: #991b1b; border: 1px solid #fecaca; }
      .agro-auth-msg.success { display: block; background: #dcfce7; color: #166534; border: 1px solid #bbf7d0; }
      .agro-auth-submit {
        width: 100%; min-height: 46px; padding: 12px 16px; margin-top: 4px;
        border: none; border-radius: 999px;
        background: linear-gradient(135deg, #16a34a, #15803d); color: #ffffff;
        font-weight: 800; font-size: 0.96rem; cursor: pointer;
        box-shadow: 0 10px 24px rgba(22, 163, 74, 0.28);
        transition: transform 0.15s ease, opacity 0.15s ease;
      }
      .agro-auth-submit:hover:not(:disabled) { transform: translateY(-1px); }
      .agro-auth-submit:disabled { opacity: 0.65; cursor: wait; }
      .agro-auth-switch {
        margin-top: 14px; text-align: center; font-size: 0.88rem; color: #475569;
      }
      .agro-auth-switch a {
        color: #15803d; font-weight: 800; text-decoration: underline; cursor: pointer; margin-left: 4px;
      }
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
      @media (max-width: 520px) {
        .agro-auth-box { padding: 20px 18px 18px; border-radius: 20px; }
        .agro-auth-title { font-size: 1.24rem; }
      }
    `;
    document.head.appendChild(style);

    const districtOptions = MAHARASHTRA_DISTRICTS
      .map((d) => `<option value="${escapeHtml(d)}">${escapeHtml(d)}</option>`)
      .join('');

    const modal = document.createElement('div');
    modal.id = 'agroAuthModal';
    modal.className = 'agro-auth-overlay';
    modal.innerHTML = `
      <div class="agro-auth-box" role="dialog" aria-modal="true" aria-labelledby="agroAuthTitle">
        <div class="agro-auth-topbar">
          <span class="agro-auth-badge" id="agroAuthBadge">🌾 AgroHub — Farmer Registration</span>
          <div class="agro-auth-top-controls">
            <select id="agroAuthLangSelect" class="agro-auth-lang" aria-label="Select Language">
              <option value="en">English</option>
              <option value="mr">मराठी</option>
              <option value="hi">हिंदी</option>
            </select>
            <button type="button" class="agro-auth-close" id="agroAuthCloseBtn" aria-label="Close">&times;</button>
          </div>
        </div>

        <div class="agro-auth-tabs" role="tablist">
          <button type="button" class="agro-auth-tab active" id="agroTabReg" role="tab"></button>
          <button type="button" class="agro-auth-tab" id="agroTabLogin" role="tab"></button>
        </div>

        <h3 class="agro-auth-title" id="agroAuthTitle"></h3>
        <p class="agro-auth-sub" id="agroAuthSub"></p>
        <div id="agroAuthMsg" class="agro-auth-msg" role="alert"></div>

        <form id="agroAuthForm" novalidate>
          <div class="agro-auth-field" id="agroFieldFullName">
            <label class="agro-auth-label" for="agroAuthFullName" id="agroLblFullName"></label>
            <input type="text" id="agroAuthFullName" class="agro-auth-input" autocomplete="name" />
          </div>

          <div class="agro-auth-field" id="agroFieldUsername">
            <label class="agro-auth-label" for="agroAuthUsername" id="agroLblUsername"></label>
            <input type="text" id="agroAuthUsername" class="agro-auth-input" autocomplete="username" />
          </div>

          <div class="agro-auth-field">
            <label class="agro-auth-label" for="agroAuthEmail" id="agroLblEmail"></label>
            <input type="email" id="agroAuthEmail" class="agro-auth-input" autocomplete="email" required />
          </div>

          <div class="agro-auth-field" id="agroFieldDistrict">
            <label class="agro-auth-label" for="agroAuthDistrict" id="agroLblDistrict"></label>
            <select id="agroAuthDistrict" class="agro-auth-select">
              <option value="" id="agroDistrictPlaceholder"></option>
              ${districtOptions}
            </select>
          </div>

          <div class="agro-auth-field">
            <label class="agro-auth-label" for="agroAuthPassword" id="agroLblPassword"></label>
            <div class="agro-pass-wrap">
              <input type="password" id="agroAuthPassword" class="agro-auth-input" autocomplete="current-password" required />
              <button type="button" class="agro-pass-toggle" id="agroPassToggle"></button>
            </div>
          </div>

          <button type="submit" id="agroAuthSubmitBtn" class="agro-auth-submit"></button>
        </form>

        <div class="agro-auth-switch">
          <span id="agroAuthSwitchPrompt"></span>
          <a id="agroAuthToggleLink"></a>
        </div>
      </div>
    `;
    document.body.appendChild(modal);

    document.getElementById('agroAuthCloseBtn').addEventListener('click', () => closeLoginModal(false));
    modal.addEventListener('click', (e) => {
      if (e.target === modal && !isGateLocked) closeLoginModal(false);
    });
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && !isGateLocked) closeLoginModal(false);
    });

    document.getElementById('agroTabReg').addEventListener('click', () => setAuthMode(true));
    document.getElementById('agroTabLogin').addEventListener('click', () => setAuthMode(false));
    document.getElementById('agroAuthToggleLink').addEventListener('click', (e) => {
      e.preventDefault();
      setAuthMode(!isRegisterMode);
    });
    document.getElementById('agroAuthLangSelect').addEventListener('change', (e) => {
      if (window.AgroI18n && window.AgroI18n.setLang) {
        window.AgroI18n.setLang(e.target.value);
      }
    });
    document.getElementById('agroPassToggle').addEventListener('click', () => {
      const passInput = document.getElementById('agroAuthPassword');
      const showing = passInput.type === 'text';
      passInput.type = showing ? 'password' : 'text';
      document.getElementById('agroPassToggle').textContent = showing
        ? tr('authShowPass', 'Show')
        : tr('authHidePass', 'Hide');
    });
    document.getElementById('agroAuthForm').addEventListener('submit', handleModalSubmit);
  }

  function syncModalCopy() {
    if (!document.getElementById('agroAuthModal')) return;

    document.getElementById('agroAuthBadge').textContent = `🌾 ${tr('authGateBadge', 'AgroHub — Farmer Registration')}`;
    document.getElementById('agroTabReg').textContent = tr('authTabReg', 'Create Account');
    document.getElementById('agroTabLogin').textContent = tr('authTabLogin', 'Login');

    document.getElementById('agroTabReg').classList.toggle('active', isRegisterMode);
    document.getElementById('agroTabLogin').classList.toggle('active', !isRegisterMode);

    document.getElementById('agroLblFullName').textContent = tr('authLabelFullName', 'Full Name');
    document.getElementById('agroLblUsername').textContent = tr('authLabelUsername', 'Username');
    document.getElementById('agroLblEmail').textContent = tr('authLabelEmail', 'Email Address');
    document.getElementById('agroLblDistrict').textContent = tr('authLabelDistrict', 'District (Maharashtra)');
    document.getElementById('agroDistrictPlaceholder').textContent = tr('authDistrictOpt', 'Select your district (optional)');
    document.getElementById('agroLblPassword').textContent = tr('authLabelPassword', 'Password');

    document.getElementById('agroAuthTitle').textContent = isRegisterMode
      ? tr('authTitleReg', 'Create Farmer Account')
      : tr('authTitleLogin', 'Welcome Back');
    document.getElementById('agroAuthSub').textContent = isRegisterMode
      ? tr('authSubReg', 'Complete quick registration first to unlock AgroHub smart farming tools')
      : tr('authSubLogin', 'Sign in to access your AgroHub farming dashboard & tools');

    document.getElementById('agroAuthEmail').placeholder = tr('authEmailPh', 'farmer@example.com');
    document.getElementById('agroAuthUsername').placeholder = tr('authUsernamePh', 'e.g. farmer_raj');
    document.getElementById('agroAuthFullName').placeholder = tr('authFullNamePh', 'Enter your full name');
    document.getElementById('agroAuthPassword').placeholder = tr('authPasswordPh', 'Minimum 6 characters');

    const passInput = document.getElementById('agroAuthPassword');
    passInput.autocomplete = isRegisterMode ? 'new-password' : 'current-password';
    document.getElementById('agroPassToggle').textContent = passInput.type === 'text'
      ? tr('authHidePass', 'Hide')
      : tr('authShowPass', 'Show');

    document.getElementById('agroAuthSubmitBtn').textContent = isRegisterMode
      ? tr('authSubmitReg', 'Register & Enter Website →')
      : tr('authSubmitLogin', 'Login & Enter Website →');
    document.getElementById('agroAuthSwitchPrompt').textContent = isRegisterMode
      ? tr('authPromptReg', 'Already have an account?')
      : tr('authPromptLogin', "Don't have an account?");
    document.getElementById('agroAuthToggleLink').textContent = isRegisterMode
      ? tr('authLinkLogin', 'Login')
      : tr('authLinkReg', 'Create Account');

    const langSelect = document.getElementById('agroAuthLangSelect');
    const current = activeLang();
    if (langSelect && langSelect.value !== current) {
      langSelect.value = current;
    }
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
    document.getElementById('agroFieldFullName').style.display = isRegisterMode ? 'block' : 'none';
    document.getElementById('agroFieldUsername').style.display = isRegisterMode ? 'block' : 'none';
    document.getElementById('agroFieldDistrict').style.display = isRegisterMode ? 'block' : 'none';
    document.getElementById('agroAuthUsername').required = isRegisterMode;
    document.getElementById('agroAuthFullName').required = isRegisterMode;
    syncModalCopy();
    showAuthMsg('', '');
  }

  function openLoginModal(register = true, lockScreen = !hasSession()) {
    ensureAuthModal();
    isGateLocked = !!lockScreen;
    setAuthMode(register);
    syncBodyLock();
    document.getElementById('agroAuthModal').classList.add('open');
  }

  function openRegisterModal() {
    openLoginModal(true, !hasSession());
  }

  function openAuthGate(register = true) {
    openLoginModal(register, true);
  }

  function closeLoginModal(forceUnlock = false) {
    if (isGateLocked && !forceUnlock) return;
    if (forceUnlock) isGateLocked = false;
    syncBodyLock();
    const modal = document.getElementById('agroAuthModal');
    if (modal) modal.classList.remove('open', 'gate-locked');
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
    const preferredDistrict = document.getElementById('agroAuthDistrict').value.trim();
    const btn = document.getElementById('agroAuthSubmitBtn');

    if (isRegisterMode && !fullName) {
      showAuthMsg(tr('authErrFullName', 'Please enter your full name.'), 'error');
      document.getElementById('agroAuthFullName').focus();
      return;
    }
    if (isRegisterMode && username.length < 2) {
      showAuthMsg(tr('authErrUsername', 'Please choose a username (at least 2 characters).'), 'error');
      document.getElementById('agroAuthUsername').focus();
      return;
    }
    if (!email || !password) {
      showAuthMsg(tr('authErrMissing', 'Please enter both email and password.'), 'error');
      return;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      showAuthMsg(tr('authErrInvalidEmail', 'Please enter a valid email address.'), 'error');
      document.getElementById('agroAuthEmail').focus();
      return;
    }
    if (isRegisterMode && password.length < 6) {
      showAuthMsg(tr('authErrPassLen', 'Password must be at least 6 characters long.'), 'error');
      document.getElementById('agroAuthPassword').focus();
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
          preferred_district: preferredDistrict || null,
        });
      } else {
        data = await authFetch('/auth/login', 'POST', { email, password });
      }

      if (data.access_token) localStorage.setItem(TOKEN_KEY, data.access_token);
      if (data.user) {
        localStorage.setItem(USER_KEY, JSON.stringify(data.user));
        if (data.user.preferred_district) {
          applyPreferredDistrict(data.user.preferred_district);
        }
      }

      showAuthMsg(data.message || tr('authSuccess', 'Authentication successful! Entering AgroHub...'), 'success');
      renderUser(data.user);
      setTimeout(() => closeLoginModal(true), 650);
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
    const form = document.getElementById('agroAuthForm');
    if (form) form.reset();
    openAuthGate(true);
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
        userArea.innerHTML = `<button type="button" class="btn btn-primary" id="loginBtn" onclick="openRegisterModal()">${escapeHtml(tr('btnRegisterLogin', '📝 Register / Login'))}</button>`;
      }
    }
  }

  async function initAuth() {
    ensureAuthModal();
    syncModalCopy();
    const cached = getStoredUser();
    const token = localStorage.getItem(TOKEN_KEY);

    if (!token) {
      renderUser(null);
      openAuthGate(true);
      return;
    }

    renderUser(cached);
    if (cached && cached.preferred_district) {
      applyPreferredDistrict(cached.preferred_district);
    }

    try {
      const freshUser = await authFetch('/auth/me', 'GET');
      localStorage.setItem(USER_KEY, JSON.stringify(freshUser));
      renderUser(freshUser);
      if (freshUser && freshUser.preferred_district) {
        applyPreferredDistrict(freshUser.preferred_district);
      }
      closeLoginModal(true);
    } catch (err) {
      const msg = String(err && err.message ? err.message : '').toLowerCase();
      if (msg.includes('token') || msg.includes('401') || msg.includes('403') || msg.includes('inactive') || msg.includes('credentials')) {
        localStorage.removeItem(TOKEN_KEY);
        localStorage.removeItem(USER_KEY);
        renderUser(null);
        openAuthGate(true);
      }
    }
  }

  window.addEventListener('agro:langchange', () => {
    syncModalCopy();
    renderUser(getStoredUser());
  });

  window.openRegisterModal = openRegisterModal;
  window.openAuthGate = openAuthGate;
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
