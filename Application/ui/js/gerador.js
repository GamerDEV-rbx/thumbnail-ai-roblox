/* Thumbnail AI: Generator (v2). A Claude Code style conversation with the thumbnail assistant.
   Turn = user message + ordered blocks (activity rows and streamed markdown) + generation + results. */
(() => {
  'use strict';
  const App = window.App;
  const { h, t, tn, icon } = App;
  const G = (App.Gerador = {});

  const MAX_ATT = 8;
  const EFFORTS = ['low', 'medium', 'high', 'xhigh'];
  const ACT_ICON = { reading_references: 'book', searching_web: 'globe', analyzing_place: 'box', planning: 'route', generating: 'image', reviewing: 'eye', working: 'target' };
  const PLACE_RE = /\.(rbxl|rbxlx)$/i;

  let api;
  const st = {
    status: null,
    sessions: [],
    query: '',
    cur: { id: null, title: '', place: null, turns: [] },
    comp: { attachments: [], mode: 'thumbnail', iconSize: 1024, effort: 'high', count: 1, ab: false },
    ctxImage: null,
    views: new Map(),
    latest: new Map(),
    loras: { items: [], active: null },
    lb: null,
  };
  const els = {};

  /* ======================= Boot ======================= */
  G.boot = async (root) => {
    api = App.connect();
    await App.loadStrings();
    document.title = t('app.name');
    buildShell(root);
    bindEvents();
    bindKeys();
    App.dropOverlay(t('drop.gerador'), (files) => addFiles(files), () => !st.lb);
    const focus = (f) => api.call('focus_state', { window: 'gerador', focused: f }).catch(() => {});
    window.addEventListener('focus', () => focus(true));
    window.addEventListener('blur', () => focus(false));
    document.addEventListener('visibilitychange', () => focus(!document.hidden && document.hasFocus()));
    focus(document.hasFocus());
    try {
      const [status, sessions, loras] = await Promise.all([api.call('status'), api.call('sessions_list'), api.call('loras_list')]);
      st.loras = loras;
      setStatus(status);
      applyPrefs(status.settings || {});
      st.sessions = sessions;
      renderSidebar();
    } catch (e) {
      App.toast(e.message, { kind: 'danger' });
    }
    newChat(false);
    setInterval(tick, 250);
    els.input.focus();
  };

  function applyPrefs(s) {
    if (s.mode) st.comp.mode = s.mode;
    if (s.icon_size) st.comp.iconSize = s.icon_size;
    if (s.effort) st.comp.effort = s.effort;
    if (s.count) st.comp.count = s.count;
    st.comp.ab = !!s.ab_test;
    els.modeSeg.set(st.comp.mode);
    renderMode();
    renderEffort(false);
    renderCount();
    renderAb();
    renderDockNote();
  }
  const savePref = (obj) => api.call('settings_set', obj).catch(() => {});

  /* ======================= Shell ======================= */
  function buildShell(root) {
    els.history = h('div.sb-scroll');
    els.search = h('input', { placeholder: t('nav.search'), 'aria-label': t('nav.search'), spellcheck: 'false' });
    let deb;
    els.search.addEventListener('input', () => { clearTimeout(deb); deb = setTimeout(() => { st.query = els.search.value.trim(); refreshSessions(); }, 140); });
    els.search.addEventListener('keydown', (e) => { if (e.key === 'Escape') { e.stopPropagation(); els.search.value = ''; st.query = ''; refreshSessions(); els.input.focus(); } });
    els.statusBtn = h('button.sb-status', { onclick: openSettings }, h('span.dot'), h('span', t('engine.checking')));
    const sidebar = h('aside.sidebar',
      h('div.sb-inner',
        h('div.brand', App.brandMark(), h('span.brand-name', t('app.name')),
          h('button.btn.btn-icon.btn-sm', { 'data-tip': t('nav.toggle_sidebar') + '  Ctrl+B', 'data-tip-pos': 'below', 'aria-label': t('nav.toggle_sidebar'), onclick: toggleSidebar }, icon('sidebar'))),
        h('button.btn.sb-new', { onclick: () => newChat(true) }, icon('plus'), t('nav.new_chat'), h('span.kbd-hint', { style: { marginLeft: 'auto' } }, 'Ctrl N')),
        h('div.sb-search', icon('search'), els.search, h('kbd', 'Ctrl K')),
        els.history,
        h('div.sb-foot',
          els.statusBtn,
          h('button.sb-item', { onclick: () => api.call('open_window', { app: 'studio' }).catch((e) => App.toast(e.message)) }, icon('layers'), h('span.sb-title', t('nav.open_studio'))),
          h('button.sb-item', { onclick: openSettings }, icon('sliders'), h('span.sb-title', t('nav.settings'))))));

    els.title = h('button.conv-title', { onclick: () => startRename(els.title, st.cur.id) });
    els.headPlace = h('div.head-place');
    els.head = h('header.conv-head', els.title, h('span.spacer'), els.headPlace);
    els.banner = h('div');
    els.empty = h('div.empty', h('h1', t('empty.title')), h('p', t('empty.subtitle')), els.banner);
    els.thread = h('div.thread');
    els.scroller = h('div.scroller', els.empty, els.thread);
    els.scroller.addEventListener('scroll', () => els.head.classList.toggle('scrolled', els.scroller.scrollTop > 4), { passive: true });

    buildComposer();
    els.dockNote = h('div.dock-note');
    els.dock = h('div.dock', els.composer, els.dockNote);
    els.starters = h('div.starters',
      h('div.starters-label', t('empty.starters_label')),
      ['starter_1', 'starter_2', 'starter_3'].map((k) =>
        h('button.starter', { onclick: () => { els.input.value = t('empty.' + k); autoGrow(); updateSend(); els.input.focus(); } }, h('span', t('empty.' + k)), icon('arrow'))),
      h('div.ctr-rules', t('empty.rules')));

    els.main = h('main.main.is-empty',
      h('button.btn.btn-icon.btn-sm.sb-reveal', { 'aria-label': t('nav.toggle_sidebar'), onclick: toggleSidebar }, icon('sidebar')),
      els.head, els.scroller, els.dock, els.starters);
    els.app = h('div.app', sidebar, els.main);
    root.replaceChildren(els.app);
  }
  const toggleSidebar = () => els.app.classList.toggle('sb-collapsed');

  /* ======================= Status ======================= */
  function setStatus(s) {
    st.status = s;
    const lab = App.engineLabel(s);
    els.statusBtn.replaceChildren(h('span.dot' + (lab.dot ? '.' + lab.dot : '')), h('span', lab.text));
    els.banner.replaceChildren();
    if (s.mode === 'demo') {
      const forced = s.settings && s.settings.engine_mode === 'demo';
      els.banner.append(h('div.banner', h('span.dot.warn'), h('span', forced ? t('engine.demo_forced') : t('engine.demo_banner'), ' ',
        forced ? null : h('button.link', { onclick: openSettings }, t('engine.how_to_install')))));
    } else if (s.images_mock) {
      els.banner.append(h('div.banner', h('span.dot.warn'), h('span', t('engine.mock_banner'), ' ', h('button.link', { onclick: openSettings }, t('engine.how_to_install')))));
    } else if (s.engine && s.engine.state === 'model_missing') {
      els.banner.append(h('div.banner', h('span.dot.danger'), h('span', t('engine.model_missing_banner'), ' ', h('button.link', { onclick: openSettings }, t('nav.settings')))));
    }
    renderDockNote();
  }
  function renderDockNote() {
    if (!els.dockNote) return;
    const demo = st.status && st.status.mode === 'demo';
    const a = st.loras.active;
    els.dockNote.replaceChildren(
      demo ? h('button.pill.warn', { onclick: openSettings }, h('span.dot.warn'), t('engine.demo')) : null,
      h('button.ln', { onclick: (e) => openLoraMenu(e.currentTarget) }, t('settings.lora') + ': ' + (a || t('settings.lora_none'))));
  }

  /* ======================= Sidebar ======================= */
  function renderSidebar(newId) {
    els.history.replaceChildren();
    const item = (s) => h('button.sb-item' + (s.id === st.cur.id ? '.active' : '') + (s.id === newId ? '.enter' : ''), {
      'data-id': s.id, onclick: () => openSession(s.id), ondblclick: (e) => { e.preventDefault(); startRename(e.currentTarget, s.id); } },
      h('span.sb-title', highlight(s.title || t('nav.new_chat'))),
      s.running ? h('span.dot.busy') : null,
      h('span.sb-acts',
        h('span', { role: 'button', 'aria-label': t('nav.rename_chat'), title: t('nav.rename_chat'), onclick: (e) => { e.stopPropagation(); startRename(e.currentTarget.closest('.sb-item'), s.id); } }, icon('pencil')),
        h('span', { role: 'button', 'aria-label': t('nav.delete_chat'), title: t('nav.delete_chat'), onclick: (e) => { e.stopPropagation(); deleteSession(s.id); } }, icon('trash'))));
    if (st.query) {
      if (!st.sessions.length) els.history.append(h('div.sb-empty', t('nav.no_results')));
      else els.history.append(h('div.sb-group', st.sessions.map(item)));
      return;
    }
    const groups = { today: [], yesterday: [], week: [], older: [] };
    st.sessions.forEach((s) => groups[App.dayGroup(s.updated)].push(s));
    let any = false;
    for (const g of ['today', 'yesterday', 'week', 'older']) {
      if (!groups[g].length) continue;
      any = true;
      els.history.append(h('div.sb-group', h('div.sb-group-label', t('nav.' + g)), groups[g].map(item)));
    }
    if (!any) els.history.append(h('div.sb-empty', t('nav.no_history')));
  }
  function highlight(title) {
    if (!st.query) return title;
    const i = title.toLowerCase().indexOf(st.query.toLowerCase());
    if (i < 0) return title;
    const span = h('span');
    span.append(title.slice(0, i), h('mark', title.slice(i, i + st.query.length)), title.slice(i + st.query.length));
    return span;
  }
  function markActive() {
    App.$$('.sb-item[data-id]', els.history).forEach((b) => b.classList.toggle('active', b.dataset.id === st.cur.id));
  }
  async function refreshSessions(newId) {
    try { st.sessions = await api.call('sessions_list', { query: st.query }); renderSidebar(newId); } catch (_) {}
  }
  async function deleteSession(id) {
    const row = App.$(`.sb-item[data-id="${id}"]`, els.history);
    if (row) {
      row.animate([{ opacity: 1 }, { opacity: 0, transform: 'translateX(-6px)' }], { duration: 160, easing: 'cubic-bezier(.4,0,1,1)', fill: 'forwards' });
      await App.wait(150);
    }
    await api.call('session_delete', { id });
    if (st.cur.id === id) newChat(false);
    await refreshSessions();
    App.toast(t('common.deleted'), { action: { label: t('common.undo'), run: async () => { await api.call('session_restore', { id }); refreshSessions(id); } }, ms: 5000 });
  }
  function startRename(anchor, id) {
    if (!id || !anchor) return;
    const s = st.sessions.find((x) => x.id === id) || (st.cur.id === id ? st.cur : null);
    const old = (s && s.title) || '';
    const inSidebar = anchor.classList.contains('sb-item');
    const inp = h('input.' + (inSidebar ? 'sb-rename' : 'conv-title-input'), { value: old, 'aria-label': t('nav.rename_chat') });
    anchor.replaceWith(inp);
    inp.focus();
    inp.select();
    let done = false;
    const finish = async (save) => {
      if (done) return;
      done = true;
      const v = inp.value.trim();
      inp.replaceWith(anchor);
      if (save && v && v !== old) {
        if (st.cur.id === id) { st.cur.title = v; renderHeader(); }
        await api.call('session_rename', { id, title: v });
      }
      refreshSessions();
    };
    inp.addEventListener('keydown', (e) => { e.stopPropagation(); if (e.key === 'Enter') finish(true); if (e.key === 'Escape') finish(false); });
    inp.addEventListener('blur', () => finish(true));
    inp.addEventListener('click', (e) => e.stopPropagation());
  }

  /* ======================= Sessions ======================= */
  function newChat(animate) {
    st.cur = { id: null, title: '', place: null, turns: [] };
    st.views.clear();
    els.thread.replaceChildren();
    clearAttachments();
    setContext(null);
    renderPlace();
    renderHeader();
    setEmpty(true, false);
    markActive();
    updateSend();
    els.input.focus();
    if (animate) { els.empty.classList.add('enter-up'); setTimeout(() => els.empty.classList.remove('enter-up'), 400); }
  }
  async function openSession(id) {
    if (st.cur.id === id) return;
    let s;
    try { s = await api.call('session_get', { id }); } catch (e) { App.toast(e.message, { kind: 'danger' }); return; }
    st.cur = { id: s.id, title: s.title, place: s.place || null, turns: s.turns || [] };
    st.views.clear();
    els.thread.replaceChildren();
    clearAttachments();
    setContext(null);
    setEmpty(!st.cur.turns.length, false);
    st.cur.turns.forEach((T) => els.thread.append(makeTurn(latestOf(T)).el));
    els.thread.animate([{ opacity: 0, transform: 'translateY(6px)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: 'cubic-bezier(.16,1,.3,1)' });
    renderHeader();
    renderPlace();
    markActive();
    updateSend();
    await App.raf();
    els.scroller.scrollTop = els.scroller.scrollHeight;
  }
  function renderHeader() {
    els.title.textContent = st.cur.title || t('nav.new_chat');
    els.headPlace.replaceChildren();
    const p = st.cur.place;
    if (p && !p.loading && st.cur.turns.length) {
      els.headPlace.append(p.icon_url ? h('img', { src: p.icon_url, alt: '' }) : icon('pin'), h('span', p.name || t('composer.place_nodata', { id: p.place_id })));
    }
  }
  function setEmpty(empty, animate) {
    if (els.main.classList.contains('is-empty') === empty) return;
    const first = animate ? els.composer.getBoundingClientRect() : null;
    els.main.classList.toggle('is-empty', empty);
    els.empty.hidden = !empty;
    if (first) App.flip(els.composer, first, { duration: 520 });
    renderPlaceholder();
  }

  /* ======================= Composer ======================= */
  function buildComposer() {
    els.cTop = h('div.c-top');
    els.input = h('textarea.c-input', { rows: 1, 'aria-label': t('composer.placeholder_thumbnail'), spellcheck: 'false' });
    els.input.addEventListener('input', () => { autoGrow(); updateSend(); checkAt(); });
    els.input.addEventListener('keydown', onInputKey);
    els.input.addEventListener('paste', onPaste);

    els.modeSeg = App.segmented(
      [{ value: 'thumbnail', label: t('composer.mode_thumbnail'), title: 'Ctrl+1' }, { value: 'icon', label: t('composer.mode_icon'), title: 'Ctrl+2' }],
      st.comp.mode, (v) => setMode(v));
    els.sizeSlot = h('span.size-slot');
    els.effortBars = h('span.bars', h('i'), h('i'), h('i'), h('i'));
    els.effortLabel = h('span.effort-label');
    els.effortBtn = h('button.btn.btn-sm.effort-btn', { 'aria-haspopup': 'menu', 'aria-label': t('composer.effort'), 'data-tip': t('composer.effort') + '  Ctrl+E', onclick: (e) => openEffort(e.currentTarget) }, els.effortBars, els.effortLabel);
    els.countBtn = h('button.btn.btn-sm', { 'aria-haspopup': 'menu', 'aria-label': t('composer.count'), onclick: (e) => openCount(e.currentTarget) });
    els.abBtn = h('button.btn.btn-sm.ab-btn', { 'aria-pressed': 'false', 'data-tip': t('composer.ab_title'), onclick: () => setAb(!st.comp.ab) }, t('composer.ab'));
    els.send = h('button.send', { 'aria-label': t('composer.send'), 'data-tip': t('composer.send') + '  Enter', onclick: onSendClick }, icon('up'));
    els.placeBtn = h('button.btn.btn-sm', { onclick: (e) => openPlace(e.currentTarget), 'data-tip': t('composer.place_title') }, icon('pin'), h('span.lbl-hide', t('composer.place')));
    els.charBtn = h('button.btn.btn-sm', { onclick: (e) => openCharacters(e.currentTarget, ''), 'data-tip': t('composer.character_title') + '  @' }, icon('user'), h('span.lbl-hide', t('composer.character')));
    els.bar = h('div.c-bar',
      h('button.btn.btn-icon.btn-sm', { 'aria-label': t('composer.attach'), 'data-tip': t('composer.attach') + '  Ctrl+U', onclick: pickAttachments }, icon('clip')),
      els.placeBtn,
      els.charBtn,
      h('span.sep'),
      els.modeSeg,
      els.sizeSlot,
      h('span.sep'),
      els.effortBtn,
      els.countBtn,
      els.abBtn,
      h('span.spacer'),
      els.send);
    els.composer = h('div.composer', els.cTop, els.input, els.bar);
    els.composer.addEventListener('click', (e) => { if (e.target === els.composer || e.target === els.cTop) els.input.focus(); });
  }
  function onInputKey(e) {
    if (st.at && st.at.keys(e)) return;
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); return; }
    if (e.key === 'Enter' && e.shiftKey) {
      // listas: "- item" continua na próxima linha; item vazio encerra a lista
      const ta = els.input, pos = ta.selectionStart;
      const lineStart = ta.value.lastIndexOf('\n', pos - 1) + 1;
      const line = ta.value.slice(lineStart, pos);
      const m = line.match(/^(\s*)([-*\u2022]|\d+[.)])\s+(.*)$/);
      if (!m) return;
      e.preventDefault();
      if (!m[3].trim()) { ta.setRangeText('', lineStart, pos, 'end'); }
      else {
        const bullet = /\d/.test(m[2]) ? (parseInt(m[2], 10) + 1) + m[2].replace(/\d+/, '') : m[2];
        ta.setRangeText('\n' + m[1] + bullet + ' ', pos, ta.selectionEnd, 'end');
      }
      autoGrow();
    }
  }
  function autoGrow() {
    els.input.style.height = 'auto';
    els.input.style.height = Math.min(els.input.scrollHeight, innerHeight * 0.4) + 'px';
  }
  function renderPlaceholder() {
    let ph = st.comp.mode === 'icon' ? t('composer.placeholder_icon') : t('composer.placeholder_thumbnail');
    if (st.cur.turns.length) ph = t('composer.placeholder_more');
    if (st.ctxImage) ph = t('composer.placeholder_edit');
    els.input.placeholder = ph;
  }
  function setMode(v, fromKey) {
    if (st.comp.mode === v) return;
    st.comp.mode = v;
    if (fromKey) els.modeSeg.set(v);
    renderMode();
    savePref({ mode: v });
  }
  function renderMode() {
    els.sizeSlot.replaceChildren(st.comp.mode === 'icon'
      ? App.segmented([{ value: 512, label: '512' }, { value: 1024, label: '1024' }], st.comp.iconSize, (v) => { st.comp.iconSize = v; savePref({ icon_size: v }); })
      : h('span.fixed-size', t('composer.size_fixed')));
    renderPlaceholder();
  }

  /* ---------- effort ---------- */
  function renderEffort(animate) {
    const idx = EFFORTS.indexOf(st.comp.effort);
    App.$$('i', els.effortBars).forEach((b, i) => {
      b.style.transitionDelay = animate ? (i * 45) + 'ms' : '0ms';
      b.classList.toggle('on', i <= idx);
    });
    if (animate) { els.effortBars.classList.remove('bump'); void els.effortBars.offsetWidth; els.effortBars.classList.add('bump'); }
    const next = h('span', t('effort.' + st.comp.effort));
    const old = els.effortLabel.firstElementChild;
    if (old && animate) {
      old.className = 'out';
      setTimeout(() => old.remove(), 180);
      next.className = 'in';
      els.effortLabel.append(next);
    } else els.effortLabel.replaceChildren(next);
  }
  function setEffort(v) {
    if (v === st.comp.effort) return;
    st.comp.effort = v;
    renderEffort(true);
    savePref({ effort: v });
  }
  function openEffort(anchor) {
    const items = EFFORTS.map((q, i) => {
      const bars = h('span.bars', [0, 1, 2, 3].map((k) => h('i' + (k <= i ? '.on' : ''))));
      const b = h('button.menu-item', { role: 'menuitemradio', 'aria-checked': String(q === st.comp.effort), onclick: () => { App.closeMenu(); setEffort(q); els.input.focus(); } },
        bars, h('span.mi-title', t('effort.' + q)), h('span.mi-desc', t('effort.' + q + '_desc')), h('span.mi-check', icon('check')));
      return b;
    });
    App.menu(anchor, h('div.effort-menu', h('div.menu-label', t('composer.effort')), items), {});
  }

  /* ---------- count / A/B ---------- */
  function renderCount() {
    const n = st.comp.count;
    els.countBtn.replaceChildren(h('span', st.comp.ab ? t('composer.variants_other', { n }) : tn('composer.count', n)), icon('down', 'chev'));
  }
  function openCount(anchor) {
    const opts = st.comp.ab ? [2, 3, 4] : [1, 2, 4];
    App.menu(anchor, opts.map((n) => ({ value: n, label: st.comp.ab ? t('composer.variants_other', { n }) : tn('composer.count', n), checked: n === st.comp.count })),
      { onPick: (v) => { st.comp.count = v; renderCount(); savePref({ count: v }); els.input.focus(); } });
  }
  function renderAb() {
    els.abBtn.setAttribute('aria-pressed', String(st.comp.ab));
  }
  function setAb(on) {
    st.comp.ab = on;
    if (on && st.comp.count < 2) st.comp.count = 2;
    if (!on && st.comp.count === 3) st.comp.count = 2;
    renderAb();
    renderCount();
    savePref({ ab_test: on, count: st.comp.count });
    if (on) App.toast(t('composer.ab_on'));
    els.abBtn.animate([{ transform: 'scale(.94)' }, { transform: 'scale(1)' }], { duration: 220, easing: 'cubic-bezier(.16,1,.3,1)' });
  }
  function currentParams() {
    const size = st.comp.mode === 'icon' ? [st.comp.iconSize, st.comp.iconSize] : [1920, 1080];
    return { mode: st.comp.mode, size, effort: st.comp.effort, count: st.comp.count, ab_test: st.comp.ab, seed: null };
  }
  function runningTurn() {
    for (let i = st.cur.turns.length - 1; i >= 0; i--) {
      const T = latestOf(st.cur.turns[i]);
      if (T.state === 'running' || T.state === 'queued') return T;
    }
    return null;
  }
  function updateSend() {
    const has = els.input.value.trim().length > 0 || st.comp.attachments.length > 0 || !!st.ctxImage;
    const stopMode = !has && !!runningTurn();
    els.send.classList.toggle('ready', has);
    els.send.classList.toggle('stop', stopMode);
    els.send.replaceChildren(icon(stopMode ? 'stop' : 'up'));
    els.send.setAttribute('aria-label', stopMode ? t('composer.stop') : t('composer.send'));
    els.send.setAttribute('data-tip', stopMode ? t('composer.stop') + '  Esc' : t('composer.send') + '  Enter');
  }
  function onSendClick() {
    if (els.send.classList.contains('stop')) { const r = runningTurn(); if (r) cancelTurn(r.id); return; }
    send();
  }

  /* ---------- attachments (imagens e .rbxl) ---------- */
  async function pickAttachments() {
    addFiles(await App.pickFiles('image/png,image/jpeg,image/webp,.rbxl,.rbxlx', true));
  }
  function addFiles(files) {
    const ok = files.filter((f) => App.isImageFile(f) || PLACE_RE.test(f.name || ''));
    if (ok.length < files.length) App.toast(t('composer.not_supported'));
    const room = MAX_ATT - st.comp.attachments.length;
    if (ok.length > room) App.toast(t('composer.too_many', { n: MAX_ATT }));
    ok.slice(0, Math.max(0, room)).forEach(uploadOne);
    els.input.focus();
  }
  function uploadOne(file) {
    const isPlace = PLACE_RE.test(file.name || '');
    const a = { key: Math.random().toString(36).slice(2), name: file.name, kind: isPlace ? 'place' : 'image', size: file.size, url: isPlace ? null : URL.createObjectURL(file), loading: true, progress: 0 };
    st.comp.attachments.push(a);
    renderAttachments();
    updateSend();
    api.upload(file, (k) => { a.progress = k; const bar = App.$(`[data-key="${a.key}"] .up`, els.cTop); if (bar) bar.style.width = Math.round(k * 100) + '%'; })
      .then((res) => { Object.assign(a, res, { loading: false, url: res.url || a.url }); renderAttachments(); })
      .catch(() => { App.toast(t('errors.upload_failed', { name: file.name }), { kind: 'danger' }); removeAttachment(a.key); });
  }
  function renderAttachments() {
    const keep = new Map(App.$$('[data-key]', els.cTop).map((n) => [n.dataset.key, n]));
    const out = [];
    if (st.ctxImage) out.push(keep.get('ctx') || ctxChip());
    if (st.cur.place) out.push(placeChip());
    st.comp.attachments.forEach((a) => {
      let n = keep.get(a.key);
      if (!n) {
        const x = h('button.x', { 'aria-label': t('composer.remove_attachment'), onclick: () => removeAttachment(a.key) }, icon('x'));
        n = a.kind === 'place'
          ? h('div.c-file', { 'data-key': a.key, title: a.name }, icon('box'), h('div', h('div.fn', a.name), h('div.fs', t('composer.place_file') + '  ·  ' + App.fmtBytes(a.size))), x, h('i.up', { style: { width: '0%' } }))
          : h('div.c-att' + (a.character ? '.char' : ''), { 'data-key': a.key, title: a.name }, h('img', { src: a.url, alt: a.name }), x, h('i.up', { style: { width: '0%' } }));
      }
      n.classList.toggle('loading', !!a.loading);
      const up = n.querySelector('.up');
      if (up && !a.loading) up.style.opacity = '0';
      out.push(n);
    });
    els.cTop.replaceChildren(...out);
  }
  async function removeAttachment(key) {
    const n = App.$(`[data-key="${key}"]`, els.cTop);
    if (n) { n.classList.add('leaving'); await App.wait(130); }
    st.comp.attachments = st.comp.attachments.filter((a) => a.key !== key);
    renderAttachments();
    updateSend();
  }
  function clearAttachments() { st.comp.attachments = []; renderAttachments(); }
  function onPaste(e) {
    const items = Array.from((e.clipboardData && e.clipboardData.items) || []);
    const files = items.filter((i) => i.kind === 'file').map((i) => i.getAsFile()).filter(Boolean);
    if (files.length) { e.preventDefault(); addFiles(files); return; }
    const text = ((e.clipboardData && e.clipboardData.getData('text')) || '').trim();
    const id = parsePlace(text);
    if (id && /roblox\.com/i.test(text) && text.split(/\s+/).length === 1) {
      e.preventDefault();
      setPlace(id);
      App.toast(t('composer.place_added'), { kind: 'ok' });
    }
  }

  /* ---------- Roblox characters (button and "@") ---------- */
  async function loadCharacters() {
    if (!st.chars) { try { st.chars = await api.call('characters_list'); } catch (_) { st.chars = []; } }
    return st.chars;
  }
  function checkAt() {
    const ta = els.input, pos = ta.selectionStart;
    const m = ta.value.slice(0, pos).match(/(^|\s)@([\w-]{0,24})$/);
    if (m) {
      const q = m[2];
      if (st.at) st.at.filter(q); else openCharacters(els.charBtn, q, { start: pos - q.length - 1 });
    } else if (st.at) App.closeMenu();
  }
  async function openCharacters(anchor, query, at) {
    const list = await loadCharacters();
    const grid = h('div.char-grid');
    let shown = [], focus = 0;
    const pick = async (c) => {
      App.closeMenu();
      if (at) {
        const ta = els.input;
        ta.setRangeText('', at.start, ta.selectionStart, 'end');
        autoGrow();
      }
      els.input.focus();
      if (st.comp.attachments.length >= MAX_ATT) { App.toast(t('composer.too_many', { n: MAX_ATT })); return; }
      try {
        const res = await api.call('attach_character', { id: c.id });
        st.comp.attachments.push(Object.assign({ key: Math.random().toString(36).slice(2), loading: false }, res));
        renderAttachments();
        updateSend();
      } catch (e) { App.toast(e.message, { kind: 'danger' }); }
    };
    const draw = (q) => {
      q = (q || '').toLowerCase();
      shown = list.filter((c) => !q || (c.name + ' ' + (c.role || '')).toLowerCase().includes(q));
      focus = 0;
      grid.replaceChildren(...(shown.length ? shown.map((c, i) => h('button.char' + (i === 0 && at ? '.kbd-focus' : ''), { title: c.role || c.name, onclick: () => pick(c) },
        h('img', { src: c.thumb_url || c.url, alt: '', loading: 'lazy' }), h('span', c.name))) : [h('div.char-empty', t('composer.character_none'))]));
    };
    const search = at ? null : h('input.field', { placeholder: t('composer.character_search'), 'aria-label': t('composer.character_search') });
    if (search) search.addEventListener('input', () => draw(search.value));
    const body = h('div.char-pop', h('div.label', t('composer.character_title')), search, grid, at ? null : h('div.char-hint', t('composer.character_hint')));
    draw(query);
    App.menu(anchor, body, { popover: true, focus: search ? 'input' : null, onClose: () => { st.at = null; } });
    if (at) {
      st.at = {
        filter: draw,
        keys: (e) => {
          const items = App.$$('.char', grid);
          if (e.key === 'Escape') { e.preventDefault(); App.closeMenu(); return true; }
          if (!items.length) return false;
          if (e.key === 'Enter' || e.key === 'Tab') { e.preventDefault(); pick(shown[focus]); return true; }
          const d = { ArrowRight: 1, ArrowDown: 4, ArrowLeft: -1, ArrowUp: -4 }[e.key];
          if (d) {
            e.preventDefault();
            focus = Math.max(0, Math.min(items.length - 1, focus + d));
            items.forEach((b, i) => b.classList.toggle('kbd-focus', i === focus));
            items[focus].scrollIntoView({ block: 'nearest' });
            return true;
          }
          return false;
        },
      };
    }
  }

  /* ---------- image context ---------- */
  function setContext(img) {
    st.ctxImage = img;
    App.$$('.frame.selected', els.thread).forEach((f) => f.classList.remove('selected'));
    if (img) {
      const f = App.$(`.frame[data-img="${CSS.escape(img.id)}"]`, els.thread);
      if (f) f.classList.add('selected');
    }
    renderAttachments();
    renderPlaceholder();
    updateSend();
  }
  function ctxChip() {
    const c = st.ctxImage;
    return h('div.c-ctx', { 'data-key': 'ctx', title: t('composer.editing_hint') },
      h('img', { src: c.url, alt: '' }),
      h('div', h('div.ct1', t('composer.editing')), h('div.ct2', c.label)),
      h('button.x', { 'aria-label': t('composer.clear_context'), onclick: async (e) => { const n = e.currentTarget.parentElement; n.classList.add('leaving'); await App.wait(130); setContext(null); } }, icon('x')));
  }
  function imageLabel(T, i) {
    const img = T.images[i];
    const turnNo = st.cur.turns.findIndex((x) => x.id === T.id) + 1;
    return img.label ? t('turn.variant', { label: img.label }) + (img.changes ? ': ' + img.changes : '') : 'Image ' + (i + 1) + (turnNo ? ' · reply ' + turnNo : '');
  }
  function selectImage(T, i) {
    const img = T.images[i];
    if (st.ctxImage && st.ctxImage.id === img.id) { setContext(null); return; }
    setContext({ id: img.id, url: img.url, path: img.path, label: imageLabel(T, i), turnId: T.id });
    els.input.focus();
  }

  /* ---------- place ---------- */
  function parsePlace(s) {
    if (!s) return null;
    let m = s.match(/roblox\.com\/(?:[a-z]{2}\/)?games\/(\d+)/i) || s.match(/[?&]placeId=(\d+)/i);
    if (m) return m[1];
    m = s.match(/^\d{4,15}$/);
    return m ? m[0] : null;
  }
  function openPlace(anchor) {
    const inp = h('input.field', { placeholder: t('composer.place_placeholder'), 'aria-label': t('composer.place_placeholder') });
    const err = h('div', { style: { fontSize: '12px', color: 'var(--danger)', marginTop: '8px' } });
    const submit = () => {
      const id = parsePlace(inp.value.trim());
      if (!id) { err.textContent = t('composer.place_invalid'); inp.focus(); return; }
      App.closeMenu();
      setPlace(id);
      els.input.focus();
    };
    inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); submit(); } });
    App.menu(anchor, h('div', h('div.label', t('composer.place_title')), h('div.field-row', inp, h('button.btn.btn-secondary', { onclick: submit }, t('composer.place_search'))), err), { popover: true, focus: 'input' });
  }
  async function setPlace(id) {
    st.cur.place = { place_id: Number(id), loading: true };
    renderPlace();
    let p;
    try { p = await api.call('place_lookup', { query: String(id) }); } catch (_) { p = { place_id: Number(id), ok: false }; }
    if (!st.cur.place || String(st.cur.place.place_id) !== String(id)) return;
    if (!p || p.ok === false) App.toast(t('errors.place_failed'));
    st.cur.place = Object.assign({ place_id: Number(id) }, p || {}, { loading: false });
    renderPlace();
    if (st.cur.id) api.call('session_set_place', { id: st.cur.id, place: st.cur.place }).catch(() => {});
  }
  async function clearPlace() {
    const n = App.$('.c-place', els.cTop);
    if (n) { n.classList.add('leaving'); await App.wait(130); }
    st.cur.place = null;
    renderPlace();
    if (st.cur.id) api.call('session_set_place', { id: st.cur.id, place: null }).catch(() => {});
  }
  function placeChip() {
    const p = st.cur.place;
    const remove = h('button.x', { 'aria-label': t('composer.place_remove'), onclick: clearPlace }, icon('x'));
    if (p.loading) return h('div.c-place', h('span.pi.skeleton'), h('div.pt', h('div.pn', h('span.shimmer', t('composer.place_loading', { id: p.place_id })))), remove);
    const ok = p.ok !== false && p.name;
    return h('div.c-place', { title: p.description || '' },
      p.icon_url ? h('img.pi', { src: p.icon_url, alt: '' }) : h('span.pi', icon('pin')),
      h('div.pt', h('div.pn', ok ? p.name : t('composer.place_nodata', { id: p.place_id })), h('div.pg', ok ? [p.genre, p.place_id].filter(Boolean).join('  ·  ') : String(p.place_id))),
      remove);
  }
  function renderPlace() {
    renderAttachments();
    renderHeader();
    els.placeBtn.classList.toggle('active', !!st.cur.place);
  }

  /* ---------- LoRA ---------- */
  async function openLoraMenu(anchor) {
    try { st.loras = await api.call('loras_list'); } catch (_) {}
    const items = [{ label: t('settings.lora'), header: true }, { value: null, label: t('settings.lora_none'), checked: !st.loras.active }]
      .concat(st.loras.items.map((l) => ({ value: l.name, label: l.name, desc: App.fmtBytes(l.size) + '  ·  ' + App.fmtDate(l.modified), checked: st.loras.active === l.name })));
    App.menu(anchor, items, { onPick: async (v) => { els.input.focus(); await api.call('settings_set', { active_lora: v }); st.loras.active = v; renderDockNote(); } });
  }

  /* ======================= Send ======================= */
  async function send(extra) {
    extra = extra || {};
    const resend = extra.prompt != null;
    const text = resend ? extra.prompt : els.input.value.trim();
    const atts = extra.attachments || st.comp.attachments;
    if (!resend && atts.some((a) => a.loading)) { App.toast(t('composer.uploading')); return; }
    const ctxId = resend ? extra.context_image || null : (st.ctxImage && st.ctxImage.id);
    if (!text && !atts.length && !ctxId) { App.toast(t('composer.need_prompt')); els.input.focus(); return; }
    const req = {
      session_id: st.cur.id, prompt: text, attachments: atts.map((a) => a.id).filter(Boolean),
      params: extra.params || currentParams(), place: st.cur.place && !st.cur.place.loading ? st.cur.place : null,
      context_image: ctxId,
    };
    if (!resend) { els.input.value = ''; autoGrow(); clearAttachments(); setContext(null); }
    let res;
    try { res = await api.call('generate', req); } catch (e) { App.toast(e.message, { kind: 'danger' }); return; }
    const isNew = !st.cur.id;
    st.cur.id = res.session.id;
    st.cur.title = res.session.title;
    st.cur.turns.push(res.turn);
    setEmpty(false, true);
    const v = makeTurn(latestOf(res.turn));
    v.el.classList.add('enter');
    els.thread.append(v.el);
    renderHeader();
    updateSend();
    refreshSessions(isNew ? st.cur.id : undefined);
    await App.raf();
    scrollToBottom(true);
  }
  const cancelTurn = (id) => api.call('cancel', { turn_id: id }).catch((e) => App.toast(e.message, { kind: 'danger' }));
  function rerun(T, mode) {
    const params = Object.assign({}, T.params, { seed: mode === 'same_seed' ? T.seed : null });
    return send({ prompt: T.prompt || '', attachments: T.attachments || [], params, context_image: T.context_image ? T.context_image.id : null });
  }
  const scrollToBottom = (smooth) => els.scroller.scrollTo({ top: els.scroller.scrollHeight, behavior: smooth ? 'smooth' : 'auto' });
  const nearBottom = () => els.scroller.scrollHeight - els.scroller.scrollTop - els.scroller.clientHeight < 180;

  /* ======================= Events ======================= */
  function latestOf(T) {
    const L = st.latest.get(T.id);
    return L && (L.rev || 0) >= (T.rev || 0) ? L : T;
  }
  function bindEvents() {
    api.on('turn', (m) => {
      const T = m.turn;
      const prev = st.latest.get(T.id);
      if (prev && (prev.rev || 0) > (T.rev || 0)) return;
      st.latest.set(T.id, T);
      if (m.session_id !== st.cur.id) { if (T.state !== 'running') refreshSessions(); return; }
      const idx = st.cur.turns.findIndex((x) => x.id === T.id);
      if (idx >= 0) st.cur.turns[idx] = T; else st.cur.turns.push(T);
      const stick = nearBottom();
      let v = st.views.get(T.id);
      if (!v) { v = makeTurn(T); v.el.classList.add('enter'); els.thread.append(v.el); setEmpty(false, false); }
      else v.update(T);
      updateSend();
      if (T.state !== 'running') refreshSessions();
      if (stick) requestAnimationFrame(() => scrollToBottom(true));
    });
    api.on('delta', (m) => {
      const v = st.views.get(m.turn_id);
      if (!v) return;
      const stick = nearBottom();
      v.delta(m.text);
      if (stick) requestAnimationFrame(() => scrollToBottom(false));
    });
    api.on('progress', (m) => {
      const v = st.views.get(m.turn_id);
      if (!v) return;
      const stick = nearBottom();
      v.live(m);
      if (stick && m.preview && !v.sawPreview) { v.sawPreview = true; requestAnimationFrame(() => scrollToBottom(true)); }
    });
    api.on('status', (m) => setStatus(m.status));
    api.on('loras', (m) => { st.loras = m.loras; renderDockNote(); });
    api.on('sessions', () => refreshSessions());
    api.on('connection', (m) => {
      if (!m.ok) App.toast(t('errors.offline'), { kind: 'danger', ms: 4000 });
      else { App.toast(t('errors.reconnected'), { kind: 'ok' }); const id = st.cur.id; if (id) { st.cur.id = null; openSession(id); } refreshSessions(); }
    });
  }

  /* ======================= Turn view ======================= */
  function metaLine(T) {
    const p = T.params || {};
    const parts = [
      p.mode === 'icon' ? t('composer.mode_icon').toLowerCase() : t('composer.mode_thumbnail').toLowerCase(),
      (p.size || []).join('x'),
      t('effort.' + (p.effort || p.quality || 'high')).toLowerCase(),
      p.ab_test ? t('turn.ab_tag') + ' ' + (p.count || 2) : tn('turn.images', p.count || 1),
    ];
    if (p.seed != null) parts.push(t('turn.seed', { seed: p.seed }));
    if (p.lora) parts.push('lora ' + p.lora);
    const row = h('div.u-meta', parts.map((x) => h('span', x)));
    if (T.demo) row.append(h('span.tag-demo', t('turn.demo_tag')));
    return row;
  }

  function makeTurn(T) {
    const v = { turn: T, frames: [], blockEls: [], sawPreview: false, state: null, rafText: 0 };
    const imgs = (T.attachments || []).filter((a) => a.kind !== 'place' && a.url);
    const files = (T.attachments || []).filter((a) => a.kind === 'place');
    const userText = h('div.u-text' + (T.prompt ? '.md' : '.muted'));
    if (T.prompt) userText.innerHTML = App.md(T.prompt); else userText.textContent = t('turn.no_prompt');
    const user = h('div.gut',
      h('div.u-glyph', '›'),
      h('div',
        userText,
        imgs.length || files.length ? h('div.u-refs',
          imgs.map((a) => h('img', { src: a.url, alt: a.name || '', title: a.name || '', onclick: () => openLightbox([{ url: a.url, path: a.path }], 0, null) })),
          files.map((a) => h('div.u-file', icon('box'), h('div', a.name, h('small', App.fmtBytes(a.size)))))) : null,
        T.context_image ? h('div.u-ctx', icon('pencil'), h('img', { src: T.context_image.url, alt: '' }), h('span', t('composer.editing') + ': ' + (T.context_image.label ? t('turn.variant', { label: T.context_image.label }) : 'image'))) : null,
        metaLine(T)));
    v.glyph = h('div.r-glyph');
    v.blocksEl = h('div.blocks');
    v.tail = h('div');
    v.el = h('article.turn', { 'data-id': T.id }, user, h('div.gut.r', v.glyph, h('div', v.blocksEl, v.tail)));
    v.update = (T2) => { v.turn = T2; render(v); };
    v.delta = (text) => delta(v, text);
    v.live = (p) => live(v, p);
    st.views.set(T.id, v);
    render(v);
    return v;
  }

  function setGlyph(v, kind) {
    if (v.glyphKind === kind) return;
    v.glyphKind = kind;
    v.glyph.className = 'r-glyph' + (kind === 'ok' ? ' ok' : kind === 'err' ? ' err' : '');
    const node = kind === 'run' ? h('span.activity') : kind === 'ok' ? icon('check') : kind === 'err' ? icon('alert') : h('span.glyph-sq');
    node.animate([{ opacity: 0, transform: 'scale(.6)' }, { opacity: 1, transform: 'none' }], { duration: 220, easing: 'cubic-bezier(.16,1,.3,1)' });
    v.glyph.replaceChildren(node);
  }

  function actRow(b, live) {
    const thumbs = b.thumbs || [];
    if (live) {
      const row = h('div.act.live',
        h('span.shimmer.act-msg', b.message || t('activity.' + (b.kind || 'working')) + '…'),
        thumbs.length ? h('span.thumbs', thumbs.map((u, i) => { const im = h('img', { src: u, alt: '' }); im.style.animationDelay = (i * 70) + 'ms'; return im; })) : null,
        h('span.r-time'),
        h('button.btn.btn-sm', { 'data-tip': t('turn.stop_hint'), onclick: () => cancelTurn(row.closest('.turn').dataset.id) }, t('turn.stop')));
      return row;
    }
    return h('div.act' + (b.state === 'error' ? '.err' : ''),
      h('span.kind-ico', icon(ACT_ICON[b.kind] || 'target')),
      h('span.act-msg', b.message || t('activity.' + (b.kind || 'working'))),
      thumbs.length ? h('span.mini', thumbs.slice(0, 5).map((u) => h('img', { src: u, alt: '' }))) : null);
  }

  function syncBlocks(v) {
    const T = v.turn;
    const blocks = T.blocks || [];
    const running = T.state === 'running';
    blocks.forEach((b, i) => {
      const isLive = running && b.type === 'activity' && b.state === 'running';
      const sig = b.type === 'text' ? 'text' : (isLive ? 'live' : 'act:' + b.state) + ':' + (b.message || '') + ':' + (b.thumbs || []).length;
      let node = v.blockEls[i];
      if (!node || node.sig !== sig) {
        const el = b.type === 'text' ? h('div.a-text.md') : actRow(b, isLive);
        if (v.wasLive || running) el.classList.add('enter');
        if (node) node.el.replaceWith(el); else v.blocksEl.append(el);
        node = v.blockEls[i] = { el, sig, text: null };
        if (isLive) v.liveRow = el;
      }
      if (b.type === 'text' && node.text !== b.text) { node.el.innerHTML = App.md(b.text); node.text = b.text; }
      if (b.type === 'activity' && b.kind === 'generating' && v.gen && node.el.nextSibling !== v.gen) node.el.after(v.gen);
    });
    while (v.blockEls.length > blocks.length) { const n = v.blockEls.pop(); n.el.remove(); }
    if (running) v.wasLive = true; else v.liveRow = null;
  }

  function delta(v, text) {
    const T = v.turn;
    if (T.state !== 'running') return;
    const blocks = T.blocks || (T.blocks = []);
    const last = blocks[blocks.length - 1];
    if (last && last.type === 'text') last.text += text; else blocks.push({ type: 'text', text });
    if (!v.rafText) v.rafText = requestAnimationFrame(() => { v.rafText = 0; syncBlocks(v); });
  }

  function ensureGen(v) {
    const T = v.turn;
    if (v.gen) return v.gen;
    const n = Math.max(1, (T.params && T.params.count) || 1);
    const isIcon = T.params && T.params.mode === 'icon';
    v.genLine = h('div.gen-line');
    v.bar = h('div.progress.indeterminate', h('i'));
    v.shots = h('div.shots' + (isIcon ? '.icon' : ''));
    const cols = isIcon ? Math.min(n, 4) : (n === 1 ? 1 : n === 3 ? 3 : 2);
    v.shots.style.setProperty('--cols', cols);
    if (isIcon) v.shots.style.setProperty('--icon-max', n === 1 ? '340px' : n === 2 ? '300px' : '188px');
    for (let i = 0; i < n; i++) {
      const f = { el: h('div.frame' + (isIcon ? '.square' : '')), sk: h('div.skel.skeleton'), pv: h('img.pv', { alt: '' }), fin: h('img.final', { alt: '' }) };
      f.el.append(f.sk, f.pv, f.fin);
      if (T.params && T.params.ab_test) f.el.append(h('span.ab-tag', h('b', 'ABCD'[i])));
      v.frames.push(f);
      v.shots.append(f.el);
    }
    v.gen = h('div.gen', v.genLine, v.bar, v.shots);
    return v.gen;
  }

  function render(v) {
    const T = v.turn;
    const s = T.state;
    const prevState = v.state;
    v.state = s;
    if (s === 'queued') {
      setGlyph(v, 'idle');
      v.tail.replaceChildren(h('div.r-line', h('span.r-msg', T.queue_reason === 'training' ? t('turn.queued_training') : t('turn.queued')),
        h('button.btn.btn-sm', { onclick: () => cancelTurn(T.id) }, t('turn.cancel'))));
      return;
    }
    if (s === 'running') {
      setGlyph(v, 'run');
      if (prevState !== 'running') { v.tail.replaceChildren(); v.startRow = null; }
      if (!(T.blocks || []).length) {
        if (!v.startRow) { v.startRow = actRow({ kind: 'working', message: t('activity.working') + '…' }, true); v.tail.replaceChildren(v.startRow); }
      } else if (v.startRow) { v.startRow.remove(); v.startRow = null; }
      syncBlocks(v);
      if (T.live) live(v, T.live);
      return;
    }
    if (v.startRow) { v.startRow.remove(); v.startRow = null; }
    syncBlocks(v);
    if (s === 'done') return renderDone(v, prevState);
    if (s === 'error') return renderError(v);
    if (s === 'cancelled') {
      setGlyph(v, 'idle');
      if (v.gen) { v.gen.remove(); v.gen = null; v.frames = []; }
      v.tail.replaceChildren(h('div.r-line', h('span.r-msg', t('turn.cancelled'))),
        h('div.r-actions', h('button.btn.btn-sm', { onclick: () => rerun(T, 'again') }, icon('redo'), t('turn.again'))));
    }
  }

  function live(v, p) {
    const T = v.turn;
    if (T.state === 'queued') { T.state = 'running'; render(v); }
    if (T.state !== 'running') return;
    T.live = Object.assign({}, T.live, p);
    const L = T.live;
    if (L.step == null && !L.preview && !L.gen_status) return;
    const gen = ensureGen(v);
    if (!gen.isConnected) {
      const genBlock = (v.blockEls || []).find((n, i) => T.blocks[i] && T.blocks[i].kind === 'generating');
      if (genBlock) genBlock.el.after(gen); else v.blocksEl.append(gen);
    }
    const parts = [];
    if (L.gen_status) parts.push(L.gen_status);
    if (L.total) parts.push(t('activity.step', { step: L.step || 0, total: L.total }));
    v.genLine.textContent = parts.join('  ·  ');
    if (L.total) {
      v.bar.classList.remove('indeterminate');
      v.bar.firstChild.style.width = Math.round((100 * (L.step || 0)) / L.total) + '%';
    }
    if (L.preview && L.preview !== v.lastPreview) {
      v.lastPreview = L.preview;
      const f = v.frames[0];
      const im = new Image();
      im.onload = () => { f.pv.src = L.preview; f.pv.classList.add('on'); f.sk.classList.remove('skeleton'); };
      im.src = L.preview;
    }
    const f = v.frames[0];
    if (f && L.total) {
      const k = Math.min(1, (L.step || 0) / L.total);
      f.pv.style.setProperty('--blur', (18 * Math.pow(1 - k, 1.3)).toFixed(2) + 'px');
      f.pv.style.setProperty('--sc', (1 + 0.04 * (1 - k)).toFixed(4));
    }
  }

  function renderDone(v, prevState) {
    const T = v.turn;
    setGlyph(v, 'ok');
    const imgs = T.images || [];
    const instant = prevState == null;
    if (imgs.length) {
      if (!v.gen) {
        // sem bloco de geração ao vivo (conversa reaberta): resultados no fim
        T.params = Object.assign({}, T.params, { count: imgs.length });
        ensureGen(v);
        const genBlock = (v.blockEls || []).find((n, i) => T.blocks[i] && T.blocks[i].kind === 'generating');
        if (genBlock) genBlock.el.after(v.gen); else v.blocksEl.append(v.gen);
      }
      v.genLine.remove();
      v.bar.remove();
      while (v.frames.length > imgs.length) { const f = v.frames.pop(); f.el.remove(); }
      const square = T.params && T.params.mode === 'icon';
      while (v.frames.length < imgs.length) {  // o cérebro pode devolver mais imagens do que o pedido
        const f = { el: h('div.frame' + (square ? '.square' : '')), sk: h('div.skel.skeleton'), pv: h('img.pv', { alt: '' }), fin: h('img.final', { alt: '' }) };
        f.el.append(f.sk, f.pv, f.fin);
        v.frames.push(f);
        v.shots.append(f.el);
      }
      const n = imgs.length;
      v.shots.style.setProperty('--cols', square ? Math.min(n, 4) : (n === 1 ? 1 : n === 3 ? 3 : 2));
      imgs.forEach((img, i) => {
        const f = v.frames[i];
        if (!f) return;
        f.el.dataset.img = img.id;
        f.el.classList.add('selectable');
        f.el.tabIndex = 0;
        f.el.setAttribute('title', t('composer.editing_hint'));
        if (st.ctxImage && st.ctxImage.id === img.id) f.el.classList.add('selected');
        f.el.onclick = (e) => { if (e.target.closest('.shot-bar')) return; selectImage(T, i); };
        f.el.ondblclick = (e) => { if (e.target.closest('.shot-bar')) return; openFromTurn(T, i, f.el); };
        f.el.onkeydown = (e) => { if (e.key === 'Enter') selectImage(T, i); if (e.key === ' ') { e.preventDefault(); openFromTurn(T, i, f.el); } };
        const show = () => { f.fin.classList.add('on'); setTimeout(() => { f.sk.classList.remove('skeleton'); f.pv.remove(); }, 650); };
        f.fin.onload = () => (instant ? show() : setTimeout(show, i * 80));
        f.fin.src = img.url;
        if (instant) { f.fin.style.transition = 'none'; requestAnimationFrame(() => (f.fin.style.transition = '')); }
        const tag = f.el.querySelector('.ab-tag');
        if (img.label) {
          const nt = h('span.ab-tag', h('b', img.label), img.changes ? h('span', img.changes) : null);
          if (tag) tag.replaceWith(nt); else f.el.append(nt);
        } else if (tag) tag.remove();
        App.$$('.shot-bar, .size-tag, .sel-badge', f.el).forEach((n) => n.remove());
        f.el.append(
          h('span.size-tag', img.width && img.height ? img.width + 'x' + img.height : (T.params.size || []).join('x')),
          h('span.sel-badge', icon('pencil'), t('composer.editing')),
          h('div.shot-bar',
            shotBtn('expand', t('turn.expand'), () => openFromTurn(T, i, f.el)),
            shotBtn('pencil', t('turn.edit_this'), () => selectImage(T, i)),
            shotBtn('download', t('turn.save_as'), () => saveAs(img)),
            shotBtn('copy', t('turn.copy'), () => copyImg(img)),
            shotBtn('folder', t('turn.reveal'), () => api.call('open_path', { path: img.path, reveal: true }))));
      });
    } else if (v.gen) { v.gen.remove(); v.gen = null; v.frames = []; }

    const total = T.elapsed != null ? T.elapsed : (T.finished && T.started ? (new Date(T.finished) - new Date(T.started)) / 1000 : 0);
    const promptBox = h('div.prompt-used', { hidden: true }, T.prompt_used || '');
    const disclose = h('button.disclose', { 'aria-expanded': 'false', onclick: () => { const open = promptBox.hidden; promptBox.hidden = !open; disclose.setAttribute('aria-expanded', String(open)); } }, icon('right'), t('turn.prompt_used'));
    const seedBtn = T.seed != null ? h('button', { 'data-tip': t('turn.copy'), onclick: async () => { await App.copyText(String(T.seed)); App.toast(t('turn.seed_copied'), { kind: 'ok' }); } }, t('turn.seed', { seed: T.seed })) : null;
    v.tail.replaceChildren(
      h('div.r-meta', h('span', t('turn.done', { time: App.fmtDuration(total) })), seedBtn, T.prompt_used ? disclose : null),
      promptBox,
      imgs.length ? h('div.r-actions',
        h('button.btn.btn-sm', { onclick: () => rerun(T, 'again') }, icon('shuffle'), t('turn.more_variations')),
        T.seed != null ? h('button.btn.btn-sm', { onclick: () => rerun(T, 'same_seed') }, icon('redo'), t('turn.same_seed')) : null,
        h('button.btn.btn-sm', { onclick: () => saveAll(imgs) }, icon('download'), t('turn.save_all')),
        h('button.btn.btn-sm', { onclick: () => api.call('open_path', { path: imgs[0].path, reveal: true }) }, icon('folder'), t('turn.open_folder'))) : null);
    if (!instant) v.tail.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 260 });
  }
  function shotBtn(ic, label, fn) {
    return h('button.btn.btn-icon.btn-sm', { 'aria-label': label, 'data-tip': label, onclick: (e) => { e.stopPropagation(); fn(); } }, icon(ic));
  }
  async function copyImg(img) {
    const ok = await App.copyImage(img.url, img.path);
    App.toast(ok ? t('turn.copied') : t('turn.copy_failed'), { kind: ok ? 'ok' : 'danger' });
  }
  async function saveAs(img) {
    try {
      const r = await api.call('save_image_as', { path: img.path });
      if (r && r.saved) App.toast(t('turn.saved', { path: r.saved }), { kind: 'ok', action: { label: t('turn.show'), run: () => api.call('open_path', { path: r.saved, reveal: true }) } });
    } catch (e) {
      if (e.code === 'no_dialog') { const a = h('a', { href: img.url, download: (img.path || 'thumbnail.png').split(/[\\/]/).pop() }); document.body.append(a); a.click(); a.remove(); }
      else App.toast(e.message, { kind: 'danger' });
    }
  }
  async function saveAll(imgs) {
    try {
      const r = await api.call('save_images', { paths: imgs.map((i) => i.path) });
      if (r && r.saved) App.toast(t('turn.saved_n', { n: imgs.length, path: r.saved }), { kind: 'ok', action: { label: t('turn.show'), run: () => api.call('open_path', { path: r.saved }) } });
    } catch (e) {
      if (e.code === 'no_dialog') imgs.forEach((img) => saveAs(img)); else App.toast(e.message, { kind: 'danger' });
    }
  }
  function renderError(v) {
    const T = v.turn;
    setGlyph(v, 'err');
    if (v.gen) { v.gen.remove(); v.gen = null; v.frames = []; }
    const err = T.error || {};
    const detail = err.detail ? h('div.r-detail', { hidden: true }, err.detail) : null;
    v.tail.replaceChildren(
      h('div.r-line', h('span.r-err', err.message || t('turn.error'))),
      detail,
      h('div.r-actions',
        h('button.btn.btn-sm', { onclick: () => rerun(T, 'again') }, icon('redo'), t('turn.retry')),
        detail ? h('button.btn.btn-sm', { onclick: () => { detail.hidden = !detail.hidden; } }, icon('file'), t('turn.details')) : null));
  }
  function tick() {
    const now = Date.now();
    st.views.forEach((v) => {
      const row = v.liveRow || v.startRow;
      if (!row || !row.isConnected || v.turn.state !== 'running') return;
      const t0 = v.turn.started || v.turn.created;
      const el = row.querySelector('.r-time');
      if (el && t0) el.textContent = App.fmtClock((now - new Date(t0).getTime()) / 1000);
    });
  }

  /* ======================= Lightbox ======================= */
  function sessionImages() {
    const list = [];
    st.cur.turns.forEach((T0) => {
      const T = latestOf(T0);
      if (T.state !== 'done') return;
      (T.images || []).forEach((img, i) => list.push({ url: img.url, path: img.path, w: img.width, h: img.height, mode: T.params.mode, seed: img.seed != null ? img.seed : T.seed, label: img.label, changes: img.changes, turn: T, index: i, img }));
    });
    return list;
  }
  function openFromTurn(T, i, frameEl) {
    const list = sessionImages();
    const idx = list.findIndex((x) => x.turn.id === T.id && x.index === i);
    openLightbox(list, Math.max(0, idx), frameEl);
  }
  function openLightbox(list, idx, fromEl) {
    if (st.lb) return;
    const lb = { list, idx, view: 'full' };
    st.lb = lb;
    const img = h('img.lb-img', { alt: '' });
    const stage = h('div.lb-stage');
    const count = h('span.lb-count');
    const viewSeg = App.segmented([{ value: 'full', label: t('viewer.full') }, { value: 'small', label: t('viewer.small') }], 'full', (v) => { lb.view = v; show(false); });
    const prev = h('button.btn.btn-icon.lb-nav.prev', { 'aria-label': t('viewer.prev'), onclick: () => go(-1) }, icon('left'));
    const next = h('button.btn.btn-icon.lb-nav.next', { 'aria-label': t('viewer.next'), onclick: () => go(1) }, icon('right'));
    const bottom = h('div.lb-bottom');
    const root = h('div.lb', { role: 'dialog', 'aria-label': t('turn.expand') },
      h('div.lb-top', count, h('span.spacer'), viewSeg, h('span.spacer'), h('button.btn.btn-icon', { 'aria-label': t('viewer.close'), onclick: () => close() }, icon('x'))),
      stage, bottom);
    stage.addEventListener('click', (e) => { if (e.target === stage) close(); });
    document.body.append(root);
    const cur = () => lb.list[lb.idx];
    function show(first) {
      const it = cur();
      count.textContent = (lb.list.length > 1 ? t('viewer.of', { i: lb.idx + 1, n: lb.list.length }) : '') + (it.label ? '   ' + t('turn.variant', { label: it.label }) + (it.changes ? ': ' + it.changes : '') : '');
      prev.hidden = next.hidden = lb.list.length < 2;
      stage.replaceChildren();
      if (lb.view === 'small') stage.append(smallView(it));
      else {
        stage.append(img, prev, next);
        img.src = it.url;
        if (!first) img.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 200, easing: 'ease-out' });
      }
      bottom.replaceChildren(
        it.turn ? h('button.btn.btn-sm', { onclick: () => { close(); selectImage(it.turn, it.index); } }, icon('pencil'), t('turn.edit_this')) : null,
        it.path ? h('button.btn.btn-sm', { onclick: () => saveAs({ url: it.url, path: it.path }) }, icon('download'), t('turn.save_as')) : null,
        h('button.btn.btn-sm', { onclick: () => copyImg({ url: it.url, path: it.path }) }, icon('copy'), t('turn.copy')),
        it.path ? h('button.btn.btn-sm', { onclick: () => api.call('open_path', { path: it.path, reveal: true }) }, icon('folder'), t('turn.reveal')) : null,
        it.seed != null ? h('span.lb-count', { style: { marginLeft: '8px' } }, t('turn.seed', { seed: it.seed })) : null);
    }
    function go(d) { if (lb.list.length < 2) return; lb.idx = (lb.idx + d + lb.list.length) % lb.list.length; show(false); }
    async function close() {
      if (!st.lb) return;
      st.lb = null;
      document.removeEventListener('keydown', onKey, true);
      root.classList.remove('on');
      const it = cur();
      const target = it && it.img ? App.$(`.frame[data-img="${CSS.escape(it.img.id)}"]`, els.thread) : fromEl;
      if (lb.view === 'full' && target && img.isConnected) {
        const a = img.getBoundingClientRect(), b = target.getBoundingClientRect();
        await img.animate([{ transform: 'none' }, { transform: `translate(${b.left - a.left}px, ${b.top - a.top}px) scale(${b.width / a.width}, ${b.height / a.height})`, opacity: 0.6 }],
          { duration: 260, easing: 'cubic-bezier(.4,0,.2,1)', fill: 'forwards' }).finished.catch(() => {});
      } else await App.wait(200);
      root.remove();
    }
    function onKey(e) {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(); }
      else if (e.key === 'ArrowLeft') { e.preventDefault(); go(-1); }
      else if (e.key === 'ArrowRight') { e.preventDefault(); go(1); }
    }
    document.addEventListener('keydown', onKey, true);
    show(true);
    requestAnimationFrame(() => {
      root.classList.add('on');
      if (!fromEl) return;
      const zoom = () => {
        const a = img.getBoundingClientRect(), b = fromEl.getBoundingClientRect();
        if (!a.width) return;
        img.animate([{ transform: `translate(${b.left - a.left}px, ${b.top - a.top}px) scale(${b.width / a.width}, ${b.height / a.height})` }, { transform: 'none' }], { duration: 340, easing: 'cubic-bezier(.16,1,.3,1)' });
      };
      if (img.complete && img.naturalWidth) zoom(); else img.addEventListener('load', zoom, { once: true });
    });
  }
  function smallView(it) {
    const isIcon = it.mode === 'icon' || (it.w && it.w === it.h);
    const tile = (w, hgt, mine) => h('div.lb-tile' + (mine ? '.mine' : ''),
      mine ? h('img', { src: it.url, alt: '', style: { width: w + 'px', height: hgt + 'px' } }) : h('div.ph', { style: { width: w + 'px', height: hgt + 'px' } }), h('div.l1'), h('div.l2'));
    const row = (w, hgt, n, at) => h('div.lb-row', Array.from({ length: n }, (_, i) => tile(w, hgt, i === at)));
    const wrap = h('div.lb-small', h('div.lb-small-note', t('viewer.small_note')));
    if (isIcon) wrap.append(row(150, 150, 5, 2), h('div.lb-size', '150 px'), row(100, 100, 7, 3), h('div.lb-size', '100 px'));
    else wrap.append(row(384, 216, 3, 1), h('div.lb-size', '384 px'), row(256, 144, 4, 1), h('div.lb-size', '256 px'));
    return wrap;
  }

  /* ======================= Settings ======================= */
  async function openSettings() {
    let s = st.status;
    try { s = await api.call('status'); setStatus(s); } catch (_) {}
    try { st.loras = await api.call('loras_list'); } catch (_) {}
    const checks = (s.engine && s.engine.checks) || {};
    const line = (key, label) => {
      const c = checks[key] || {};
      return h('div.checkline', h('span.dot' + (c.ok ? '.ok' : '.danger')), h('div', h('div', label + ': ' + (c.ok ? t('settings.ok') : t('settings.missing'))), c.path ? h('span.path', c.path) : null));
    };
    const modeSeg = App.segmented(
      [{ value: 'auto', label: t('settings.mode_auto') }, { value: 'real', label: t('settings.mode_real') }, { value: 'demo', label: t('settings.mode_demo') }],
      (s.settings && s.settings.engine_mode) || 'auto',
      async (v) => { await api.call('settings_set', { engine_mode: v }); setStatus(await api.call('status')); });
    const sw = (key, title, desc) => {
      const b = h('button.switch', { role: 'switch', 'aria-checked': String(!!(s.settings || {})[key]), 'aria-label': title, onclick: async () => {
        const on = b.getAttribute('aria-checked') !== 'true';
        b.setAttribute('aria-checked', String(on));
        await api.call('settings_set', { [key]: on });
      } });
      return h('div.switch-row', h('div.sw-t', h('div.sw-title', title), h('div.sw-desc', desc)), b);
    };
    const loraList = h('div.loras');
    const loraRow = (val, name, meta) => h('button.lora', { role: 'radio', 'aria-checked': String((st.loras.active || null) === val), onclick: async () => { await api.call('settings_set', { active_lora: val }); st.loras.active = val; renderDockNote(); renderLoras(); } },
      h('span.radio'), h('span.ln-name', name), h('span.ln-meta', meta), h('span.ln-active', t('training.lora_active')));
    const renderLoras = () => loraList.replaceChildren(loraRow(null, t('settings.lora_none'), ''), ...st.loras.items.map((l) => loraRow(l.name, l.name, App.fmtBytes(l.size) + '  ' + App.fmtDate(l.modified))));
    renderLoras();
    const paths = s.paths || {};
    const pathLine = (label, p) => h('div.pathline', h('div.pl-t', h('div.pl-label', label), h('div.pl-path', { title: p || '' }, p || '')), p ? h('button.btn.btn-sm.btn-secondary', { onclick: () => api.call('open_path', { path: p }).catch((e) => App.toast(e.message)) }, t('settings.open')) : null);
    const sheet = App.sheet(t('settings.title'), [
      h('section.sheet-sec', h('h3', t('settings.engine')), modeSeg, h('p.desc', t('settings.mode_auto_desc')),
        h('div', { style: { marginTop: '14px' } }, line('python', t('settings.check_python')), line('brain', t('settings.check_brain')), line('engine', t('settings.check_engine')), line('model', t('settings.check_model')), line('weights', t('settings.check_weights'))),
        h('div', { style: { marginTop: '10px' } }, h('button.btn.btn-sm.btn-secondary', { onclick: async () => { setStatus(await api.call('recheck')); sheet.close(); openSettings(); } }, icon('redo'), t('settings.recheck')))),
      h('section.sheet-sec', h('h3', t('settings.behavior')), sw('web_search', t('settings.web_search'), t('settings.web_search_desc')), sw('notify', t('settings.notify'), t('settings.notify_desc'))),
      h('section.sheet-sec', h('h3', t('settings.lora')), loraList, h('p.desc', t('settings.lora_desc'))),
      h('section.sheet-sec', h('h3', t('settings.folders')), pathLine(t('settings.outputs'), paths.outputs), pathLine(t('settings.appdata'), paths.appdata), pathLine(t('settings.project'), paths.project)),
      h('section.sheet-sec', h('p.desc', t('settings.version', { v: s.version || '0.2.0' }))),
    ]);
  }
  function openShortcuts() {
    const rows = [
      [t('shortcuts.send'), ['Enter']], [t('shortcuts.newline'), ['Shift', 'Enter']], [t('shortcuts.stop'), ['Esc']],
      [t('shortcuts.new_chat'), ['Ctrl', 'N']], [t('shortcuts.search'), ['Ctrl', 'K']], [t('shortcuts.sidebar'), ['Ctrl', 'B']],
      [t('shortcuts.attach'), ['Ctrl', 'U']], [t('shortcuts.focus'), ['Ctrl', 'L']], [t('shortcuts.thumbnail'), ['Ctrl', '1']], [t('shortcuts.icon'), ['Ctrl', '2']],
      [t('shortcuts.effort'), ['Ctrl', 'E']], [t('shortcuts.ab'), ['Ctrl', 'Shift', 'A']], [t('shortcuts.variations'), ['Ctrl', 'Shift', 'V']],
      [t('shortcuts.settings'), ['Ctrl', ',']], [t('shortcuts.list'), ['Ctrl', '/']],
    ];
    App.modal(t('shortcuts.title'), h('div.keys', rows.map(([l, ks]) => [h('span', l), h('span.k', ks.map((k) => h('kbd', k)))])), []);
  }

  /* ======================= Keyboard ======================= */
  function lastDone() {
    for (let i = st.cur.turns.length - 1; i >= 0; i--) { const T = latestOf(st.cur.turns[i]); if (T.state === 'done') return T; }
    return null;
  }
  function bindKeys() {
    window.addEventListener('keydown', (e) => {
      if (st.lb || document.querySelector('.modal-wrap, .sheet')) return;
      const k = e.key.toLowerCase();
      const ctrl = e.ctrlKey || e.metaKey;
      if (ctrl && !e.shiftKey && k === 'n') { e.preventDefault(); newChat(true); }
      else if (ctrl && k === 'k') { e.preventDefault(); if (els.app.classList.contains('sb-collapsed')) toggleSidebar(); els.search.focus(); els.search.select(); }
      else if (ctrl && k === 'b') { e.preventDefault(); toggleSidebar(); }
      else if (ctrl && k === 'u') { e.preventDefault(); pickAttachments(); }
      else if (ctrl && k === 'l') { e.preventDefault(); els.input.focus(); }
      else if (ctrl && k === '1') { e.preventDefault(); setMode('thumbnail', true); }
      else if (ctrl && k === '2') { e.preventDefault(); setMode('icon', true); }
      else if (ctrl && !e.shiftKey && k === 'e') { e.preventDefault(); setEffort(EFFORTS[(EFFORTS.indexOf(st.comp.effort) + 1) % EFFORTS.length]); }
      else if (ctrl && e.shiftKey && k === 'a') { e.preventDefault(); setAb(!st.comp.ab); }
      else if (ctrl && e.shiftKey && k === 'v' && !els.input.value) { e.preventDefault(); const T = lastDone(); if (T) rerun(T, 'again'); }
      else if (ctrl && k === ',') { e.preventDefault(); openSettings(); }
      else if (ctrl && (k === '/' || k === ';')) { e.preventDefault(); openShortcuts(); }
      else if (e.key === 'Escape' && !App.isMenuOpen()) {
        const r = runningTurn();
        if (r) { e.preventDefault(); cancelTurn(r.id); }
        else if (st.ctxImage && !els.input.value) setContext(null);
      }
      else if (!ctrl && !e.altKey && e.key.length === 1 && !App.isTyping(e)) els.input.focus();
    });
  }
})();
