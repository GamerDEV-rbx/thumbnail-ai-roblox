/* Thumbnail AI: núcleo compartilhado do Gerador e do Estúdio.
   Textos: ui/strings.en.json. Transporte: HTTP + SSE (app real) ou mock (protótipo). */
(() => {
  'use strict';
  const App = (window.App = window.App || {});

  /* ---------------- Strings ---------------- */
  let STR = window.__STRINGS__ || null;
  App.loadStrings = async () => {
    if (STR) return;
    const r = await fetch('strings.en.json', { cache: 'no-store' });
    STR = await r.json();
  };
  const t = (App.t = (key, vars) => {
    let v = key.split('.').reduce((o, k) => (o == null ? o : o[k]), STR);
    if (v == null) return key;
    if (vars) v = String(v).replace(/\{(\w+)\}/g, (_, k) => (vars[k] == null ? '' : vars[k]));
    return v;
  });
  App.tn = (key, n, vars) => t(key + (n === 1 ? '_one' : '_other'), Object.assign({ n }, vars || {}));

  /* ---------------- DOM ---------------- */
  const isChild = (a) => a == null || a === false || typeof a === 'string' || typeof a === 'number' || a instanceof Node || Array.isArray(a);
  const h = (App.h = (tag, attrs, ...kids) => {
    if (isChild(attrs)) { kids.unshift(attrs); attrs = null; }
    const parts = tag.split('.');
    const el = document.createElement(parts[0] || 'div');
    if (parts.length > 1) el.className = parts.slice(1).join(' ');
    if (attrs) {
      for (const k in attrs) {
        const v = attrs[k];
        if (v == null || v === false) continue;
        if (k === 'class') el.className = (el.className ? el.className + ' ' : '') + v;
        else if (k === 'style' && typeof v === 'object') Object.assign(el.style, v);
        else if (k === 'dataset') Object.assign(el.dataset, v);
        else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2).toLowerCase(), v);
        else if (k === 'text') el.textContent = v;
        else if (k === 'value' || k === 'checked' || k === 'disabled' || k === 'src' || k === 'placeholder') el[k] = v;
        else el.setAttribute(k, v === true ? '' : v);
      }
    }
    appendKids(el, kids);
    return el;
  });
  const appendKids = (el, kids) => {
    for (const c of kids) {
      if (c == null || c === false) continue;
      if (Array.isArray(c)) appendKids(el, c);
      else el.append(c instanceof Node ? c : document.createTextNode(String(c)));
    }
  };
  // replaceChildren/append com filhos opcionais: null e false não viram o texto "null"
  for (const name of ['replaceChildren', 'append']) {
    const orig = Element.prototype[name];
    Element.prototype[name] = function (...kids) { return orig.apply(this, kids.flat().filter((k) => k != null && k !== false)); };
  }
  App.$ = (sel, root) => (root || document).querySelector(sel);
  App.$$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));
  App.raf = () => new Promise((r) => requestAnimationFrame(() => r()));
  App.wait = (ms) => new Promise((r) => setTimeout(r, ms));

  /* ---------------- Icons (traço 1,5 px, sem estrelas) ---------------- */
  const P = {
    plus: '<path d="M12 5v14M5 12h14"/>',
    clip: '<path d="M20.5 11.5l-8.2 8.2a5 5 0 0 1-7.1-7.1l8.6-8.6a3.3 3.3 0 0 1 4.7 4.7l-8.6 8.6a1.7 1.7 0 0 1-2.4-2.4l7.9-7.9"/>',
    image: '<rect x="3.5" y="5" width="17" height="14" rx="2.5"/><circle cx="9" cy="10" r="1.6"/><path d="M20.5 15.5l-4.8-4.8L6 19"/>',
    pin: '<path d="M12 21s-6.5-5.8-6.5-11a6.5 6.5 0 0 1 13 0c0 5.2-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/>',
    up: '<path d="M12 19V5M6 11l6-6 6 6"/>',
    stop: '<rect x="7" y="7" width="10" height="10" rx="2" fill="currentColor" stroke="none"/>',
    down: '<path d="M6 9l6 6 6-6"/>',
    right: '<path d="M9 6l6 6-6 6"/>',
    left: '<path d="M15 6l-6 6 6 6"/>',
    arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
    folder: '<path d="M3.5 7.5a2 2 0 0 1 2-2h3.8l2 2h7.2a2 2 0 0 1 2 2v7.5a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/>',
    copy: '<rect x="8.5" y="8.5" width="11" height="11" rx="2"/><path d="M15.5 8.5V6.5a2 2 0 0 0-2-2h-7a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h2"/>',
    redo: '<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3"/><path d="M19.5 4.5v4.2h-4.2"/>',
    shuffle: '<path d="M16 4.5h3.5V8M4.5 19.5l15-15M19.5 16v3.5H16M14.5 14.5l5 5M4.5 4.5l5 5"/>',
    expand: '<path d="M14.5 4.5h5v5M9.5 19.5h-5v-5M19.5 4.5l-6 6M4.5 19.5l6-6"/>',
    x: '<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>',
    sliders: '<path d="M4.5 7h8M16.5 7h3M4.5 17h3M11.5 17h8"/><circle cx="14.5" cy="7" r="2"/><circle cx="9.5" cy="17" r="2"/>',
    sidebar: '<rect x="3.5" y="4.5" width="17" height="15" rx="2.5"/><path d="M9.5 4.5v15"/>',
    check: '<path d="M5 12.5l4.5 4.5L19 7.5"/>',
    alert: '<circle cx="12" cy="12" r="8.5"/><path d="M12 7.8v5M12 16.2v.01"/>',
    trash: '<path d="M4.5 7h15M10 11v5.5M14 11v5.5M6.5 7l.8 11.2a2 2 0 0 0 2 1.8h5.4a2 2 0 0 0 2-1.8L17.5 7M9.5 7V4.5h5V7"/>',
    layers: '<path d="M12 4l8.5 4.5L12 13 3.5 8.5z"/><path d="M3.5 13L12 17.5l8.5-4.5"/>',
    cloud: '<path d="M7.5 18.5a4.5 4.5 0 0 1-.6-9 6 6 0 0 1 11.5 1.6 3.8 3.8 0 0 1-.9 7.4z"/>',
    chip: '<rect x="7" y="7" width="10" height="10" rx="1.5"/><path d="M10 3.5V7M14 3.5V7M10 17v3.5M14 17v3.5M3.5 10H7M3.5 14H7M17 10h3.5M17 14h3.5"/>',
    file: '<path d="M7 3.5h6.5l4.5 4.5v12.5H7z"/><path d="M13.5 3.5V8H18"/>',
    search: '<circle cx="11" cy="11" r="6"/><path d="M19.5 19.5l-4-4"/>',
    upload: '<path d="M12 15V4.5M7.5 9L12 4.5 16.5 9M4.5 15v3.5a1 1 0 0 0 1 1h13a1 1 0 0 0 1-1V15"/>',
    grid: '<rect x="4" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="4" width="6.5" height="6.5" rx="1.5"/><rect x="4" y="13.5" width="6.5" height="6.5" rx="1.5"/><rect x="13.5" y="13.5" width="6.5" height="6.5" rx="1.5"/>',
    book: '<path d="M5.5 5.5a2 2 0 0 1 2-2h11v14h-11a2 2 0 0 0-2 2z"/><path d="M5.5 19.5a2 2 0 0 0 2 2h11v-4"/>',
    chat: '<path d="M4.5 6a2 2 0 0 1 2-2h11a2 2 0 0 1 2 2v8.5a2 2 0 0 1-2 2H10l-5.5 4z"/>',
    keyboard: '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M7 10h.01M11 10h.01M15 10h.01M7 14h10"/>',
    small: '<rect x="3.5" y="3.5" width="17" height="17" rx="2.5"/><rect x="7.5" y="11.5" width="5" height="5" rx="1"/>',
    pencil: '<path d="M4.5 19.5h4l10-10-4-4-10 10z"/>',
    play: '<path d="M8 5.5v13l10.5-6.5z"/>',
    minus: '<path d="M5 12h14"/>',
    user: '<circle cx="12" cy="8" r="3.5"/><path d="M5 20c.8-3.6 3.6-5.5 7-5.5s6.2 1.9 7 5.5"/>',
    globe: '<circle cx="12" cy="12" r="8.5"/><path d="M3.5 12h17M12 3.5c2.5 2.6 3.6 5.4 3.6 8.5s-1.1 5.9-3.6 8.5c-2.5-2.6-3.6-5.4-3.6-8.5S9.5 6.1 12 3.5z"/>',
    box: '<path d="M12 3.5l8 4.3v8.4l-8 4.3-8-4.3V7.8z"/><path d="M4 7.8l8 4.3 8-4.3M12 12.1v8.4"/>',
    eye: '<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/>',
    download: '<path d="M12 4.5V15M7.5 10.5L12 15l4.5-4.5M4.5 15v3.5a1 1 0 0 0 1 1h13a1 1 0 0 0 1-1V15"/>',
    route: '<circle cx="6" cy="18" r="2"/><circle cx="18" cy="6" r="2"/><path d="M8 18h6.5a3.5 3.5 0 0 0 0-7h-5a3.5 3.5 0 0 1 0-7H16"/>',
    target: '<circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="4.5"/><circle cx="12" cy="12" r="1" fill="currentColor"/>',
  };
  App.icon = (name, cls) => {
    const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    s.setAttribute('viewBox', '0 0 24 24');
    s.setAttribute('fill', 'none');
    s.setAttribute('stroke', 'currentColor');
    s.setAttribute('stroke-width', '1.5');
    s.setAttribute('stroke-linecap', 'round');
    s.setAttribute('stroke-linejoin', 'round');
    s.setAttribute('aria-hidden', 'true');
    s.setAttribute('class', 'ico' + (cls ? ' ' + cls : ''));
    s.innerHTML = P[name] || '';
    return s;
  };
  App.brandMark = () => {
    const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    s.setAttribute('viewBox', '0 0 24 24');
    s.setAttribute('class', 'brand-mark');
    s.setAttribute('aria-hidden', 'true');
    s.innerHTML =
      '<rect x="2.5" y="4.5" width="19" height="11" rx="2.5" fill="none" stroke="#ECEAE4" stroke-width="1.6"/>' +
      '<rect x="1.6" y="10.6" width="9.8" height="9.8" rx="2.4" fill="#D97757" stroke="#201F1C" stroke-width="1.6"/>';
    return s;
  };

  /* ---------------- Formatting ---------------- */
  App.fmtDuration = (sec) => {
    sec = Math.max(0, Math.round(sec));
    if (sec < 60) return t('time.s', { n: sec });
    if (sec < 3600) return t('time.m', { m: Math.floor(sec / 60), s: sec % 60 });
    return t('time.h', { h: Math.floor(sec / 3600), m: Math.floor((sec % 3600) / 60) });
  };
  App.fmtClock = (sec) => {
    sec = Math.max(0, Math.floor(sec));
    if (sec < 60) return sec + ' s';
    const m = Math.floor(sec / 60), s = sec % 60;
    if (m < 60) return m + ':' + String(s).padStart(2, '0');
    return Math.floor(m / 60) + ':' + String(m % 60).padStart(2, '0') + ':' + String(s).padStart(2, '0');
  };
  App.fmtBytes = (b) => {
    if (b == null) return '';
    if (b < 1024) return b + ' B';
    if (b < 1048576) return (b / 1024).toFixed(0) + ' KB';
    if (b < 1073741824) return (b / 1048576).toFixed(1).replace('.', ',') + ' MB';
    return (b / 1073741824).toFixed(2).replace('.', ',') + ' GB';
  };
  App.fmtNum = (n) => (n == null ? '' : new Intl.NumberFormat('pt-BR', { notation: n >= 10000 ? 'compact' : 'standard', maximumFractionDigits: 1 }).format(n));
  App.fmtDate = (iso) => {
    if (!iso) return '';
    const d = new Date(iso);
    return d.toLocaleDateString('pt-BR', { day: '2-digit', month: 'short' }) + ' ' + d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  };
  App.dayGroup = (iso) => {
    const d = new Date(iso), now = new Date();
    const start = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    const ts = d.getTime();
    if (ts >= start) return 'today';
    if (ts >= start - 86400000) return 'yesterday';
    if (ts >= start - 6 * 86400000) return 'week';
    return 'older';
  };

  /* ---------------- Transport ---------------- */
  function httpTransport(token) {
    const listeners = new Map();
    const emit = (msg) => {
      (listeners.get(msg.type) || []).forEach((f) => f(msg));
      (listeners.get('*') || []).forEach((f) => f(msg));
    };
    let wasDown = false;
    const es = new EventSource('/api/events?t=' + encodeURIComponent(token));
    es.onmessage = (e) => { try { emit(JSON.parse(e.data)); } catch (_) {} };
    es.onerror = () => { if (!wasDown) { wasDown = true; emit({ type: 'connection', ok: false }); } };
    es.onopen = () => { if (wasDown) { wasDown = false; emit({ type: 'connection', ok: true }); } };
    return {
      kind: 'http',
      async call(method, params) {
        const r = await fetch('/api/' + method, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-Token': token },
          body: JSON.stringify(params || {}),
        });
        let data = null;
        try { data = await r.json(); } catch (_) {}
        if (!r.ok || !data || data.error) {
          const err = new Error((data && data.error && data.error.message) || t('errors.generic'));
          err.code = data && data.error && data.error.code;
          throw err;
        }
        return data.result;
      },
      upload(file, onProgress) {
        return new Promise((resolve, reject) => {
          const x = new XMLHttpRequest();
          x.open('POST', '/api/upload');
          x.setRequestHeader('X-Token', token);
          x.setRequestHeader('X-Filename', encodeURIComponent(file.name || 'image.png'));
          x.setRequestHeader('Content-Type', file.type || 'application/octet-stream');
          if (onProgress) x.upload.onprogress = (e) => { if (e.lengthComputable) onProgress(e.loaded / e.total); };
          x.onload = () => {
            let data = null;
            try { data = JSON.parse(x.responseText); } catch (_) {}
            if (x.status >= 200 && x.status < 300 && data && data.result) resolve(data.result);
            else reject(new Error((data && data.error && data.error.message) || t('errors.upload_failed', { name: file.name })));
          };
          x.onerror = () => reject(new Error(t('errors.upload_failed', { name: file.name })));
          x.send(file);
        });
      },
      on(type, fn) {
        if (!listeners.has(type)) listeners.set(type, []);
        listeners.get(type).push(fn);
        return () => listeners.set(type, listeners.get(type).filter((f) => f !== fn));
      },
    };
  }
  App.connect = () => {
    const qs = new URLSearchParams(location.search);
    const token = qs.get('t');
    if (token && !window.__FORCE_MOCK__) App.api = httpTransport(token);
    else if (App.mockTransport) App.api = App.mockTransport();
    else throw new Error('Sem transporte');
    return App.api;
  };

  /* ---------------- Toasts ---------------- */
  let toastHost = null;
  App.toast = (msg, opts) => {
    opts = opts || {};
    if (!toastHost) { toastHost = h('div.toasts', { role: 'status', 'aria-live': 'polite' }); document.body.append(toastHost); }
    const iconName = opts.kind === 'ok' ? 'check' : opts.kind === 'danger' ? 'alert' : null;
    const el = h('div.toast' + (opts.kind ? '.' + opts.kind : ''), iconName ? App.icon(iconName) : null, h('span', msg));
    let timer;
    const close = () => {
      clearTimeout(timer);
      if (el.classList.contains('leaving')) return;
      el.classList.add('leaving');
      setTimeout(() => el.remove(), 170);
    };
    if (opts.action) {
      el.append(h('button.btn.btn-sm', { onclick: () => { opts.action.run(); close(); } }, opts.action.label));
    }
    toastHost.append(el);
    while (toastHost.children.length > 3) toastHost.firstChild.remove();
    timer = setTimeout(close, opts.ms || 3200);
    return close;
  };

  /* ---------------- Menu / popover ---------------- */
  let openMenu = null;
  App.closeMenu = () => {
    if (!openMenu) return;
    const m = openMenu;
    openMenu = null;
    m.el.classList.add('leaving');
    setTimeout(() => m.el.remove(), 130);
    document.removeEventListener('pointerdown', m.outside, true);
    document.removeEventListener('keydown', m.keys, true);
    if (m.onClose) m.onClose();
    if (m.anchor) m.anchor.setAttribute('aria-expanded', 'false');
  };
  App.isMenuOpen = () => !!openMenu;
  // items: [{label, desc, value, checked}] or content node (popover)
  App.menu = (anchor, content, opts) => {
    opts = opts || {};
    const wasSame = openMenu && openMenu.anchor === anchor;
    App.closeMenu();
    if (wasSame) return null;
    const el = h('div.menu' + (opts.popover ? '.popover' : ''), { role: opts.popover ? 'dialog' : 'menu' });
    let items = [];
    if (Array.isArray(content)) {
      content.forEach((it) => {
        if (it.sep) return el.append(h('div.menu-sep'));
        if (it.label && it.header) return el.append(h('div.menu-label', it.label));
        const b = h('button.menu-item', { role: 'menuitemradio', 'aria-checked': it.checked ? 'true' : 'false', onclick: () => { App.closeMenu(); opts.onPick && opts.onPick(it.value, it); } },
          h('span.mi-title', it.label), it.desc ? h('span.mi-desc', it.desc) : null, h('span.mi-check', App.icon('check')));
        items.push(b);
        el.append(b);
      });
    } else el.append(content);
    document.body.append(el);
    const r = anchor.getBoundingClientRect();
    const mw = el.offsetWidth, mh = el.offsetHeight;
    const below = opts.placement === 'below' || r.top - mh - 8 < 8;
    let left = Math.min(Math.max(8, opts.align === 'right' ? r.right - mw : r.left), innerWidth - mw - 8);
    let top = below ? r.bottom + 6 : r.top - mh - 6;
    el.style.left = left + 'px';
    el.style.top = Math.max(8, top) + 'px';
    el.style.setProperty('--origin', (below ? 'top ' : 'bottom ') + (opts.align === 'right' ? 'right' : 'left'));
    anchor.setAttribute('aria-expanded', 'true');
    let focusIdx = items.findIndex((b) => b.getAttribute('aria-checked') === 'true');
    const m = {
      el, anchor, onClose: opts.onClose,
      outside: (e) => { if (!el.contains(e.target) && !anchor.contains(e.target)) App.closeMenu(); },
      keys: (e) => {
        if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); App.closeMenu(); anchor.focus(); return; }
        if (!items.length) return;
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
          e.preventDefault();
          focusIdx = (focusIdx + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length;
          items.forEach((b, i) => b.classList.toggle('kbd-focus', i === focusIdx));
          items[focusIdx].focus();
        }
      },
    };
    openMenu = m;
    setTimeout(() => {
      document.addEventListener('pointerdown', m.outside, true);
      document.addEventListener('keydown', m.keys, true);
    });
    if (opts.focus) setTimeout(() => { const f = el.querySelector(opts.focus); if (f) f.focus(); }, 20);
    return el;
  };

  /* ---------------- Segmented control ---------------- */
  App.segmented = (options, value, onChange, cls) => {
    const el = h('div.seg' + (cls ? '.' + cls : ''), { role: 'group' });
    const ind = h('span.seg-ind');
    el.append(ind);
    const btns = options.map((o) =>
      h('button', { type: 'button', 'aria-pressed': o.value === value ? 'true' : 'false', 'data-v': String(o.value), title: o.title || null, onclick: () => set(o.value, true) }, o.label));
    btns.forEach((b) => el.append(b));
    const place = (animate) => {
      const b = btns.find((x) => x.getAttribute('aria-pressed') === 'true');
      if (!b) { ind.style.width = '0px'; return; }
      if (!animate) ind.style.transition = 'none';
      ind.style.width = b.offsetWidth + 'px';
      ind.style.transform = 'translateX(' + (b.offsetLeft - 2) + 'px)';
      ind.style.left = '2px';
      if (!animate) { ind.offsetWidth; ind.style.transition = ''; }
    };
    const set = (v, user) => {
      btns.forEach((b) => b.setAttribute('aria-pressed', b.dataset.v === String(v) ? 'true' : 'false'));
      place(true);
      if (user && onChange) onChange(v);
    };
    el.set = (v) => set(v, false);
    el.relayout = () => place(false);
    requestAnimationFrame(() => place(false));
    new ResizeObserver(() => place(false)).observe(el);
    return el;
  };

  /* ---------------- Sweep status text ---------------- */
  App.sweepText = (text) => {
    const el = h('span.sweep');
    const chars = Array.from(text);
    const step = Math.min(45, 900 / Math.max(chars.length, 1));
    chars.forEach((c, i) => {
      const s = h('span', c);
      s.style.animationDelay = (i * step) + 'ms';
      el.append(s);
    });
    return el;
  };
  // Troca de status: o antigo sobe e some, o novo entra de baixo
  App.statusSwap = () => {
    const el = h('span.status-swap');
    let current = null, currentText = null;
    el.set = (text, opts) => {
      if (text === currentText) return;
      currentText = text;
      const next = opts && opts.plain ? h('span', text) : h('span.shimmer', text);
      if (current) {
        const old = current;
        old.classList.remove('enter');
        old.classList.add('leave');
        setTimeout(() => old.remove(), 150);
        next.classList.add('enter');
      }
      el.append(next);
      current = next;
    };
    return el;
  };

  /* ---------------- Number tween ---------------- */
  App.tweenNumber = (el, to, dur) => {
    const from = Number(el.dataset.v || 0);
    el.dataset.v = to;
    if (from === to) { el.textContent = to; return; }
    const t0 = performance.now();
    dur = dur || 220;
    const tick = (now) => {
      const k = Math.min(1, (now - t0) / dur);
      const e = 1 - Math.pow(1 - k, 3);
      el.textContent = Math.round(from + (to - from) * e);
      if (k < 1 && Number(el.dataset.v) === to) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  };

  /* ---------------- FLIP ---------------- */
  App.flip = (el, first, opts) => {
    const last = el.getBoundingClientRect();
    const dx = first.left - last.left, dy = first.top - last.top;
    const sw = first.width / last.width, sh = first.height / last.height;
    if (Math.abs(dx) < 1 && Math.abs(dy) < 1 && Math.abs(sw - 1) < .01 && Math.abs(sh - 1) < .01) return Promise.resolve();
    const anim = el.animate(
      [{ transformOrigin: 'top left', transform: `translate(${dx}px, ${dy}px)` + (opts && opts.scale ? ` scale(${sw}, ${sh})` : '') }, { transformOrigin: 'top left', transform: 'none' }],
      { duration: (opts && opts.duration) || 420, easing: 'cubic-bezier(.16,1,.3,1)' });
    return anim.finished.catch(() => {});
  };

  /* ---------------- Sheet / modal ---------------- */
  App.sheet = (title, body, opts) => {
    opts = opts || {};
    const scrim = h('div.scrim');
    const close = async () => {
      document.removeEventListener('keydown', onKey, true);
      scrim.classList.remove('on');
      sheet.classList.remove('on');
      await App.wait(320);
      scrim.remove();
      sheet.remove();
      if (opts.onClose) opts.onClose();
    };
    const onKey = (e) => { if (e.key === 'Escape' && !App.isMenuOpen()) { e.preventDefault(); e.stopPropagation(); close(); } };
    const sheet = h('aside.sheet' + (opts.cls ? '.' + opts.cls : ''), { role: 'dialog', 'aria-label': title },
      h('div.sheet-head', h('h2', title), h('button.btn.btn-icon.btn-sm', { 'aria-label': t('common.close'), onclick: () => close() }, App.icon('x'))),
      h('div.sheet-body', body));
    scrim.addEventListener('click', close);
    document.body.append(scrim, sheet);
    document.addEventListener('keydown', onKey, true);
    requestAnimationFrame(() => requestAnimationFrame(() => { scrim.classList.add('on'); sheet.classList.add('on'); }));
    sheet.close = close;
    return sheet;
  };
  App.modal = (title, body, actions) => {
    const scrim = h('div.scrim');
    const wrap = h('div.modal-wrap');
    const box = h('div.modal', { role: 'dialog', 'aria-label': title }, h('h2', title), body);
    let resolveFn;
    const done = new Promise((r) => (resolveFn = r));
    const close = async (v) => {
      document.removeEventListener('keydown', onKey, true);
      scrim.classList.remove('on');
      box.classList.remove('on');
      resolveFn(v);
      await App.wait(220);
      scrim.remove();
      wrap.remove();
    };
    const onKey = (e) => {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close(null); }
      if (e.key === 'Enter' && actions && actions.length && !(e.target instanceof HTMLTextAreaElement)) { e.preventDefault(); close(actions[actions.length - 1].value); }
    };
    if (actions && actions.length) {
      box.append(h('div.actions', actions.map((a) => h('button.btn' + (a.primary ? '.btn-primary' : '.btn-secondary'), { onclick: () => close(a.value) }, a.label))));
    }
    scrim.addEventListener('click', () => close(null));
    wrap.append(box);
    document.body.append(scrim, wrap);
    document.addEventListener('keydown', onKey, true);
    requestAnimationFrame(() => requestAnimationFrame(() => { scrim.classList.add('on'); box.classList.add('on'); }));
    return { done, close };
  };
  App.confirm = (title, text, yes) => App.modal(title, h('p', text), [{ label: t('common.cancel'), value: false }, { label: yes || t('common.confirm'), value: true, primary: true }]).done;

  /* ---------------- Drop overlay ---------------- */
  App.dropOverlay = (label, onFiles, accept) => {
    const ov = h('div.drop', h('div.drop-box', h('div', App.icon('upload'), h('div.drop-title', label), h('div.drop-hint', t('drop.hint')))));
    document.body.append(ov);
    let depth = 0;
    const hasFiles = (e) => e.dataTransfer && Array.from(e.dataTransfer.types || []).includes('Files');
    window.addEventListener('dragenter', (e) => { if (!hasFiles(e) || (accept && !accept())) return; e.preventDefault(); depth++; ov.classList.add('on'); });
    window.addEventListener('dragover', (e) => { if (!hasFiles(e)) return; e.preventDefault(); e.dataTransfer.dropEffect = (accept && !accept()) ? 'none' : 'copy'; });
    window.addEventListener('dragleave', (e) => { if (!hasFiles(e)) return; depth = Math.max(0, depth - 1); if (!depth) ov.classList.remove('on'); });
    window.addEventListener('drop', (e) => {
      if (!hasFiles(e)) return;
      e.preventDefault();
      depth = 0;
      ov.classList.remove('on');
      if (accept && !accept()) return;
      const files = Array.from(e.dataTransfer.files || []);
      if (files.length) onFiles(files);
    });
    return ov;
  };
  App.pickFiles = (accept, multiple) => new Promise((resolve) => {
    const inp = h('input', { type: 'file', accept: accept || 'image/*', style: { display: 'none' } });
    if (multiple !== false) inp.multiple = true;
    inp.addEventListener('change', () => { resolve(Array.from(inp.files || [])); inp.remove(); });
    document.body.append(inp);
    inp.click();
  });
  App.isImageFile = (f) => /^image\/(png|jpe?g|webp|gif|bmp)$/i.test(f.type) || /\.(png|jpe?g|webp|gif|bmp)$/i.test(f.name || '');

  /* ---------------- Markdown (seguro: tudo é escapado antes) ---------------- */
  const esc = (x) => x.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const inline = (x) => esc(x)
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+?)\*\*/g, '<strong>$1</strong>')
    .replace(/(^|[^*\w])\*(?!\s)([^*]+?)\*(?!\w)/g, '$1<em>$2</em>')
    .replace(/(^|[^\w])_(?!\s)([^_]+?)_(?!\w)/g, '$1<em>$2</em>')
    .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a data-href="$2">$1</a>');
  App.md = (src) => {
    const lines = String(src || '').replace(/\r/g, '').split('\n');
    const out = [];
    let i = 0;
    const isBlock = (l) => /^```/.test(l) || /^#{1,3}\s/.test(l) || /^\s*[-*\u2022]\s+/.test(l) || /^\s*\d+[.)]\s+/.test(l) || /^>\s?/.test(l);
    while (i < lines.length) {
      const l = lines[i];
      if (/^```/.test(l)) {
        const buf = [];
        i++;
        while (i < lines.length && !/^```/.test(lines[i])) buf.push(lines[i++]);
        i++;
        out.push('<pre><code>' + esc(buf.join('\n')) + '</code></pre>');
      } else if (/^#{1,3}\s/.test(l)) {
        const n = l.match(/^#+/)[0].length;
        out.push(`<h${n + 2}>${inline(l.replace(/^#+\s/, ''))}</h${n + 2}>`);
        i++;
      } else if (/^\s*[-*\u2022]\s+/.test(l) || /^\s*\d+[.)]\s+/.test(l)) {
        const ordered = /^\s*\d+[.)]\s+/.test(l);
        const re = ordered ? /^\s*\d+[.)]\s+/ : /^\s*[-*\u2022]\s+/;
        const items = [];
        while (i < lines.length && re.test(lines[i])) items.push('<li>' + inline(lines[i++].replace(re, '')) + '</li>');
        out.push((ordered ? '<ol>' : '<ul>') + items.join('') + (ordered ? '</ol>' : '</ul>'));
      } else if (/^>\s?/.test(l)) {
        const buf = [];
        while (i < lines.length && /^>\s?/.test(lines[i])) buf.push(inline(lines[i++].replace(/^>\s?/, '')));
        out.push('<blockquote>' + buf.join('<br>') + '</blockquote>');
      } else if (!l.trim()) {
        i++;
      } else {
        const buf = [];
        while (i < lines.length && lines[i].trim() && !isBlock(lines[i])) buf.push(inline(lines[i++]));
        out.push('<p>' + buf.join('<br>') + '</p>');
      }
    }
    return out.join('');
  };
  // Links do markdown abrem no navegador do sistema, nunca dentro da janela do app
  document.addEventListener('click', (e) => {
    const a = e.target.closest && e.target.closest('a[data-href]');
    if (!a) return;
    e.preventDefault();
    if (App.api) App.api.call('open_url', { url: a.dataset.href }).catch(() => {});
  });

  /* ---------------- Status pill ---------------- */
  App.engineLabel = (st) => {
    if (!st) return { text: t('engine.checking'), dot: '' };
    const e = st.engine || {};
    if (st.mode === 'demo') return { text: t('engine.demo'), dot: 'warn' };
    if (st.mode === 'engine') return { text: t('engine.ready'), dot: 'ok' };
    if (st.images_mock) return { text: t('engine.mock_images'), dot: 'warn' };
    if (e.state === 'model_missing') return { text: t('engine.model_missing'), dot: 'danger' };
    if (e.state === 'missing') return { text: t('engine.missing'), dot: 'danger' };
    return { text: t('engine.ready'), dot: 'ok' };
  };

  /* ---------------- Keyboard ---------------- */
  App.isTyping = (e) => {
    const el = e.target;
    return el && (el.tagName === 'INPUT' || el.tagName === 'TEXTAREA' || el.isContentEditable);
  };
  // Bloqueia atalhos do navegador que não fazem sentido no app (recarregar, imprimir, buscar)
  window.addEventListener('keydown', (e) => {
    const k = e.key.toLowerCase();
    if ((e.ctrlKey && (k === 'r' || k === 'p' || k === 'f' || k === 'g' || k === 'j' || k === 'h' || k === 'e' || k === 'k')) || e.key === 'F5' || e.key === 'F3') {
      if (!(e.ctrlKey && e.shiftKey && k === 'r')) e.preventDefault();
    }
  });
  window.addEventListener('contextmenu', (e) => { if (!App.isTyping(e) && !window.__DEV__) e.preventDefault(); });

  /* ---------------- Clipboard ---------------- */
  App.copyText = async (text) => {
    try { await navigator.clipboard.writeText(text); return true; } catch (_) {
      const ta = h('textarea', { style: { position: 'fixed', opacity: '0' } });
      ta.value = text; document.body.append(ta); ta.select();
      const ok = document.execCommand('copy'); ta.remove(); return ok;
    }
  };
  App.copyImage = async (url, path) => {
    try {
      const blob = await fetch(url).then((r) => r.blob());
      let png = blob;
      if (blob.type !== 'image/png') {
        const bmp = await createImageBitmap(blob);
        const c = h('canvas', { width: bmp.width, height: bmp.height });
        c.width = bmp.width; c.height = bmp.height;
        c.getContext('2d').drawImage(bmp, 0, 0);
        png = await new Promise((r) => c.toBlob(r, 'image/png'));
      }
      await navigator.clipboard.write([new ClipboardItem({ 'image/png': png })]);
      return true;
    } catch (_) {
      if (path && App.api) { try { await App.api.call('copy_image', { path }); return true; } catch (__) {} }
      return false;
    }
  };
})();
