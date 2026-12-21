(function () {
  const API_HOST = window.location.hostname || '127.0.0.1';
  const DEFAULT_API = (window.location.port === '5500' || window.location.port === '5501')
    ? `http://${API_HOST}:8000/api`
    : (API_HOST.endsWith('.vercel.app') && API_HOST !== 'agrohub2-backend.vercel.app')
      ? 'https://agrohub2-backend.vercel.app/api'
      : `${window.location.origin}/api`;
  const API_BASE = window.AGRO_API_BASE || DEFAULT_API;
  const TOKEN_KEY = 'agrohub_token';
  const USER_KEY = 'agrohub_user';

  function getAuthToken() {
    return localStorage.getItem(TOKEN_KEY);
  }

  function setAuthToken(token) {
    if (token) localStorage.setItem(TOKEN_KEY, token);
  }

  function clearAuthToken() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
  }

  function getStoredUser() {
    try {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function setStoredUser(user) {
    if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
  }

  async function getAuthHeader() {
    const headers = { 'Content-Type': 'application/json' };
    const token = getAuthToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
    return headers;
  }

  async function apiRequest(endpoint, method = 'GET', body = null) {
    let response;
    try {
      response = await fetch(`${API_BASE}${endpoint}`, {
        method,
        headers: await getAuthHeader(),
        body: body !== null ? JSON.stringify(body) : null,
      });
    } catch (networkErr) {
      throw new Error('Cannot connect to backend server at http://127.0.0.1:8000. Ensure the Python backend is running.');
    }

    const text = await response.text();
    let data = {};
    try {
      data = text ? JSON.parse(text) : {};
    } catch {
      data = { detail: text || `HTTP ${response.status}` };
    }

    if (!response.ok) {
      const detail = Array.isArray(data.detail)
        ? data.detail.map((d) => d.msg || d.detail || JSON.stringify(d)).join(', ')
        : (data.detail || data.message || `API Error (${response.status})`);
      throw new Error(detail);
    }

    return data;
  }

  async function registerUser({ email, username, full_name, password, preferred_district }) {
    const data = await apiRequest('/auth/register', 'POST', {
      email,
      username,
      full_name,
      password,
      preferred_district: preferred_district || null,
    });
    if (data.access_token) setAuthToken(data.access_token);
    if (data.user) setStoredUser(data.user);
    return data;
  }

  async function loginUser(email, password) {
    const data = await apiRequest('/auth/login', 'POST', { email, password });
    if (data.access_token) setAuthToken(data.access_token);
    if (data.user) setStoredUser(data.user);
    return data;
  }

  async function logoutUser() {
    try {
      await apiRequest('/auth/logout', 'POST');
    } catch {
      // Clear local session even if server is unreachable
    }
    clearAuthToken();
  }

  async function getCurrentUser() {
    const token = getAuthToken();
    if (!token) return null;
    try {
      const user = await apiRequest('/auth/me', 'GET');
      setStoredUser(user);
      return user;
    } catch (err) {
      if (err.message.toLowerCase().includes('token') || err.message.includes('401')) {
        clearAuthToken();
        return null;
      }
      return getStoredUser();
    }
  }

  function activeLanguage() {
    if (window.AgroI18n && window.AgroI18n.getLang) return window.AgroI18n.getLang();
    return localStorage.getItem('farmerAssistantLang') || 'en';
  }

  async function detectDisease(imageBase64, crop, district, language) {
    return apiRequest('/disease/detect-detailed', 'POST', {
      image_base64: imageBase64,
      crop: crop || null,
      district: district || null,
      language: language || activeLanguage(),
    });
  }

  async function predictProfit(crop, district, rainfall, temperature, area, marketPrice, language) {
    return apiRequest('/predict', 'POST', {
      crop,
      district,
      rainfall: Number(rainfall),
      temperature: Number(temperature),
      area: Number(area),
      market_price: Number(marketPrice),
      language: language || activeLanguage(),
    });
  }

  async function recommendCrop(district, rainfall, temperature, area, marketPrice, language) {
    return apiRequest('/crop_recommendation', 'POST', {
      district,
      rainfall: Number(rainfall),
      temperature: Number(temperature),
      area: Number(area),
      market_price: Number(marketPrice),
      language: language || activeLanguage(),
    });
  }

  async function getSoilHealth(district, language) {
    const lang = encodeURIComponent(language || activeLanguage());
    const dist = encodeURIComponent(district || 'Pune');
    return apiRequest(`/soil/${dist}?language=${lang}`, 'GET');
  }

  async function askAgriBot(message, context = {}) {
    return apiRequest('/chat', 'POST', {
      message,
      district: context.district || null,
      crop: context.crop || null,
      language: context.language || activeLanguage(),
      session_id: context.session_id || null,
    });
  }

  const AgroAPI = {
    API_BASE,
    getAuthToken,
    setAuthToken,
    clearAuthToken,
    getStoredUser,
    getAuthHeader,
    apiRequest,
    registerUser,
    loginUser,
    logoutUser,
    getCurrentUser,
    detectDisease,
    predictProfit,
    recommendCrop,
    getSoilHealth,
    askAgriBot,
  };

  window.AgroAPI = AgroAPI;
  window.API_BASE = API_BASE;
  window.getAuthHeader = getAuthHeader;
  window.getCurrentUser = getCurrentUser;
  window.login = loginUser;
  window.register = registerUser;
  window.logout = logoutUser;
  window.detectDisease = detectDisease;
  window.predictProfit = predictProfit;
  window.recommendCrop = recommendCrop;
  window.askAgriBot = askAgriBot;
})();
