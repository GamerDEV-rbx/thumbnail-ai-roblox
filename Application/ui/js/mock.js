/* Thumbnail AI: in-page simulated backend.
   Used by the prototype (design/prototype/index.html) and when the UI opens without the Python server.
   Same calls and events as the real server (thumbapp/server.py), v2 brain protocol. */
(() => {
  'use strict';
  const App = (window.App = window.App || {});

  const PALETTE = [
    ['#1F6F78', '#F2C14E', '#0E3B40'], ['#6C3FA0', '#F28F3B', '#2B1745'], ['#B23A48', '#FCDE9C', '#4A1520'],
    ['#2D6A4F', '#FFD166', '#10291F'], ['#1D3557', '#E63946', '#0B1626'], ['#E07A2E', '#1B1B1E', '#7A3A0B'],
    ['#3A86FF', '#FFBE0B', '#14305C'], ['#8E2C8A', '#7CF0B4', '#35103A'],
  ];
  const rnd = (seed) => { let s = seed >>> 0 || 1; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); };

  // Placeholder art: flat colors, no gradients. variant > 0 keeps the layout and swaps colors (A/B).
  const cache = new Map();
  function mockImage(seed, w, h, opts) {
    opts = opts || {};
    const key = [seed, w, h, opts.label || '', opts.small ? 1 : 0, opts.variant || 0, opts.word || ''].join(':');
    if (cache.has(key)) return cache.get(key);
    const scale = opts.small ? 0.25 : (w > 1000 ? 0.5 : 1);
    const W = Math.round(w * scale), H = Math.round(h * scale);
    const c = document.createElement('canvas');
    c.width = W; c.height = H;
    const g = c.getContext('2d');
    const r = rnd(seed * 7919 + 17);
    const pal = Math.floor(r() * PALETTE.length);
    const [bg, fg, dark] = PALETTE[(pal + (opts.variant || 0) * 3) % PALETTE.length];
    g.fillStyle = bg; g.fillRect(0, 0, W, H);
    g.fillStyle = dark; g.globalAlpha = 0.55;
    g.beginPath(); g.moveTo(W * (0.55 + r() * 0.2), 0); g.lineTo(W, 0); g.lineTo(W, H); g.lineTo(W * (0.35 + r() * 0.2), H); g.closePath(); g.fill();
    g.globalAlpha = 1;
    const square = Math.abs(W - H) < 4;
    const cx = square ? W * 0.5 : W * (0.3 + r() * 0.08), cy = H * (0.52 + r() * 0.06), rad = Math.min(W, H) * (square ? 0.3 : 0.32);
    g.fillStyle = dark; g.fillRect(cx - rad * 0.92, cy - rad * 0.82, rad * 1.84 + rad * 0.1, rad * 1.84 + rad * 0.1);
    g.fillStyle = fg; g.fillRect(cx - rad, cy - rad * 0.92, rad * 1.84, rad * 1.84);
    g.fillStyle = dark;
    g.fillRect(cx - rad * 0.5, cy - rad * 0.35, rad * 0.24, rad * 0.3); g.fillRect(cx + rad * 0.2, cy - rad * 0.35, rad * 0.24, rad * 0.3);
    g.fillRect(cx - rad * 0.4, cy + rad * 0.3, rad * 0.75, rad * 0.14);
    if (!square) {
      g.save(); g.translate(W * 0.7, H * 0.32); g.rotate(-0.08);
      g.fillStyle = '#FFFFFF'; g.font = `900 ${Math.round(H * 0.15)}px "Segoe UI Variable Display","Segoe UI",sans-serif`; g.textAlign = 'center';
      g.lineWidth = H * 0.025; g.strokeStyle = dark; g.lineJoin = 'round';
      const word = opts.word || 'NEW';
      g.strokeText(word, 0, 0); g.fillText(word, 0, 0); g.restore();
    }
    if (opts.label !== '') {
      g.fillStyle = 'rgba(0,0,0,.45)'; g.fillRect(0, H - Math.max(18, H * 0.06), W, Math.max(18, H * 0.06));
      g.fillStyle = '#ECEAE4'; g.font = `500 ${Math.max(10, Math.round(H * 0.032))}px Consolas, monospace`; g.textAlign = 'left';
      g.fillText(opts.label || ('prototype  ·  ' + w + 'x' + h + '  ·  seed ' + seed), Math.max(8, W * 0.015), H - Math.max(5, H * 0.018));
    }
    const url = c.toDataURL('image/jpeg', 0.86);
    cache.set(key, url);
    return url;
  }
  App.mockImage = mockImage;

  App.mockTransport = () => {
    const listeners = new Map();
    const emit = (msg) => setTimeout(() => (listeners.get(msg.type) || []).forEach((f) => f(JSON.parse(JSON.stringify(msg)))), 0);
    const now = () => new Date().toISOString();
    const ago = (min) => new Date(Date.now() - min * 60000).toISOString();
    const uid = () => Math.random().toString(36).slice(2, 10);
    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
    const OUT = 'C:/path/to/thumbnail-ai-roblox/Outputs/';

    const state = {
      engineScenario: 'demo',
      failNext: false,
      settings: { engine_mode: 'auto', active_lora: 'top-style-v1', effort: 'high', mode: 'thumbnail', icon_size: 1024, count: 2, ab_test: false, web_search: true, notify: true },
      sessions: [], trash: [], uploads: new Map(), queue: [], running: null,
      loras: [{ name: 'top-style-v1', size: 151000000, modified: ago(60 * 26) }, { name: 'icons-v2', size: 76000000, modified: ago(60 * 3) }],
      job: null,
      rules: {
        'ctr_alto.md': '# What raises CTR\n\n- One subject, big, filling 40% or more of the image.\n- A face with a strong emotion looking at the camera.\n- High contrast between subject and background.\n- At least 3 things you do in the game are visible.\n- Two or three words of text at most, huge, with an outline.\n',
        'ctr_baixo.md': '# What lowers CTR\n\n- Busy scenes with no focus.\n- Long or thin text that disappears at small size.\n- Washed out colors, subject and background in the same tone.\n',
        'thumbnail.md': '# Thumbnail 1920x1080\n\n- Subject on the left third, text on the right third.\n',
        'icon.md': '# Icon\n\n- One character or object, centered, filling the frame.\n- No text, or one word at most.\n',
        'avoid_ai_look.md': '# Avoid the AI look\n\n- No melted hands or extra fingers on avatars.\n- No glossy plastic skin; Roblox avatars are matte and blocky.\n- No garbled text.\n',
      },
      library: [],
    };

    // ---- sample library ----
    const games = [
      ['Pet Hatchery Tycoon', 'Tycoon', 'user', 'HATCH'], ['Drift Ring Simulator', 'Simulator', 'user', 'DRIFT'], ['Pet Hatch Legends', 'Simulator', 'alto', 'RARE'],
      ['Lift To Rebirth', 'Simulator', 'alto', 'LIFT'], ['Cash Conveyor', 'Tycoon', 'alto', 'RICH'], ['Fish Clicker', 'Incremental', 'medio', 'REEL'],
      ['Tower Grind', 'Obby', 'baixo', 'CLIMB'], ['Sword Merge', 'Incremental', 'alto', 'MERGE'],
    ];
    games.forEach((gm, i) => {
      state.library.push({ id: 'mock-thumb-' + i, kind: 'thumbnail', url: mockImage(100 + i, 480, 270, { word: gm[3], label: gm[0] }), width: 768, height: 432,
        source: gm[2] === 'user' ? 'user' : 'roblox-top', game: { name: gm[0], genre: gm[1] }, metrics: gm[2] === 'user' ? {} : { playing: Math.round(120000 / (i + 1)), visits: 900000000 / (i + 1), rank: i + 1 },
        tier: gm[2], caption: 'Big blocky avatar, three game actions, bold two word text', tags: ['avatar', 'big text'], notes: '' });
    });
    games.slice(0, 6).forEach((gm, i) => {
      state.library.push({ id: 'mock-icon-' + i, kind: 'icon', url: mockImage(300 + i, 256, 256, { label: gm[0] }), width: 512, height: 512, source: 'roblox-top', game: { name: gm[0], genre: gm[1] },
        metrics: { playing: Math.round(90000 / (i + 1)), rank: i + 1 }, tier: i === 3 ? 'medio' : 'alto', caption: 'icon: ' + gm[0], tags: ['icon'], notes: '' });
    });

    // ---- sample conversations ----
    const doneTurn = (prompt, params, seed, minutesAgo, text, labels) => {
      const started = ago(minutesAgo), finished = new Date(new Date(started).getTime() + 41000).toISOString();
      const id = uid();
      return {
        id, rev: 5, created: started, started, finished, elapsed: 41, prompt, attachments: [], params: Object.assign({ lora: 'top-style-v1' }, params), state: 'done', demo: true,
        blocks: [
          { type: 'activity', kind: 'reading_references', message: 'Read 6 references', state: 'done', thumbs: state.library.slice(0, 5).map((x) => x.url) },
          { type: 'activity', kind: 'planning', message: 'Planned the thumbnail', state: 'done' },
          { type: 'text', text },
          { type: 'activity', kind: 'generating', message: 'Generated ' + params.count + ' images', state: 'done' },
          { type: 'activity', kind: 'reviewing', message: 'Reviewed against CTR and AI-look rules', state: 'done' },
        ],
        images: Array.from({ length: params.count }, (_, i) => ({ id: id + '-' + i, url: mockImage(labels ? seed : seed + i, params.size[0], params.size[1], { variant: labels ? i : 0, word: 'HATCH' }), path: OUT + 'egg-' + (seed + i) + '.png', width: params.size[0], height: params.size[1],
          label: labels ? 'ABCD'[i] : null, changes: labels ? labels[i] : null, seed: labels ? seed : seed + i })),
        seed, prompt_used: 'Roblox game thumbnail 16:9. ' + prompt + '. Blocky Roblox avatars, one big subject, three game actions visible, bold two word text, high contrast.',
      };
    };
    state.sessions.push({ id: uid(), title: 'Pet hatchery A/B test', created: ago(50), updated: ago(42), place: null,
      turns: [doneTurn('Pet hatchery tycoon thumbnail, A/B test the background color', { mode: 'thumbnail', size: [1920, 1080], effort: 'high', count: 2, ab_test: true, seed: null }, 48213, 50,
        "A/B plan: **same seed and layout**, only the background changes.\n\n- **Hero:** Bacon Hair hatching a giant golden egg\n- **3 game actions:** hatching, upgrading the conveyor, collecting cash\n- **Text:** HATCH, white with a dark outline", ['Original', 'Warmer background'])] });
    state.sessions.push({ id: uid(), title: 'Drift ring icon', created: ago(60 * 26), updated: ago(60 * 26), place: null,
      turns: [doneTurn('Icon: Noob drifting in a circle of cars', { mode: 'icon', size: [1024, 1024], effort: 'medium', count: 1, seed: null }, 7731, 60 * 26,
        "Icon plan:\n\n- One **Noob** in a red car, centered, filling the frame\n- Tire marks forming a circle\n- No text", null)] });

    const status = () => {
      const sc = state.engineScenario;
      const forced = state.settings.engine_mode === 'demo';
      const mode = forced || sc === 'demo' ? 'demo' : 'real';
      const ok = (b, p) => ({ ok: b, path: p });
      return {
        mode, train_mode: mode,
        engine: { state: sc === 'demo' ? 'missing' : sc === 'model_missing' ? 'model_missing' : 'ready',
          checks: { python: ok(sc !== 'demo', 'C:\\Users\\YOUR_USER\\ThumbAI\\venv\\Scripts\\python.exe'), brain: ok(sc !== 'demo', 'Thumbnail\\Model\\brain\\thumbbrain'),
            engine: ok(sc !== 'demo', 'Thumbnail\\Model\\engine\\thumbengine'), model: ok(sc === 'real', 'Thumbnail\\Model\\flux-3-image-klein-Q8_0.gguf') } },
        trainer: { state: sc === 'demo' ? 'missing' : 'ready' },
        settings: state.settings,
        paths: { outputs: 'C:\\path\\to\\thumbnail-ai-roblox\\Outputs', appdata: 'C:\\Users\\YOUR_USER\\ThumbAI\\app', project: 'C:\\path\\to\\thumbnail-ai-roblox' },
        version: '0.2.0 (prototype)',
      };
    };
    const summary = (s) => ({ id: s.id, title: s.title, updated: s.updated, running: s.turns.some((x) => x.state === 'running' || x.state === 'queued') });
    const findTurn = (id) => { for (const s of state.sessions) { const tt = s.turns.find((x) => x.id === id); if (tt) return [s, tt]; } return [null, null]; };
    const findImage = (id) => { for (const s of state.sessions) for (const T of s.turns) for (const im of T.images || []) if (im.id === id) return [T, im]; return [null, null]; };
    const pushTurn = (s, T) => { T.rev = (T.rev || 0) + 1; emit({ type: 'turn', session_id: s.id, turn: T }); };

    // ---- simulated brain ----
    const STEPS = { low: 8, medium: 14, high: 20, xhigh: 28 };
    const PT = /[ãõçáéíóúâêô]|\b(que|uma|com|para|não|jogo|quero|muda|fundo)\b/i;
    async function runNext() {
      if (state.running || !state.queue.length) return;
      const { s, T } = state.queue.shift();
      if (T.state !== 'queued') return runNext();
      state.running = T;
      T.state = 'running'; T.started = now(); T.blocks = [];
      pushTurn(s, T);
      const alive = () => T.state === 'running';
      const pace = { low: 0.55, medium: 0.8, high: 1, xhigh: 1.25 }[T.params.effort] || 1;
      const pt = PT.test(T.prompt || '');
      const act = async (kind, message, thumbs, ms) => {
        if (!alive()) return;
        T.blocks.forEach((b) => { if (b.type === 'activity' && b.state === 'running') b.state = 'done'; });
        T.blocks.push({ type: 'activity', kind, message, thumbs: thumbs || [], state: 'running' });
        pushTurn(s, T);
        await sleep(ms * pace);
      };
      const say = async (text) => {
        for (const chunk of text.match(/\S+\s*|\s+/g) || []) {
          if (!alive()) return;
          const last = T.blocks[T.blocks.length - 1];
          if (last && last.type === 'text') last.text += chunk; else T.blocks.push({ type: 'text', text: chunk });
          emit({ type: 'delta', session_id: s.id, turn_id: T.id, text: chunk });
          await sleep(26 * pace);
        }
      };
      const files = T.attachments.filter((a) => a.kind === 'place');
      for (const f of files) await act('analyzing_place', (pt ? 'Analisando a place ' : 'Analyzing place ') + f.name, [], 1500);
      if (s.place && s.place.name && !files.length) await act('analyzing_place', 'Analyzing place ' + s.place.name, [], 800);
      const refs = T.attachments.filter((a) => a.kind !== 'place').map((a) => a.url).concat(state.library.filter((x) => x.kind === T.params.mode).map((x) => x.url)).slice(0, 6);
      if (T.context_image) refs.unshift(T.context_image.url);
      await act('reading_references', (pt ? 'Lendo ' : 'Reading ') + refs.length + (pt ? ' referências' : ' references'), refs.slice(0, 6), 1600);
      if (state.settings.web_search && (T.params.effort === 'high' || T.params.effort === 'xhigh' || /meme|trend|search/i.test(T.prompt))) {
        await act('searching_web', pt ? 'Pesquisando na internet: thumbnails de simulador em alta' : 'Searching the web: trending simulator thumbnails', [], 1400);
      }
      await act('planning', pt ? 'Planejando a thumbnail' : 'Planning the thumbnail', [], 300);
      const intro = T.context_image ? (pt ? 'Editando **' + (T.context_image.label || 'a imagem') + '**. Mesma composição, só muda o que você pediu.\n\n' : 'Editing **' + (T.context_image.label || 'the image') + '**. Same composition, only what you asked changes.\n\n')
        : (pt ? 'Plano para uma thumbnail que continua legível pequena:\n\n' : "Here's the plan for a thumbnail that still reads at small size:\n\n");
      const plan = pt
        ? '- **Herói:** Bacon Hair gigante com cara de susto, terço esquerdo\n- **3 coisas do jogo:** chocar ovos, melhorar a esteira, coletar dinheiro\n- **Texto:** no máximo duas palavras, brancas com contorno\n- **Visual:** estilo Roblox, nada realista'
        : '- **Hero:** a giant Bacon Hair with a shocked face, left third\n- **3 things you do in the game:** hatch eggs, upgrade the conveyor, collect cash\n- **Text:** two words max, white with a thick outline\n- **Look:** blocky Roblox props, nothing realistic or glossy';
      await say(intro + plan + (T.params.ab_test ? (pt ? '\n\n**Teste A/B:** mesma seed e layout, uma mudança por variação.' : '\n\n**A/B test:** same seed and layout, one change per variant.') : ''));
      if (state.failNext && alive()) {
        state.failNext = false;
        T.state = 'error'; T.finished = now();
        T.blocks.forEach((b) => { if (b.type === 'activity' && b.state === 'running') b.state = 'error'; });
        T.error = { message: App.t('errors.vram'), detail: 'torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 1.20 GiB.\nGPU 0 has a total capacity of 8.00 GiB of which 412.00 MiB is free.' };
        pushTurn(s, T);
      }
      const [w, hh] = T.params.size;
      const seed = T.params.seed != null ? T.params.seed : Math.floor(Math.random() * 99999);
      if (alive()) {
        await act('generating', (pt ? 'Gerando ' : 'Generating ') + T.params.count + (pt ? ' imagens' : T.params.count > 1 ? ' images' : ' image'), [], 0);
        const total = STEPS[T.params.effort] || 20;
        emit({ type: 'progress', session_id: s.id, turn_id: T.id, gen_status: 'Loading model (demo)' });
        await sleep(600);
        for (let i = 1; alive() && i <= total; i++) {
          emit({ type: 'progress', session_id: s.id, turn_id: T.id, gen_status: null, step: i, total, preview: i >= 2 ? mockImage(seed, w, hh, { small: true, label: '' }) : null });
          await sleep((120 + Math.random() * 60) * pace);
        }
      }
      const changes = pt ? ['Original', 'Fundo mais quente', 'Fundo mais frio', 'Mais contraste'] : ['Original', 'Warmer background', 'Cooler background', 'Higher contrast'];
      const images = Array.from({ length: T.params.count }, (_, i) => ({ id: T.id + '-' + i, url: mockImage(T.params.ab_test ? seed : seed + i, w, hh, { variant: T.params.ab_test ? i : 0 }), path: OUT + 'demo-' + seed + '-' + i + '.png', width: w, height: hh,
        label: T.params.ab_test ? 'ABCD'[i] : null, changes: T.params.ab_test ? changes[i] : null, seed: T.params.ab_test ? seed : seed + i }));
      if (alive()) await act('reviewing', pt ? 'Revisando com as regras de CTR e de visual de IA' : 'Reviewing against CTR and AI-look rules', images.map((x) => x.url), 1100);
      if (alive()) await say(T.params.ab_test ? (pt ? '\n\nPronto. Suba as variações no teste de thumbnails do Roblox.' : '\n\nDone. Upload the variants to the Roblox thumbnail test and keep the winner.') : (pt ? '\n\nPronto. Clique numa imagem para continuar editando.' : '\n\nDone. Click an image to keep editing it.'));
      if (alive()) {
        T.blocks.forEach((b) => { if (b.type === 'activity' && b.state === 'running') b.state = 'done'; });
        T.state = 'done'; T.finished = now(); T.elapsed = (new Date(T.finished) - new Date(T.started)) / 1000; T.seed = seed; T.images = images;
        T.prompt_used = 'Roblox ' + (T.params.mode === 'icon' ? 'game icon' : 'game thumbnail 16:9') + '. ' + (T.prompt || 'From the references') + '. Blocky Roblox avatars, three game actions visible, bold two word text, high contrast. (prototype)';
        pushTurn(s, T);
      }
      s.updated = now();
      state.running = null;
      emit({ type: 'sessions' });
      runNext();
    }

    // ---- simulated training ----
    async function runJob(kind, opts) {
      const j = state.job = { id: uid(), kind, state: 'running', started: now(), status: 'Starting', step: 0, total: 0, log: [] };
      const push = () => emit({ type: 'train', job: Object.assign({}, j, { log: undefined }) });
      const log = (text, level) => { j.log.push({ text, level }); emit({ type: 'train_log', job_id: j.id, text, level }); };
      push();
      log('$ python -m thumbtrain ' + (kind === 'dataset' ? 'build-dataset --kinds ' + opts.kinds.join(',') + ' --tiers ' + opts.tiers.join(',') : 'train --profile ' + opts.profile), 'status');
      const total = kind === 'dataset' ? 24 : 200;
      const phases = kind === 'dataset' ? ['Reading index.jsonl', 'Copying images', 'Writing captions'] : ['Loading base model', 'Preparing dataset', 'Training'];
      for (const ph of phases.slice(0, 2)) { if (j.state !== 'running') return; j.status = ph; push(); log(ph, 'status'); await sleep(700); }
      j.status = phases[2]; j.total = total; push(); log(phases[2], 'status');
      for (let i = 1; i <= total && j.state === 'running'; i++) {
        j.step = i;
        if (i % (kind === 'dataset' ? 1 : 4) === 0) push();
        if (kind === 'dataset') log('image ' + i + '/' + total + '  mock-' + i + '.png  caption ok');
        else if (i % 10 === 0) log('step ' + i + '/' + total + '  loss ' + (0.21 - i * 0.0006 + Math.random() * 0.01).toFixed(4) + '  lr 1.0e-4');
        await sleep(kind === 'dataset' ? 90 : 60);
      }
      if (j.state !== 'running') return;
      j.state = 'done'; j.finished = now(); j.status = '';
      log(kind === 'train' ? 'Prototype: no LoRA was saved.' : 'Dataset ready: ' + total + ' images', 'ok');
      push();
    }

    const noDialog = () => { const e = new Error('no dialog'); e.code = 'no_dialog'; throw e; };
    const api = {
      kind: 'mock',
      state,
      async call(method, p) {
        p = p || {};
        await sleep(20 + Math.random() * 40);
        switch (method) {
          case 'status': case 'recheck': return status();
          case 'focus_state': case 'open_url': case 'copy_image': return true;
          case 'save_image_as': case 'save_images': return noDialog();
          case 'settings_set':
            Object.assign(state.settings, p);
            if ('engine_mode' in p) emit({ type: 'status', status: status() });
            if ('active_lora' in p) emit({ type: 'loras', loras: { items: state.loras, active: state.settings.active_lora } });
            return state.settings;
          case 'sessions_list': {
            const q = (p.query || '').toLowerCase();
            return state.sessions.filter((s) => !q || (s.title + ' ' + s.turns.map((x) => x.prompt + ' ' + (x.blocks || []).map((b) => b.text || '').join(' ')).join(' ')).toLowerCase().includes(q))
              .sort((a, b) => (b.updated > a.updated ? 1 : -1)).map(summary);
          }
          case 'session_get': { const s = state.sessions.find((x) => x.id === p.id); if (!s) throw new Error('Chat not found'); return JSON.parse(JSON.stringify(s)); }
          case 'session_rename': { const s = state.sessions.find((x) => x.id === p.id); if (s) s.title = p.title; return true; }
          case 'session_delete': { const i = state.sessions.findIndex((x) => x.id === p.id); if (i >= 0) state.trash.push(state.sessions.splice(i, 1)[0]); return true; }
          case 'session_restore': { const i = state.trash.findIndex((x) => x.id === p.id); if (i >= 0) state.sessions.push(state.trash.splice(i, 1)[0]); return true; }
          case 'session_set_place': { const s = state.sessions.find((x) => x.id === p.id); if (s) s.place = p.place; return true; }
          case 'place_lookup': {
            await sleep(900);
            const id = Number(p.query);
            return { ok: true, place_id: id, universe_id: id + 1000, name: 'Pet Hatchery Tycoon', genre: 'Tycoon', description: 'Hatch eggs, upgrade the factory, become the richest.', icon_url: mockImage(id % 9999, 150, 150, { label: '' }) };
          }
          case 'generate': {
            let s = state.sessions.find((x) => x.id === p.session_id);
            if (!s) {
              const title = (p.prompt || 'Attachments').split(/\s+/).slice(0, 6).join(' ');
              s = { id: uid(), title: title.charAt(0).toUpperCase() + title.slice(1), created: now(), updated: now(), place: p.place || null, turns: [] };
              state.sessions.push(s);
            }
            if (p.place) s.place = p.place;
            const atts = (p.attachments || []).map((id) => state.uploads.get(id)).filter(Boolean);
            let ctx = null;
            if (p.context_image) { const [srcT, im] = findImage(p.context_image); if (im) ctx = { id: im.id, url: im.url, path: im.path, label: im.label, turn_id: srcT.id, seed: im.seed }; }
            const params = Object.assign({}, p.params, { lora: state.settings.active_lora });
            if (params.ab_test && params.count < 2) params.count = 2;
            if (ctx && params.seed == null) params.seed = ctx.seed;
            const T = { id: uid(), rev: 0, created: now(), prompt: p.prompt || '', attachments: atts, context_image: ctx, params, state: 'queued', blocks: [],
              demo: status().mode === 'demo', queue_reason: state.running ? 'generation' : null };
            s.turns.push(T);
            s.updated = now();
            state.queue.push({ s, T });
            setTimeout(runNext, 260);
            return { session: summary(s), turn: JSON.parse(JSON.stringify(T)) };
          }
          case 'cancel': {
            const [s, T] = findTurn(p.turn_id);
            if (T && (T.state === 'running' || T.state === 'queued')) {
              T.state = 'cancelled'; T.finished = now();
              (T.blocks || []).forEach((b) => { if (b.type === 'activity' && b.state === 'running') b.state = 'cancelled'; });
              pushTurn(s, T); if (state.running === T) state.running = null; emit({ type: 'sessions' }); setTimeout(runNext, 50);
            }
            return true;
          }
          case 'characters_list': return ['Bacon Hair (boy)', 'Bacon Hair (girl)', 'Noob', 'Robloxian 2.0', 'Guest', 'Builderman'].map((n, i) => ({ id: 'char-' + i, name: n, role: 'Roblox avatar render', url: mockImage(900 + i, 160, 160, { label: '' }), thumb_url: mockImage(900 + i, 160, 160, { label: '' }) }));
          case 'attach_character': { const i = Number(String(p.id).split('-')[1]); const names = ['Bacon Hair (boy)', 'Bacon Hair (girl)', 'Noob', 'Robloxian 2.0', 'Guest', 'Builderman']; const r = { id: uid(), kind: 'image', name: names[i], character: names[i], url: mockImage(900 + i, 160, 160, { label: '' }), path: 'References/knowledge/avatars/' + p.id + '.png', width: 420, height: 420 }; state.uploads.set(r.id, r); return r; }
          case 'loras_list': return { items: state.loras, active: state.settings.active_lora };
          case 'open_path': App.toast('Prototype: would open ' + String(p.path).split(/[\\/]/).slice(-2).join('\\')); return true;
          case 'open_window': window.open(location.pathname + '?app=' + (p.app === 'studio' ? 'studio' : 'gerador'), '_blank'); return true;
          case 'library_list': return { root_exists: true, root: 'References', items: state.library };
          case 'library_update': { const it = state.library.find((x) => x.id === p.id); if (it) { if (p.tier) it.tier = p.tier; if ('notes' in p) it.notes = p.notes; } return it; }
          case 'inbox_add': {
            p.items.forEach((x) => {
              const up = state.uploads.get(x.upload_id);
              state.library.unshift({ id: 'user-' + uid(), kind: x.kind, url: up ? up.url : '', width: up && up.width, height: up && up.height, source: 'user', game: { name: x.name.replace(/\.\w+$/, '') }, metrics: {}, tier: x.tier, caption: '', tags: [], notes: x.note || '' });
            });
            setTimeout(() => emit({ type: 'library' }), 400);
            return { added: p.items.length, ingest: 'started' };
          }
          case 'rules_list': return { items: Object.keys(state.rules).map((name) => ({ name, size: state.rules[name].length })) };
          case 'rules_read': return { name: p.name, text: state.rules[p.name] || '' };
          case 'rules_write': state.rules[p.name] = p.text; return true;
          case 'rules_create': if (state.rules[p.name] == null) state.rules[p.name] = ''; return { name: p.name };
          case 'train_state': return { job: state.job };
          case 'train_dataset': if (state.job && state.job.state === 'running') throw new Error('Training is already running.'); runJob('dataset', p); return { job: Object.assign({}, state.job, { log: [] }) };
          case 'train_start': if (state.job && state.job.state === 'running') throw new Error('Training is already running.'); runJob('train', p); return { job: Object.assign({}, state.job, { log: [] }) };
          case 'train_stop': if (state.job && state.job.state === 'running') { state.job.state = 'cancelled'; state.job.finished = now(); emit({ type: 'train', job: state.job }); } return true;
          default: throw new Error('Unknown method: ' + method);
        }
      },
      async upload(file, onProgress) {
        const isPlace = /\.(rbxl|rbxlx)$/i.test(file.name || '');
        for (let k = 1; k <= 5; k++) { await sleep(isPlace ? 220 : 70); if (onProgress) onProgress(k / 5); }
        const url = isPlace ? null : URL.createObjectURL(file);
        const dims = isPlace ? [0, 0] : await new Promise((res) => { const im = new Image(); im.onload = () => res([im.naturalWidth, im.naturalHeight]); im.onerror = () => res([0, 0]); im.src = url; });
        const r = { id: uid(), kind: isPlace ? 'place' : 'image', name: file.name, url, path: 'C:/Users/YOUR_USER/ThumbAI/app/attachments/' + file.name, width: dims[0], height: dims[1], size: file.size };
        state.uploads.set(r.id, r);
        return r;
      },
      on(type, fn) {
        if (!listeners.has(type)) listeners.set(type, []);
        listeners.get(type).push(fn);
        return () => listeners.set(type, listeners.get(type).filter((f) => f !== fn));
      },
    };
    App.mock = api;
    return api;
  };
})();
