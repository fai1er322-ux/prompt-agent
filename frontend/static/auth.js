// Весь auth через наш backend API. Никаких внешних ключей во фронте.

function getToken() {
  return localStorage.getItem('token');
}

function saveToken(token) {
  localStorage.setItem('token', token);
}

function clearToken() {
  localStorage.removeItem('token');
  localStorage.removeItem('user');
}

function saveUser(user) {
  localStorage.setItem('user', JSON.stringify(user));
}

function getUser() {
  try { return JSON.parse(localStorage.getItem('user')); } catch { return null; }
}

function apiHeaders(extra = {}) {
  const token = getToken();
  return {
    'Content-Type': 'application/json',
    ...(token ? { 'Authorization': `Bearer ${token}` } : {}),
    ...extra
  };
}

async function signIn(email, password) {
  const res = await fetch('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password })
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || 'Ошибка входа');
  }
  const data = await res.json();
  saveToken(data.token);
  saveUser(data.user);
  return data;
}

async function signUp(email, password) {
  const res = await fetch('/api/auth/signup', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password })
  });
  if (!res.ok) {
    const err = await res.json();
    throw new Error(err.detail || 'Ошибка регистрации');
  }
  const data = await res.json();
  if (data.token) {
    saveToken(data.token);
    saveUser(data.user);
  }
  return data;
}

async function signOut() {
  const token = getToken();
  if (token) {
    await fetch('/api/auth/logout', {
      method: 'POST',
      headers: apiHeaders()
    }).catch(() => {});
  }
  clearToken();
  window.location.href = '/';
}

async function checkAuth() {
  const token = getToken();
  if (!token) return null;
  const res = await fetch('/api/auth/me', { headers: apiHeaders() });
  if (!res.ok) { clearToken(); return null; }
  const data = await res.json();
  if (data.user) saveUser(data.user);
  return data.user;
}

async function updateNavAuth() {
  const user = getUser();
  const loginBtn = document.getElementById('nav-login');
  const logoutBtn = document.getElementById('nav-logout');
  const emailEl = document.getElementById('nav-user-email');

  if (user) {
    loginBtn?.classList.add('hidden');
    logoutBtn?.classList.remove('hidden');
    if (emailEl) {
      emailEl.textContent = user.email?.split('@')[0] || '';
      emailEl.classList.remove('hidden');
    }
  } else {
    loginBtn?.classList.remove('hidden');
    logoutBtn?.classList.add('hidden');
    emailEl?.classList.add('hidden');
  }
}

function toast(msg, type = 'success') {
  let container = document.querySelector('.toast-container');
  if (!container) {
    container = document.createElement('div');
    container.className = 'toast-container';
    document.body.appendChild(container);
  }
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), 3000);
}
