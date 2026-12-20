/* Escolhe o aplicativo (Gerador ou Estúdio) e, no protótipo, mostra o painel de cenários. */
(() => {
  'use strict';
  const App = window.App;
  const qs = new URLSearchParams(location.search);
  const which = qs.get('app') || (location.hash === '#studio' ? 'studio' : 'gerador');
  const root = document.getElementById('root');
  const boot = which === 'studio' ? App.Studio.boot : App.Gerador.boot;
  boot(root).then(() => {
    if (window.__PROTOTYPE__) protoPanel(which);
  }).catch((err) => {
    root.textContent = String(err && err.message ? err.message : err);
    root.style.cssText = 'padding:40px;color:#E0796A;font:14px Consolas,monospace';
  });

  // Painel do protótipo: troca de cenários para ver todos os estados sem o motor
  function protoPanel(app) {
    const { h, icon } = App;
    const m = App.mock;
    // settings_set com engine_mode faz o mock emitir o evento de status
    const set = (sc) => { m.state.engineScenario = sc; m.call('settings_set', { engine_mode: m.state.settings.engine_mode }); };
    const btn = h('button.pill', { style: { position: 'fixed', right: '16px', bottom: '16px', zIndex: 60, background: 'var(--surface-1)' } }, h('span.dot.warn'), 'Prototype');
    btn.addEventListener('click', () => {
      const items = [
        { label: 'AI scenario', header: true },
        { value: 'demo', label: 'AI not installed (demo mode)', checked: m.state.engineScenario === 'demo' },
        { value: 'real', label: 'Local AI ready', checked: m.state.engineScenario === 'real' },
        { value: 'model_missing', label: 'Model files missing', checked: m.state.engineScenario === 'model_missing' },
        { sep: true },
        { value: 'fail', label: 'Next generation fails', desc: 'Shows the error state (out of VRAM).', checked: m.state.failNext },
        { value: 'other', label: app === 'studio' ? 'Open Generator' : 'Open Training Studio', desc: 'Opens in another tab, like the app opens a second window.' },
      ];
      App.menu(btn, items, { align: 'right', onPick: (v) => {
        if (v === 'fail') { m.state.failNext = !m.state.failNext; App.toast(m.state.failNext ? 'The next generation will fail.' : 'Failure turned off.'); return; }
        if (v === 'other') { m.call('open_window', { app: app === 'studio' ? 'gerador' : 'studio' }); return; }
        set(v);
      } });
    });
    document.body.append(btn);
  }
})();
