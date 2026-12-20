/* Thumbnail AI: Estúdio de treino (Referências + Treino). */
(() => {
  'use strict';
  const App = window.App;
  const { h, t, tn, icon } = App;
  const S = (App.Studio = {});

  let api;
  const st = {
    status: null,
    page: 'refs',
    tab: 'library',
    lib: { items: [], root_exists: true, root: '' },
    filter: { kind: 'all', tiers: new Set(), q: '' },
    staged: [],
    rules: { items: [], cur: null, text: '', saved: '', dirty: {} },
    job: null,
    log: [],
    follow: true,
    ds: { kinds: new Set(['thumbnail', 'icon']), tiers: new Set(['alto', 'user']) },
    profile: 'local-8gb',
    loras: { items: [], active: null },
    detail: null,
  };
  const els = {};
  const TIERS = ['alto', 'medio', 'baixo', 'user'];

  S.boot = async (root) => {
    api = App.connect();
    await App.loadStrings();
    document.title = t('app.studio') + '  ·  ' + t('app.name');
    buildShell(root);
    bindEvents();
    bindKeys();
    App.dropOverlay(t('drop.studio'), (files) => { go('refs', 'add'); stageFiles(files); }, () => !document.querySelector('.sheet, .modal-wrap'));
    try {
      const [status, lib, loras, job] = await Promise.all([api.call('status'), api.call('library_list'), api.call('loras_list'), api.call('train_state')]);
      setStatus(status);
      st.lib = lib;
      st.loras = loras;
      if (job && job.job) { st.job = job.job; st.log = job.job.log || []; }
    } catch (e) { App.toast(e.message, { kind: 'danger' }); }
    go('refs', 'library', true);
    setInterval(tick, 500);
  };

  /* ======================= Shell ======================= */
  function buildShell(root) {
    els.status = h('button.sb-status', { onclick: () => go('train') }, h('span.dot'), h('span', t('engine.checking')));
    els.navRefs = h('button.sb-item', { onclick: () => go('refs') }, icon('grid'), h('span.sb-title', t('nav.references')), h('span.count'));
    els.navTrain = h('button.sb-item', { onclick: () => go('train') }, icon('layers'), h('span.sb-title', t('nav.training')), h('span.dot', { hidden: true }));
    const sidebar = h('aside.sidebar', h('div.sb-inner',
      h('div.brand', App.brandMark(), h('div', h('div.brand-name', t('app.name')), h('div.brand-sub', t('app.studio')))),
      h('nav.sb-nav', els.navRefs, els.navTrain),
      h('div', { style: { flex: '1' } }),
      h('div.sb-foot', els.status,
        h('button.sb-item', { onclick: () => api.call('open_window', { app: 'gerador' }) }, icon('chat'), h('span.sb-title', t('nav.open_gerador'))))));
    els.page = h('div.page');
    els.app = h('div.app', sidebar, h('main.main', els.page));
    root.replaceChildren(els.app);
  }
  function setStatus(s) {
    st.status = s;
    const tr = s.trainer || {};
    const demo = s.train_mode === 'demo';
    const busy = st.job && st.job.state === 'running';
    els.status.replaceChildren(h('span.dot' + (busy ? '.busy' : demo ? '.warn' : tr.state === 'ready' ? '.ok' : '.danger')),
      h('span', busy ? (st.job.kind === 'dataset' ? t('training.building') : t('training.title')) : demo ? t('engine.demo') : tr.state === 'ready' ? t('engine.ready') : t('engine.missing')));
  }
  function go(page, tab, first) {
    const changed = page !== st.page || first;
    st.page = page;
    if (tab) st.tab = tab;
    els.navRefs.classList.toggle('active', page === 'refs');
    els.navTrain.classList.toggle('active', page === 'train');
    els.navRefs.querySelector('.count').textContent = st.lib.items.length || '';
    if (changed) {
      els.page.classList.remove('enter');
      void els.page.offsetWidth;
      els.page.classList.add('enter');
      els.page.scrollTop = 0;
    }
    els.tabRight = null;
    if (page === 'refs') renderRefs(); else renderTrain();
  }

  /* ======================= Referências ======================= */
  function renderRefs() {
    const head = h('div.page-head', h('div', h('h1', t('studio.refs_title')), h('p', t('studio.refs_subtitle'))), h('span.spacer'),
      h('button.btn.btn-secondary', { onclick: () => { go('refs', 'add'); } }, icon('upload'), t('studio.add_first')));
    const tabs = [['library', t('studio.tab_library'), st.lib.items.length], ['add', t('studio.tab_add'), st.staged.length || ''], ['rules', t('studio.tab_rules'), '']];
    const ind = h('span.tabs-ind');
    const tabBtns = tabs.map(([k, label, c]) => h('button', { role: 'tab', 'aria-selected': String(st.tab === k), onclick: () => { st.tab = k; renderRefs(); } }, label, c !== '' ? h('span.count', String(c)) : null));
    els.tabRight = h('div.tabs-right');
    const tabBar = h('div.tabs', { role: 'tablist' }, tabBtns, ind, els.tabRight);
    els.tabBody = h('div');
    els.page.replaceChildren(h('div.page-in', head, tabBar, els.tabBody));
    requestAnimationFrame(() => {
      const b = tabBtns[tabs.findIndex((x) => x[0] === st.tab)];
      const prev = els.lastInd || { x: b.offsetLeft, w: b.offsetWidth };
      ind.style.transition = 'none';
      ind.style.width = prev.w + 'px';
      ind.style.transform = `translateX(${prev.x}px)`;
      void ind.offsetWidth;
      ind.style.transition = '';
      ind.style.width = b.offsetWidth + 'px';
      ind.style.transform = `translateX(${b.offsetLeft}px)`;
      els.lastInd = { x: b.offsetLeft, w: b.offsetWidth };
    });
    if (st.tab === 'library') renderLibrary();
    else if (st.tab === 'add') renderAdd();
    else renderRules();
  }

  /* ---------- Biblioteca ---------- */
  function renderLibrary() {
    const kindSeg = App.segmented([{ value: 'all', label: t('studio.filter_all') }, { value: 'thumbnail', label: t('studio.filter_thumbs') }, { value: 'icon', label: t('studio.filter_icons') }, { value: 'character', label: t('studio.filter_chars') }],
      st.filter.kind, (v) => { st.filter.kind = v; renderGrid(true); });
    const tierChips = TIERS.map((k) => h('button.chipf', { 'aria-pressed': String(st.filter.tiers.has(k)), onclick: (e) => {
      st.filter.tiers.has(k) ? st.filter.tiers.delete(k) : st.filter.tiers.add(k);
      e.currentTarget.setAttribute('aria-pressed', String(st.filter.tiers.has(k)));
      renderGrid(true);
    } }, h('span.tier.tier-' + k), t('studio.tier_' + k)));
    els.search = h('input.field', { placeholder: t('studio.search'), value: st.filter.q, 'aria-label': t('studio.search') });
    let deb;
    els.search.addEventListener('input', () => { clearTimeout(deb); deb = setTimeout(() => { st.filter.q = els.search.value.trim().toLowerCase(); renderGrid(true); }, 120); });
    els.search.addEventListener('keydown', (e) => { if (e.key === 'Escape') { els.search.value = ''; st.filter.q = ''; renderGrid(true); els.search.blur(); } });
    els.grid = h('div');
    els.tabRight.replaceChildren(h('div.search', icon('search'), els.search, h('kbd', '/')));
    els.tabBody.replaceChildren(
      h('div.filters', kindSeg, h('span.sep', { style: { width: '8px' } }), tierChips),
      els.grid);
    renderGrid(false);
  }
  function filtered() {
    const f = st.filter;
    return st.lib.items.filter((it) => {
      if (f.kind !== 'all' && it.kind !== f.kind) return false;
      if (f.tiers.size && it.kind !== 'character' && !f.tiers.has(it.tier)) return false;
      if (f.q) {
        const hay = [(it.game && it.game.name) || '', it.caption || '', (it.tags || []).join(' '), it.notes || '', it.id].join(' ').toLowerCase();
        if (!hay.includes(f.q)) return false;
      }
      return true;
    });
  }
  function renderGrid(animate) {
    if (!els.grid) return;
    if (!st.lib.root_exists) {
      els.grid.replaceChildren(h('div.empty-block', h('h3', t('errors.refs_missing')), h('p', t('studio.no_refs_dir', { path: st.lib.root || 'References' }))));
      return;
    }
    if (!st.lib.items.length) {
      els.grid.replaceChildren(h('div.empty-block', h('h3', t('studio.empty_title')), h('p', t('studio.empty_body')),
        h('button.btn.btn-primary', { onclick: () => go('refs', 'add') }, icon('upload'), t('studio.add_first'))));
      return;
    }
    const items = filtered();
    if (!items.length) { els.grid.replaceChildren(h('div.empty-block', h('p', { style: { margin: 0 } }, t('studio.no_results')))); return; }
    if (animate) st.limit = {};
    const thumbs = items.filter((i) => i.kind === 'thumbnail' || !i.kind);
    const icons = items.filter((i) => i.kind === 'icon');
    const chars = items.filter((i) => i.kind === 'character');
    let n = 0;
    const PAGE = 96;
    st.limit = st.limit || {};
    const sec = (title, list, isIcon) => {
      const key = title;
      const lim = st.limit[key] || PAGE;
      const grid = h('div.lib-grid' + (isIcon ? '.icons' : ''), list.slice(0, lim).map((it) => card(it, n++)));
      const rest = list.length - lim;
      const more = rest > 0 ? h('button.btn.btn-secondary', { style: { marginTop: '16px' }, onclick: (e) => {
        st.limit[key] = lim + PAGE;
        const next = list.slice(lim, lim + PAGE).map((it, i) => card(it, i));
        grid.append(...next);
        const left = list.length - st.limit[key];
        if (left > 0) e.currentTarget.textContent = t('studio.show_more', { n: Math.min(PAGE, left) }); else e.currentTarget.remove();
      } }, t('studio.show_more', { n: Math.min(PAGE, rest) })) : null;
      return h('section.lib-section', h('h2', title, h('span.count', String(list.length))), grid, more);
    };
    els.grid.replaceChildren(
      thumbs.length ? sec(t('studio.section_thumbs'), thumbs, false) : null,
      icons.length ? sec(t('studio.section_icons'), icons, true) : null,
      chars.length ? sec(t('studio.section_chars'), chars, true) : null);
  }
  function card(it, i) {
    const img = h('img', { alt: '', loading: 'lazy', decoding: 'async' });
    const frame = h('div.cf.skeleton', img);
    img.onload = () => { img.classList.add('on'); frame.classList.remove('skeleton'); };
    img.src = it.thumb_url || it.url;
    const c = h('button.card' + (it.kind === 'icon' || it.kind === 'character' ? '.icon' : '') + (i < 16 ? '.enter' : '') + (st.detail === it.id ? '.selected' : ''), { 'data-id': it.id, onclick: () => openDetail(it) },
      frame,
      h('div.cm', h('span.cn', (it.game && it.game.name) || it.id), it.kind === 'character' ? h('span.tier.tier-user', t('studio.character')) : h('span.tier.tier-' + (it.tier || 'medio'), t('studio.tier_' + (it.tier || 'medio')))));
    if (i < 16) c.style.animationDelay = Math.min(i, 12) * 30 + 'ms';
    return c;
  }
  function openDetail(it) {
    st.detail = it.id;
    App.$$('.card', els.grid).forEach((c) => c.classList.toggle('selected', c.dataset.id === it.id));
    const saveState = h('span.save-state');
    const flash = (ok) => { saveState.className = 'save-state' + (ok ? ' ok' : ''); saveState.replaceChildren(ok ? icon('check') : null, ok ? t('studio.saved') : t('studio.saving')); };
    const update = async (patch) => {
      flash(false);
      try {
        const res = await api.call('library_update', Object.assign({ id: it.id }, patch));
        Object.assign(it, res || patch);
        flash(true);
        const cardEl = App.$(`.card[data-id="${CSS.escape(it.id)}"] .tier`, els.grid);
        if (cardEl) { cardEl.className = 'tier tier-' + it.tier; cardEl.textContent = t('studio.tier_' + it.tier); }
      } catch (e) { App.toast(t('errors.save_failed'), { kind: 'danger' }); saveState.replaceChildren(); }
    };
    const tierSeg = App.segmented(TIERS.map((k) => ({ value: k, label: t('studio.tier_' + k) })), it.tier || 'medio', (v) => update({ tier: v }));
    const notes = h('textarea.field', { rows: 4, placeholder: t('studio.notes_placeholder') });
    notes.value = it.notes || '';
    let deb;
    notes.addEventListener('input', () => { clearTimeout(deb); flash(false); deb = setTimeout(() => update({ notes: notes.value }), 600); });
    const m = it.metrics || {};
    const metrics = [];
    if (m.playing) metrics.push(h('div.metric', h('b', App.fmtNum(m.playing)), h('span', t('studio.playing'))));
    if (m.visits) metrics.push(h('div.metric', h('b', App.fmtNum(m.visits)), h('span', t('studio.visits'))));
    if (m.rank) metrics.push(h('div.metric', h('b', '#' + m.rank), h('span', t('studio.rank'))));
    const body = h('div',
      h('img.d-img', { src: it.url, alt: '' }),
      h('div.d-title', (it.game && it.game.name) || it.id),
      h('div.d-src', [it.source === 'user' ? t('studio.source_user') : it.source === 'roblox-low' ? t('studio.source_low') : it.source === 'roblox-official' ? t('studio.source_official') : t('studio.source_top'), it.game && it.game.genre, it.width && it.height ? it.width + 'x' + it.height : null].filter(Boolean).join('  ·  ')),
      it.exclude_from_training ? h('div.d-src', { style: { color: 'var(--warn)', marginTop: '6px' } }, t('studio.excluded', { reason: it.exclude_reason || '' })) : null,
      metrics.length ? h('div.metrics', metrics) : null,
      it.readonly ? null : h('div.d-sec', h('div.label', t('studio.tier')), tierSeg),
      it.caption ? h('div.d-sec', h('div.label', t('studio.caption')), h('div.d-caption', it.caption)) : null,
      it.tags && it.tags.length ? h('div.d-sec', h('div.label', t('studio.tags')), h('div.taglist', it.tags.map((x) => h('span', x)))) : null,
      it.readonly ? (it.notes ? h('div.d-sec', h('div.d-caption', it.notes)) : null) : h('div.d-sec', h('div.label', { style: { display: 'flex', justifyContent: 'space-between' } }, h('span', t('studio.notes')), saveState), notes),
      it.path ? h('div.d-sec', h('button.btn.btn-sm.btn-secondary', { onclick: () => api.call('open_path', { path: it.path, reveal: true }) }, icon('folder'), t('turn.reveal'))) : null);
    if (st.sheet) st.sheet.remove();
    App.$$('.sheet, .scrim').forEach((n) => n.remove());
    st.sheet = App.sheet((it.game && it.game.name) || it.id, body, { cls: 'detail', onClose: () => { st.detail = null; st.sheet = null; App.$$('.card.selected').forEach((c) => c.classList.remove('selected')); } });
  }

  /* ---------- Adicionar ---------- */
  function renderAdd() {
    const zone = h('div.dropzone', icon('upload'), h('h3', t('studio.drop_title')),
      h('p', t('studio.drop_body') + ' ', h('button.link', { onclick: async () => stageFiles(await App.pickFiles('image/png,image/jpeg,image/webp', true)) }, t('studio.drop_pick'))),
      h('p', { style: { marginTop: '14px', color: 'var(--text-4)', fontSize: '12.5px' } }, t('studio.drop_note')));
    els.staged = h('div.staged');
    els.stActions = h('div.st-actions');
    els.tabBody.replaceChildren(zone, els.staged, els.stActions);
    st.staged.forEach((s) => els.staged.append(stagedRow(s)));
    renderStActions();
  }
  function stageFiles(files) {
    const imgs = files.filter(App.isImageFile);
    imgs.forEach((file) => {
      const s = { key: Math.random().toString(36).slice(2), file, name: file.name, url: URL.createObjectURL(file), kind: 'thumbnail', tier: 'alto', note: '', upload: null, w: 0, h: 0 };
      const probe = new Image();
      probe.onload = () => {
        s.w = probe.naturalWidth; s.h = probe.naturalHeight;
        s.kind = s.w / s.h > 1.25 ? 'thumbnail' : 'icon';
        const row = App.$(`.st-row[data-key="${s.key}"]`);
        if (row) row.replaceWith(stagedRow(s, true));
      };
      probe.src = s.url;
      s.upload = api.upload(file).catch(() => { App.toast(t('errors.upload_failed', { name: file.name }), { kind: 'danger' }); return null; });
      st.staged.push(s);
      if (els.staged && els.staged.isConnected) els.staged.append(stagedRow(s));
    });
    if (st.tab === 'add' && els.stActions && els.stActions.isConnected) renderStActions();
    updateTabCounts();
  }
  function stagedRow(s, noAnim) {
    const row = h('div.st-row', { 'data-key': s.key },
      h('img.st-img' + (s.kind === 'icon' ? '.sq' : ''), { src: s.url, alt: '' }),
      h('div.st-main',
        h('div.st-name', s.name, s.w ? h('span', s.w + 'x' + s.h) : null),
        h('div.st-ctl',
          App.segmented([{ value: 'thumbnail', label: t('composer.mode_thumbnail') }, { value: 'icon', label: t('composer.mode_icon') }], s.kind, (v) => {
            s.kind = v; row.querySelector('.st-img').classList.toggle('sq', v === 'icon');
          }),
          App.segmented([{ value: 'alto', label: t('studio.tier_alto') }, { value: 'baixo', label: t('studio.tier_baixo') }, { value: 'user', label: t('studio.tier_user') }], s.tier, (v) => { s.tier = v; })),
        (() => { const inp = h('input.field', { placeholder: t('studio.staged_note'), value: s.note }); inp.addEventListener('input', () => (s.note = inp.value)); return inp; })()),
      h('button.btn.btn-icon.btn-sm', { 'aria-label': t('composer.remove_attachment'), onclick: () => unstage(s.key) }, icon('x')));
    if (noAnim) row.style.animation = 'none';
    return row;
  }
  async function unstage(key) {
    const row = App.$(`.st-row[data-key="${key}"]`);
    if (row) { row.classList.add('leaving'); await App.wait(150); row.remove(); }
    st.staged = st.staged.filter((s) => s.key !== key);
    renderStActions();
    updateTabCounts();
  }
  function renderStActions() {
    if (!els.stActions) return;
    const n = st.staged.length;
    els.stActions.replaceChildren(
      n ? h('button.btn', { onclick: () => { st.staged = []; renderAdd(); updateTabCounts(); } }, t('studio.clear')) : null,
      n ? h('button.btn.btn-primary', { onclick: commitStaged }, icon('plus'), tn('studio.add_button', n)) : null);
  }
  function updateTabCounts() {
    const tabs = App.$$('.tabs button');
    if (tabs[1]) { const c = tabs[1].querySelector('.count'); const n = st.staged.length; if (c) c.textContent = n || ''; else if (n) tabs[1].append(h('span.count', String(n))); }
  }
  async function commitStaged() {
    const items = [];
    for (const s of st.staged) {
      const up = await s.upload;
      if (up) items.push({ upload_id: up.id, name: s.name, kind: s.kind, tier: s.tier, note: s.note });
    }
    if (!items.length) return;
    let res;
    try { res = await api.call('inbox_add', { items }); } catch (e) { App.toast(e.message, { kind: 'danger' }); return; }
    const rows = App.$$('.st-row', els.staged);
    rows.forEach((r, i) => { r.style.animationDelay = i * 30 + 'ms'; r.classList.add('leaving'); });
    await App.wait(160 + rows.length * 30);
    st.staged = [];
    renderAdd();
    updateTabCounts();
    App.toast(tn('studio.added', res.added) + (res.ingest === 'none' ? '. ' + t('studio.ingest_none') : ''), { kind: 'ok', ms: 4500 });
    if (res.library) { st.lib = res.library; }
  }

  /* ---------- Regras ---------- */
  async function renderRules() {
    els.rulesList = h('div.rules-list');
    els.editorHead = h('div.editor-head');
    els.editor = h('textarea', { spellcheck: 'false', placeholder: t('studio.rules_placeholder'), 'aria-label': t('studio.rules_title') });
    els.editor.addEventListener('input', () => { st.rules.text = els.editor.value; markDirty(); });
    els.tabBody.replaceChildren(h('div.rules', h('div', els.rulesList, h('button.btn.btn-sm', { style: { marginTop: '10px' }, onclick: newRule }, icon('plus'), t('studio.rules_new'))),
      h('div.editor', els.editorHead, els.editor)));
    try { st.rules.items = (await api.call('rules_list')).items || []; } catch (e) { st.rules.items = []; }
    if (!st.rules.cur && st.rules.items[0]) await loadRule(st.rules.items[0].name, true);
    else if (st.rules.cur) { els.editor.value = st.rules.text; }
    drawRulesList();
    drawEditorHead();
  }
  function ruleLabel(name) {
    const base = name.replace(/\.(md|txt)$/i, '');
    const k = 'studio.rules_label_' + base;
    const v = t(k);
    return v === k ? base : v;
  }
  function drawRulesList() {
    if (!els.rulesList) return;
    if (!st.rules.items.length) { els.rulesList.replaceChildren(h('div.sb-empty', t('studio.rules_empty'))); return; }
    els.rulesList.replaceChildren(...st.rules.items.map((r) => h('button.sb-item' + (r.name === st.rules.cur ? '.active' : ''), { onclick: () => loadRule(r.name) },
      h('span.rl-label', ruleLabel(r.name)), h('span.rl-file', r.name), st.rules.dirty[r.name] ? h('span.rl-dirty') : null)));
  }
  function drawEditorHead() {
    if (!els.editorHead) return;
    const dirty = st.rules.cur && st.rules.text !== st.rules.saved;
    els.editorHead.replaceChildren(h('span.ef', st.rules.cur || ''), h('span.spacer'),
      st.rules.cur ? h('span.save-state' + (dirty ? '' : '.ok'), dirty ? t('studio.rules_unsaved') : [icon('check'), t('studio.rules_saved')]) : null,
      st.rules.cur ? h('button.btn.btn-sm' + (dirty ? '.btn-primary' : ''), { disabled: !dirty, onclick: saveRule, 'data-tip': 'Ctrl+S', 'data-tip-pos': 'below' }, t('studio.rules_save')) : null);
  }
  function markDirty() {
    const was = !!st.rules.dirty[st.rules.cur];
    const now = st.rules.text !== st.rules.saved;
    st.rules.dirty[st.rules.cur] = now;
    if (was !== now) drawRulesList();
    drawEditorHead();
  }
  async function loadRule(name, silent) {
    if (st.rules.cur && st.rules.cur !== name && st.rules.text !== st.rules.saved) {
      const ok = await App.confirm(t('studio.rules_title'), t('studio.rules_discard', { name: st.rules.cur }), t('common.confirm'));
      if (!ok) return;
      st.rules.dirty[st.rules.cur] = false;
    }
    try {
      const r = await api.call('rules_read', { name });
      st.rules.cur = name; st.rules.text = r.text || ''; st.rules.saved = st.rules.text;
      if (els.editor) {
        els.editor.value = st.rules.text;
        if (!silent) els.editor.animate([{ opacity: 0.2 }, { opacity: 1 }], { duration: 200 });
      }
    } catch (e) { App.toast(e.message, { kind: 'danger' }); }
    drawRulesList();
    drawEditorHead();
  }
  async function saveRule() {
    if (!st.rules.cur) return;
    try {
      await api.call('rules_write', { name: st.rules.cur, text: st.rules.text });
      st.rules.saved = st.rules.text;
      st.rules.dirty[st.rules.cur] = false;
      drawRulesList();
      drawEditorHead();
    } catch (e) { App.toast(t('errors.save_failed'), { kind: 'danger' }); }
  }
  async function newRule() {
    const inp = h('input.field', { placeholder: 'minhas_regras.md' });
    const m = App.modal(t('studio.rules_new'), h('div', h('label.label', t('studio.rules_new_name')), inp, h('div', { style: { height: '18px' } })),
      [{ label: t('common.cancel'), value: null }, { label: t('studio.rules_new'), value: 'ok', primary: true }]);
    setTimeout(() => inp.focus(), 50);
    const v = await m.done;
    if (v !== 'ok') return;
    let name = inp.value.trim().replace(/[^\w\-. ]+/g, '').replace(/\s+/g, '_');
    if (!name) return;
    if (!/\.(md|txt)$/i.test(name)) name += '.md';
    try {
      await api.call('rules_create', { name });
      st.rules.items = (await api.call('rules_list')).items || [];
      await loadRule(name);
      els.editor.focus();
    } catch (e) { App.toast(e.message, { kind: 'danger' }); }
  }

  /* ======================= Treino ======================= */
  function libCount() {
    return st.lib.items.filter((it) => st.ds.kinds.has(it.kind) && st.ds.tiers.has(it.tier) && !it.exclude_from_training).length;
  }
  function renderTrain() {
    const demo = st.status && st.status.train_mode === 'demo';
    const check = (set, key, label, onChange) => h('button.check', { role: 'checkbox', 'aria-checked': String(set.has(key)), onclick: (e) => {
      set.has(key) ? set.delete(key) : set.add(key);
      e.currentTarget.setAttribute('aria-checked', String(set.has(key)));
      onChange && onChange();
    } }, h('span.box', icon('check')), label);
    els.dsCount = h('span.meta');
    const updCount = () => { els.dsCount.textContent = tn('training.dataset_count', libCount()); els.buildBtn.disabled = !st.ds.kinds.size || !st.ds.tiers.size || isRunning(); };
    els.buildBtn = h('button.btn.btn-secondary', { onclick: buildDataset }, t('training.build'));
    els.dsRun = h('div');
    const card1 = h('section.stepcard',
      h('div.stepcard-head', h('span.n', '1'), h('h2', t('training.step_dataset'))),
      h('div.row',
        h('div.grp', h('span.label', t('training.kinds')), h('div.opts', check(st.ds.kinds, 'thumbnail', t('composer.mode_thumbnail'), updCount), check(st.ds.kinds, 'icon', t('composer.mode_icon'), updCount))),
        h('div.grp', h('span.label', t('training.tiers')), h('div.opts', ['alto', 'medio', 'user'].map((k) => check(st.ds.tiers, k, t('studio.tier_' + k), updCount))))),
      h('div.note', t('training.tiers_note')),
      h('div.foot', els.buildBtn, els.dsCount),
      els.dsRun);

    const prof = (key, ic, title, desc) => h('button.profile', { role: 'radio', 'aria-checked': String(st.profile === key), onclick: () => {
      st.profile = key; App.$$('.profile').forEach((p) => p.setAttribute('aria-checked', String(p.dataset.k === st.profile)));
    }, 'data-k': key }, icon(ic), h('b', title), h('span', desc));
    els.trainBtn = h('button.btn.btn-primary');
    els.run = h('div.run');
    els.logBox = h('div.log');
    els.logBox.addEventListener('scroll', () => {
      const atEnd = els.logBox.scrollHeight - els.logBox.scrollTop - els.logBox.clientHeight < 24;
      if (atEnd !== st.follow) { st.follow = atEnd; els.followBtn.hidden = atEnd; }
    }, { passive: true });
    els.followBtn = h('button.btn.btn-sm', { hidden: true, onclick: () => { st.follow = true; els.followBtn.hidden = true; els.logBox.scrollTop = els.logBox.scrollHeight; } }, icon('down'), t('training.follow'));
    const card2 = h('section.stepcard',
      h('div.stepcard-head', h('span.n', '2'), h('h2', t('training.step_train'))),
      h('div.profiles', prof('local-8gb', 'chip', t('training.profile_local'), t('training.profile_local_desc')), prof('cloud', 'cloud', t('training.profile_cloud'), t('training.profile_cloud_desc'))),
      h('div.foot', els.trainBtn),
      els.run,
      h('div.log-head', h('span.label', t('training.log')), h('span.spacer'), els.followBtn),
      els.logBox);

    els.loraList = h('div.loras');
    const card3 = h('section.stepcard', h('div.stepcard-head', h('span.n', '3'), h('h2', t('training.step_lora'))), els.loraList);

    els.page.replaceChildren(h('div.page-in',
      h('div.page-head', h('div', h('h1', t('training.title')), h('p', t('training.subtitle')))),
      demo ? h('div.banner', { style: { marginTop: '-8px', marginBottom: '20px' } }, h('span.dot.warn'), h('span', t('engine.trainer_demo'))) : null,
      h('div.steps', card1, card2, card3)));
    updCount();
    drawJob();
    drawLog(true);
    drawLoras();
  }
  const isRunning = () => !!(st.job && (st.job.state === 'running' || st.job.state === 'queued'));
  async function buildDataset() {
    try {
      const r = await api.call('train_dataset', { kinds: [...st.ds.kinds], tiers: [...st.ds.tiers] });
      st.job = r.job; st.log = []; drawJob(); drawLog(true);
    } catch (e) { App.toast(e.message, { kind: 'danger' }); }
  }
  async function startTrain() {
    try {
      const r = await api.call('train_start', { profile: st.profile });
      st.job = r.job; st.log = []; drawJob(); drawLog(true);
    } catch (e) { App.toast(e.message, { kind: 'danger' }); }
  }
  async function stopJob() {
    els.trainBtn.disabled = true;
    els.trainBtn.textContent = t('training.stopping');
    try { await api.call('train_stop', {}); } catch (e) { App.toast(e.message, { kind: 'danger' }); }
  }
  function drawJob() {
    if (st.page !== 'train' || !els.run) return;
    const j = st.job;
    const running = isRunning();
    els.buildBtn.disabled = running || !st.ds.kinds.size || !st.ds.tiers.size;
    els.trainBtn.disabled = false;
    if (running && j.kind === 'train') {
      els.trainBtn.className = 'btn btn-secondary';
      els.trainBtn.replaceChildren(icon('stop'), t('training.stop'));
      els.trainBtn.onclick = stopJob;
    } else {
      els.trainBtn.className = 'btn btn-primary';
      els.trainBtn.replaceChildren(icon('play'), t('training.start'));
      els.trainBtn.onclick = startTrain;
      els.trainBtn.disabled = running;
    }
    const target = j && j.kind === 'dataset' ? els.dsRun : els.run;
    const other = target === els.dsRun ? els.run : els.dsRun;
    other.replaceChildren();
    if (!j) { target.replaceChildren(); return; }
    if (!els.runView || els.runView.jobId !== j.id || !els.runView.el.isConnected) {
      const v = { jobId: j.id, status: App.statusSwap(), step: h('span.r-step'), eta: h('span.r-time'), bar: h('div.progress.indeterminate', h('i')), glyph: h('span') };
      v.el = h('div.run', h('div.run-line', v.glyph, h('span.r-status', v.status), v.step, v.eta), h('div', { style: { marginTop: '10px' } }, v.bar));
      els.runView = v;
      target.replaceChildren(v.el);
    }
    const v = els.runView;
    if (j.state === 'running' || j.state === 'queued') {
      if (v.glyph.className !== 'activity') v.glyph.className = 'activity';
      v.status.set(j.state === 'queued' ? t('training.gpu_busy') : (j.status || t('turn.starting')));
      if (j.total) {
        v.bar.classList.remove('indeterminate');
        v.bar.firstChild.style.width = (100 * (j.step || 0) / j.total).toFixed(1) + '%';
        v.step.textContent = t('turn.step', { step: j.step || 0, total: j.total });
      }
    } else {
      v.glyph.className = '';
      v.glyph.replaceChildren(j.state === 'done' ? h('span', { style: { color: 'var(--ok)', display: 'flex' } }, icon('check')) : j.state === 'error' ? h('span', { style: { color: 'var(--danger)', display: 'flex' } }, icon('alert')) : h('span.glyph-sq'));
      const dur = j.finished && j.started ? (new Date(j.finished) - new Date(j.started)) / 1000 : 0;
      v.status.set(j.state === 'done' ? t('training.done', { time: App.fmtDuration(dur) }) : j.state === 'error' ? (j.error || t('training.failed')) : t('training.cancelled'), { plain: true });
      v.eta.textContent = '';
      if (j.state === 'done') { v.bar.classList.remove('indeterminate'); v.bar.firstChild.style.width = '100%'; }
      else v.bar.parentElement.hidden = true;
    }
  }
  function tick() {
    const j = st.job;
    if (!j || j.state !== 'running' || !els.runView || !els.runView.el.isConnected) return;
    const el = (Date.now() - new Date(j.started).getTime()) / 1000;
    if (j.total && j.step) {
      const rest = (el / j.step) * (j.total - j.step);
      els.runView.eta.textContent = App.fmtClock(el) + '  ·  ' + t('training.eta', { time: App.fmtDuration(rest) });
    } else els.runView.eta.textContent = App.fmtClock(el);
  }
  function lineEl(l) {
    return h('div.ln' + (l.level ? '.' + l.level : ''), l.text);
  }
  function drawLog(full) {
    if (!els.logBox || !els.logBox.isConnected) return;
    if (full) {
      els.logBox.replaceChildren(...(st.log.length ? st.log.slice(-600).map(lineEl) : [h('div.log-empty', t('training.log_empty'))]));
      els.logBox.scrollTop = els.logBox.scrollHeight;
    }
  }
  function appendLog(l) {
    st.log.push(l);
    if (st.log.length > 2000) st.log.splice(0, st.log.length - 2000);
    if (!els.logBox || !els.logBox.isConnected) return;
    const empty = els.logBox.querySelector('.log-empty');
    if (empty) empty.remove();
    els.logBox.append(lineEl(l));
    while (els.logBox.childElementCount > 600) els.logBox.firstChild.remove();
    if (st.follow) els.logBox.scrollTop = els.logBox.scrollHeight;
  }
  function drawLoras() {
    if (!els.loraList || !els.loraList.isConnected) return;
    const row = (val, name, meta) => h('button.lora', { role: 'radio', 'aria-checked': String((st.loras.active || null) === val), onclick: async () => {
      await api.call('settings_set', { active_lora: val });
      st.loras.active = val;
      drawLoras();
      App.toast(val ? t('training.lora_set', { name: val }) : t('training.lora_cleared'), { kind: 'ok' });
    } }, h('span.radio'), h('span.ln-name', name), h('span.ln-meta', meta), h('span.ln-active', t('training.lora_active')));
    els.loraList.replaceChildren(row(null, t('training.lora_none'), ''),
      ...st.loras.items.map((l) => row(l.name, l.name, App.fmtBytes(l.size) + '   ' + App.fmtDate(l.modified))));
    if (!st.loras.items.length) els.loraList.append(h('div.note', { style: { marginTop: '8px' } }, t('training.loras_empty')));
  }

  /* ======================= Events & keys ======================= */
  function bindEvents() {
    api.on('train', (m) => {
      const prev = st.job;
      st.job = m.job;
      if (!prev || prev.id !== m.job.id) { st.log = m.job.log || []; drawLog(true); }
      drawJob();
      if (st.status) setStatus(st.status);
      els.navTrain.querySelector('.dot').hidden = !isRunning();
      els.navTrain.querySelector('.dot').className = 'dot busy';
    });
    api.on('train_log', (m) => { if (st.job && m.job_id === st.job.id) appendLog({ text: m.text, level: m.level }); });
    api.on('loras', (m) => { st.loras = m.loras; drawLoras(); });
    api.on('library', async () => {
      try { st.lib = await api.call('library_list'); } catch (_) { return; }
      els.navRefs.querySelector('.count').textContent = st.lib.items.length || '';
      if (st.page === 'refs' && st.tab === 'library') renderGrid(false);
    });
    api.on('status', (m) => setStatus(m.status));
    api.on('connection', (m) => App.toast(m.ok ? t('errors.reconnected') : t('errors.offline'), { kind: m.ok ? 'ok' : 'danger' }));
  }
  function bindKeys() {
    window.addEventListener('keydown', (e) => {
      const k = e.key.toLowerCase();
      if ((e.ctrlKey || e.metaKey) && k === 's') { e.preventDefault(); if (st.page === 'refs' && st.tab === 'rules') saveRule(); return; }
      if (document.querySelector('.modal-wrap, .sheet')) return;
      if (e.key === '/' && !App.isTyping(e) && st.page === 'refs') { e.preventDefault(); if (st.tab !== 'library') { st.tab = 'library'; renderRefs(); } setTimeout(() => els.search && els.search.focus(), 20); }
    });
    window.addEventListener('beforeunload', (e) => { if (st.rules.cur && st.rules.text !== st.rules.saved) { e.preventDefault(); e.returnValue = ''; } });
  }
})();
