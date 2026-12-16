(() => {
  'use strict';

  const tg = window.Telegram && window.Telegram.WebApp;
  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => (
    { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const money = (n) => Number(n || 0).toLocaleString('ru-RU');

  const STATUS = {
    booked: 'Band qilingan', arrived: 'Keldi', in_progress: 'Kesilmoqda',
    done: 'Tugadi', no_show: 'Kelmadi', cancelled: 'Bekor qilingan',
  };
  const ACTIONS = {
    booked: [['arrived', 'Keldi'], ['in_progress', 'Boshladi'], ['no_show', 'Kelmadi'], ['cancelled', 'Bekor']],
    arrived: [['in_progress', 'Boshladi'], ['no_show', 'Kelmadi']],
    in_progress: [['done', 'Tugadi']],
  };

  const state = { auth: null, me: null, shop: null, barbers: [], services: [], time: null, lastId: null, screen: 'confirm' };

  // ---------- yordamchilar ----------
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* ignore */ } },
    del(k) { try { localStorage.removeItem(k); } catch (e) { /* ignore */ } },
  };

  let toastTimer = null;
  function toast(msg) {
    const el = $('#toast');
    el.textContent = msg;
    el.classList.remove('hidden');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add('hidden'), 3500);
  }

  async function api(path, opts = {}) {
    const headers = { 'Content-Type': 'application/json' };
    if (state.auth) headers.Authorization = state.auth;
    const res = await fetch('/api' + path, {
      method: opts.method || 'GET',
      headers,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    });
    if (!res.ok) {
      let msg = 'Xatolik yuz berdi';
      try {
        const j = await res.json();
        if (typeof j.detail === 'string') msg = j.detail;
        else if (Array.isArray(j.detail) && j.detail[0]) msg = String(j.detail[0].msg || msg).replace(/^Value error, /, '');
      } catch (e) { /* ignore */ }
      const err = new Error(msg);
      err.status = res.status;
      throw err;
    }
    return res.status === 204 ? null : res.json();
  }

  function handleErr(e) {
    if (e && e.status === 401 && state.auth && state.auth.startsWith('web ')) {
      store.del('token');
      state.auth = null;
      showLogin();
      return;
    }
    toast((e && e.message) || 'Xatolik yuz berdi');
  }

  const addDays = (iso, n) => {
    const [y, m, d] = iso.split('-').map(Number);
    return new Date(Date.UTC(y, m - 1, d + n)).toISOString().slice(0, 10);
  };

  async function guarded(fn) {
    try { return await fn(); } catch (e) { handleErr(e); return undefined; }
  }

  // ---------- ekranlar ----------
  const loaders = {
    confirm: loadSummary,
    'my-bookings': loadMyBookings,
    barber: loadBarberQueue,
    walkin: prepWalkin,
    owner: loadOwner,
    schedule: loadSchedule,
    'qr-card': renderQR,
  };

  function showScreen(name) {
    state.screen = name;
    $$('.screen').forEach((s) => s.classList.toggle('active', s.id === 'screen-' + name));
    $$('.tab').forEach((b) => b.classList.toggle('active', b.dataset.screen === name));
    if (loaders[name]) guarded(loaders[name]);
  }

  function configureTabs(allowed) {
    $$('.tab').forEach((b) => b.classList.toggle('hidden', !allowed.includes(b.dataset.screen)));
  }

  function showLogin() {
    configureTabs(['web-login']);
    $('#sessionBadge').textContent = 'Mehmon';
    const link = $('#openTelegramLink');
    if (state.shop && state.shop.telegram_url) {
      link.href = state.shop.telegram_url;
      link.classList.remove('hidden');
    }
    showScreen('web-login');
  }

  // ---------- katalog (ustalar, xizmatlar) ----------
  function fillSelect(sel, items, label, keepValue, anyOption) {
    const prev = keepValue ? sel.value : '';
    const opts = items.map((i) => `<option value="${i.id}">${esc(label(i))}</option>`);
    sel.innerHTML = (anyOption ? '<option value="">Istalgan usta</option>' : '') + opts.join('');
    if (prev && Array.from(sel.options).some((o) => o.value === prev)) sel.value = prev;
  }

  async function loadCatalog() {
    state.barbers = await api('/barbers');
    state.services = await api('/services');
    const bl = (b) => b.role ? `${b.name} · ${b.role}` : b.name;
    const sl = (s) => `${s.name} · ${s.duration_min} daq · ${money(s.price_uzs)} so'm`;
    fillSelect($('#bookBarberSelect'), state.barbers, bl, true, true);
    fillSelect($('#bookServiceSelect'), state.services, sl, true, false);
    fillSelect($('#walkinBarberSelect'), state.barbers, bl, true, false);
    fillSelect($('#walkinServiceSelect'), state.services, sl, true, false);
    const bsel = $('#bookBarberSelect');
    if (!bsel.value && state.barbers.length) bsel.value = String(state.barbers[0].id);
  }

  // ---------- 1. bron ----------
  async function loadSummary() {
    const s = await api('/queue/summary');
    let html = `Bugun navbatda: <b>${s.in_queue}</b> kishi`;
    if (s.next_free_time) {
      html += ` · Eng yaqin bo‘sh vaqt: <b>${esc(s.next_free_time)}</b> (~${s.next_free_in_min} daqiqadan keyin)`;
    } else {
      html += ' · Bugunga bo‘sh vaqt qolmadi';
    }
    $('#queueSummary').innerHTML = html;
  }

  async function loadSlots() {
    state.time = null;
    const box = $('#bookTimeChips');
    const b = $('#bookBarberSelect').value;
    const s = $('#bookServiceSelect').value;
    const d = $('#bookDateInput').value;
    if (!b || !s || !d) {
      box.innerHTML = '<div class="chips-empty">Vaqt tanlash uchun usta, xizmat va sanani tanlang</div>';
      return;
    }
    try {
      const r = await api(`/slots?barber_id=${encodeURIComponent(b)}&service_id=${encodeURIComponent(s)}&day=${encodeURIComponent(d)}`);
      box.innerHTML = r.slots.length
        ? r.slots.map((t) => `<button type="button" class="chip" data-time="${esc(t)}">${esc(t)}</button>`).join('')
        : '<div class="chips-empty">Bu kunga bo‘sh vaqt yo‘q</div>';
    } catch (e) { handleErr(e); }
  }

  function showConfirmed(b) {
    state.lastId = b.id;
    $('#confClient').textContent = b.client_name;
    let html = `${esc(b.service_name)} · ${esc(b.barber_name)}<br>${esc(b.day)} · ${esc(b.time)}–${esc(b.end_time)} · ${money(b.price_uzs)} so'm`;
    if (b.position) html += `<br><span class="big-pos">${b.position}</span> -o‘rin · taxminan ${b.wait_min} daqiqa`;
    $('#confDetails').innerHTML = html;
    $('#lastConfirmedCard').classList.remove('hidden');
  }

  function formValues(f) {
    const v = (n) => f.elements[n].value;
    return { name: v('client_name').trim(), phone: v('client_phone').trim(), barber: v('barber_id'), service: v('service_id'), day: v('day') };
  }

  function lockForm(f, locked) { f.querySelectorAll('button').forEach((b) => { b.disabled = locked; }); }

  async function submitBooking(ev) {
    ev.preventDefault();
    const f = ev.currentTarget;
    const v = formValues(f);
    if (!v.barber) { toast('Usta tanlang'); return; }
    if (!state.time) { toast('Vaqtni tanlang'); return; }
    lockForm(f, true);
    try {
      const b = await api('/bookings', { method: 'POST', body: {
        barber_id: Number(v.barber), service_id: Number(v.service), day: v.day, at: state.time,
        client_name: v.name, client_phone: v.phone } });
      showConfirmed(b);
      toast('Navbat qabul qilindi');
    } catch (e) { handleErr(e); }
    lockForm(f, false);
    loadSlots();
    guarded(loadSummary);
  }

  async function joinQueue() {
    const f = $('#bookingForm');
    if (!f.reportValidity()) return;
    const v = formValues(f);
    lockForm(f, true);
    try {
      const b = await api('/queue/join', { method: 'POST', body: {
        service_id: Number(v.service), barber_id: v.barber ? Number(v.barber) : null,
        client_name: v.name, client_phone: v.phone } });
      showConfirmed(b);
      toast('Siz navbatdasiz');
    } catch (e) { handleErr(e); }
    lockForm(f, false);
    loadSlots();
    guarded(loadSummary);
  }

  async function cancelBooking(id) {
    try {
      await api(`/bookings/${id}/cancel`, { method: 'POST' });
      toast('Navbat bekor qilindi');
      if (id === state.lastId) $('#lastConfirmedCard').classList.add('hidden');
      if (state.screen === 'my-bookings') await loadMyBookings();
      loadSlots();
    } catch (e) { handleErr(e); }
  }

  // ---------- 2. mening navbatlarim ----------
  async function loadMyBookings() {
    const items = await api('/my/bookings');
    $('#myBookingsList').innerHTML = items.length ? items.map((b) => `
      <div class="item-box">
        <div class="item-main">
          <div class="item-title">${esc(b.day)} · ${esc(b.time)}</div>
          <div class="muted">${esc(b.service_name)} · ${esc(b.barber_name)} · ${money(b.price_uzs)} so'm</div>
          ${b.position ? `<div class="summary-line">Navbatda: <b>${b.position}-o‘rin</b> · ~${b.wait_min} daqiqa</div>` : ''}
        </div>
        <div class="item-actions">
          <span class="status-pill pill-${esc(b.status)}">${esc(STATUS[b.status] || b.status)}</span>
          ${b.status === 'booked' ? `<button class="btn danger sm" data-cancel="${b.id}">Bekor qilish</button>` : ''}
        </div>
      </div>`).join('') : '<div class="muted">Hozircha navbat yo‘q</div>';
  }

  // ---------- 3. barber paneli ----------
  async function loadBarberQueue() {
    const items = await api('/staff/queue');
    $('#barberQueueList').innerHTML = items.length ? items.map((b) => {
      const acts = (ACTIONS[b.status] || []).map(([st, label]) => {
        const danger = st === 'no_show' || st === 'cancelled';
        return `<button class="btn sm ${danger ? 'danger' : 'primary'}" data-status="${st}" data-id="${b.id}">${label}</button>`;
      }).join('');
      return `
      <div class="item-box">
        <div class="item-main">
          <div class="item-title">${esc(b.time)}–${esc(b.end_time)} · ${esc(b.client_name)}</div>
          <div class="muted">${esc(b.service_name)} · ${esc(b.barber_name)}${b.client_phone ? ` · <a href="tel:${esc(b.client_phone)}">${esc(b.client_phone)}</a>` : ''}</div>
        </div>
        <div class="item-actions">
          <span class="status-pill pill-${esc(b.status)}">${esc(STATUS[b.status] || b.status)}</span>${acts}
        </div>
      </div>`;
    }).join('') : '<div class="muted">Bugun navbat yo‘q</div>';
  }

  async function changeStatus(id, status) {
    try {
      await api(`/staff/bookings/${id}/status`, { method: 'POST', body: { status } });
      await loadBarberQueue();
    } catch (e) { handleErr(e); }
  }

  // ---------- 4. qo'lda qo'shish ----------
  async function prepWalkin() {
    const sel = $('#walkinBarberSelect');
    if (state.me && state.me.barber_id && !state.me.is_owner) {
      sel.value = String(state.me.barber_id);
      sel.disabled = true;
    } else {
      sel.disabled = false;
    }
  }

  async function submitWalkin(ev) {
    ev.preventDefault();
    const f = ev.currentTarget;
    const v = (n) => f.elements[n].value;
    lockForm(f, true);
    try {
      const b = await api('/staff/walkin', { method: 'POST', body: {
        client_name: v('client_name').trim(), client_phone: v('client_phone').trim() || null,
        barber_id: Number($('#walkinBarberSelect').value), service_id: Number(v('service_id')),
        at: v('at') || null } });
      toast(`Qo‘shildi: ${b.time}`);
      f.reset();
      showScreen('barber');
    } catch (e) { handleErr(e); }
    lockForm(f, false);
  }

  // ---------- 5. ega paneli ----------
  async function loadOwner() {
    const [barbers, services] = await Promise.all([api('/owner/barbers'), api('/owner/services')]);
    $('#ownerBarbersList').innerHTML = barbers.map((b) => `
      <div class="item-box" data-barber="${b.id}" data-active="${b.active ? 1 : 0}">
        <div class="edit-row">
          <input data-f="name" value="${esc(b.name)}" placeholder="Ism" />
          <input data-f="role" value="${esc(b.role)}" placeholder="Mutaxassislik" />
          <input data-f="work_hours" value="${esc(b.work_hours)}" placeholder="09:00 - 20:00" />
          <input data-f="tg_id" type="number" value="${b.tg_id ?? ''}" placeholder="Telegram ID" />
          <button class="btn sm primary" data-save-barber>Saqlash</button>
          <button class="btn sm ${b.active ? 'danger' : ''}" data-toggle-barber>${b.active ? 'O‘chirish' : 'Yoqish'}</button>
        </div>
      </div>`).join('') || '<div class="muted">Usta yo‘q</div>';
    $('#ownerServicesList').innerHTML = services.map((s) => `
      <div class="item-box" data-service="${s.id}" data-active="${s.active ? 1 : 0}">
        <div class="edit-row">
          <input data-f="name" value="${esc(s.name)}" placeholder="Xizmat" />
          <input data-f="duration_min" type="number" value="${s.duration_min}" min="5" max="480" />
          <input data-f="price_uzs" type="number" value="${s.price_uzs}" min="0" />
          <button class="btn sm primary" data-save-service>Saqlash</button>
          <button class="btn sm ${s.active ? 'danger' : ''}" data-toggle-service>${s.active ? 'O‘chirish' : 'Yoqish'}</button>
        </div>
      </div>`).join('') || '<div class="muted">Xizmat yo‘q</div>';
  }

  const rowValues = (row) => {
    const o = {};
    row.querySelectorAll('[data-f]').forEach((i) => { o[i.dataset.f] = i.value; });
    return o;
  };

  async function ownerPatch(path, body, okMsg) {
    try {
      await api(path, { method: 'PATCH', body });
      toast(okMsg);
      await loadOwner();
      await loadCatalog();
    } catch (e) { handleErr(e); }
  }

  async function ownerAdd(ev, path, build) {
    ev.preventDefault();
    const f = ev.currentTarget;
    try {
      await api(path, { method: 'POST', body: build(f) });
      f.reset();
      toast('Qo‘shildi');
      await loadOwner();
      await loadCatalog();
    } catch (e) { handleErr(e); }
  }

  // ---------- 6. kunlik jadval ----------
  async function loadSchedule() {
    const inp = $('#scheduleDateInput');
    if (!inp.value) inp.value = state.shop.today;
    const cols = await api(`/staff/schedule?day=${encodeURIComponent(inp.value)}`);
    $('#scheduleGrid').innerHTML = cols.map((c) => `
      <div class="col-card">
        <h3>${esc(c.barber_name)}</h3>
        <div class="stack">${c.bookings.length ? c.bookings.map((b) => `
          <div class="item-box">
            <div class="item-main">
              <div class="item-title">${esc(b.time)}–${esc(b.end_time)}</div>
              <div class="muted">${esc(b.client_name)} · ${esc(b.service_name)}</div>
            </div>
            <span class="status-pill pill-${esc(b.status)}">${esc(STATUS[b.status] || b.status)}</span>
          </div>`).join('') : '<div class="muted">Navbat yo‘q</div>'}</div>
      </div>`).join('');
  }

  // ---------- 8. QR karta ----------
  function renderQR() {
    $('#qrShopName').textContent = state.shop.name;
    const url = state.shop.public_url || location.origin;
    $('#qrUrlText').textContent = url;
    const box = $('#qrBox');
    box.innerHTML = '';
    if (window.QRCode) new window.QRCode(box, { text: url, width: 220, height: 220 });
    else box.textContent = 'QR kutubxonasi yuklanmadi';
  }

  // ---------- 7. veb kirish ----------
  async function webLogin(ev) {
    ev.preventDefault();
    const f = ev.currentTarget;
    lockForm(f, true);
    try {
      const r = await api('/auth/web', { method: 'POST', body: {
        name: $('#loginName').value.trim(), phone: $('#loginPhone').value.trim() } });
      store.set('token', r.token);
      state.auth = 'web ' + r.token;
      await startApp();
    } catch (e) { handleErr(e); }
    lockForm(f, false);
  }

  // ---------- ishga tushirish ----------
  async function startApp() {
    try {
      state.me = await api('/me');
    } catch (e) { handleErr(e); return; }
    const me = state.me;
    $('#sessionBadge').textContent = me.is_owner ? 'Ega' : me.is_staff ? 'Usta' : (me.name || 'Mijoz');
    const allowed = ['confirm', 'my-bookings'];
    if (me.is_staff) allowed.push('barber', 'walkin');
    if (me.is_owner) allowed.push('owner', 'schedule', 'qr-card');
    configureTabs(allowed);

    const f = $('#bookingForm');
    if (me.name && me.name !== 'Mijoz' && !f.elements.client_name.value) f.elements.client_name.value = me.name;
    if (me.phone && !f.elements.client_phone.value) f.elements.client_phone.value = me.phone;

    await guarded(loadCatalog);
    const dateInp = $('#bookDateInput');
    dateInp.min = state.shop.today;
    dateInp.max = addDays(state.shop.today, state.shop.max_days_ahead);
    if (!dateInp.value) dateInp.value = state.shop.today;
    showScreen('confirm');
    loadSlots();
  }

  function bind() {
    $('#screenTabs').addEventListener('click', (ev) => {
      const b = ev.target.closest('.tab');
      if (b && !b.classList.contains('hidden')) showScreen(b.dataset.screen);
    });
    $('#bookingForm').addEventListener('submit', submitBooking);
    $('#queueJoinBtn').addEventListener('click', joinQueue);
    ['#bookBarberSelect', '#bookServiceSelect', '#bookDateInput'].forEach((s) => $(s).addEventListener('change', loadSlots));
    $('#bookTimeChips').addEventListener('click', (ev) => {
      const c = ev.target.closest('.chip');
      if (!c) return;
      state.time = c.dataset.time;
      $$('#bookTimeChips .chip').forEach((x) => x.classList.toggle('sel', x === c));
    });
    $('#cancelBookingBtn').addEventListener('click', () => { if (state.lastId) cancelBooking(state.lastId); });
    $('#myBookingsList').addEventListener('click', (ev) => {
      const b = ev.target.closest('[data-cancel]');
      if (b) cancelBooking(Number(b.dataset.cancel));
    });
    $('#barberQueueList').addEventListener('click', (ev) => {
      const b = ev.target.closest('[data-status]');
      if (b) changeStatus(Number(b.dataset.id), b.dataset.status);
    });
    $('#goWalkinBtn').addEventListener('click', () => showScreen('walkin'));
    $('#walkinForm').addEventListener('submit', submitWalkin);
    $('#scheduleDateInput').addEventListener('change', () => guarded(loadSchedule));
    $('#webLoginForm').addEventListener('submit', webLogin);

    $('#ownerBarbersList').addEventListener('click', (ev) => {
      const row = ev.target.closest('[data-barber]');
      if (!row) return;
      const id = row.dataset.barber;
      if (ev.target.closest('[data-save-barber]')) {
        const v = rowValues(row);
        ownerPatch(`/owner/barbers/${id}`, {
          name: v.name, role: v.role, work_hours: v.work_hours, tg_id: v.tg_id ? Number(v.tg_id) : null }, 'Saqlandi');
      } else if (ev.target.closest('[data-toggle-barber]')) {
        ownerPatch(`/owner/barbers/${id}`, { active: row.dataset.active !== '1' }, 'Yangilandi');
      }
    });
    $('#ownerServicesList').addEventListener('click', (ev) => {
      const row = ev.target.closest('[data-service]');
      if (!row) return;
      const id = row.dataset.service;
      if (ev.target.closest('[data-save-service]')) {
        const v = rowValues(row);
        ownerPatch(`/owner/services/${id}`, {
          name: v.name, duration_min: Number(v.duration_min), price_uzs: Number(v.price_uzs) }, 'Saqlandi');
      } else if (ev.target.closest('[data-toggle-service]')) {
        ownerPatch(`/owner/services/${id}`, { active: row.dataset.active !== '1' }, 'Yangilandi');
      }
    });
    $('#addBarberForm').addEventListener('submit', (ev) => ownerAdd(ev, '/owner/barbers', (f) => ({
      name: f.elements.name.value.trim(), role: f.elements.role.value.trim(),
      work_hours: f.elements.work_hours.value.trim() || '09:00 - 20:00',
      tg_id: f.elements.tg_id.value ? Number(f.elements.tg_id.value) : null })));
    $('#addServiceForm').addEventListener('submit', (ev) => ownerAdd(ev, '/owner/services', (f) => ({
      name: f.elements.name.value.trim(), duration_min: Number(f.elements.duration_min.value) || 30,
      price_uzs: Number(f.elements.price_uzs.value) || 0 })));

    // ochiq ekranlarni vaqti-vaqti bilan yangilab turish (navbat o'rni o'zgaradi)
    setInterval(() => {
      if (document.visibilityState !== 'visible' || !state.me) return;
      if (['my-bookings', 'barber', 'confirm'].includes(state.screen)) guarded(loaders[state.screen]);
    }, 20000);
  }

  async function init() {
    bind();
    try { if (tg) { tg.ready(); tg.expand(); } } catch (e) { /* ignore */ }
    try {
      state.shop = await api('/shop');
    } catch (e) { toast('Server bilan aloqa yo‘q'); return; }
    $('#shopTitle').textContent = state.shop.name;
    $('#qrShopName').textContent = state.shop.name;
    document.title = state.shop.name;
    $('#todayLabel').textContent = state.shop.address || state.shop.today;

    const dev = new URLSearchParams(location.search).get('dev');
    if (dev) state.auth = 'dev ' + dev + ':Dev';
    else if (tg && tg.initData) state.auth = 'tma ' + tg.initData;
    else {
      const t = store.get('token');
      if (t) state.auth = 'web ' + t;
    }
    if (!state.auth) { showLogin(); return; }
    await startApp();
  }

  init();
})();
