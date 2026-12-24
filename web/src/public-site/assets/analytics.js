// SPDX-License-Identifier: Apache-2.0
(() => {
  const website = '01dd6984-379a-4bc1-9ba0-a63e914a459a';
  const origin = 'https://analytics.jesuserro.com';
  const key = 's73.analytics.consent.v1';
  const lifetime = 180 * 24 * 60 * 60 * 1000;
  const materials = new Set(['torres-amat-es', 'webc-en', 'reference-outline-es']);
  const path = location.pathname;
  const section = path === '/' ? ['/', 'Inicio']
    : path === '/read/' ? ['/read/', 'Lectura']
    : /^\/read\/torres\/[a-z0-9]+\/$/.test(path) ? ['/read/torres/', 'Torres Amat']
    : /^\/read\/webc\/[a-z0-9]+\/$/.test(path) ? ['/read/webc/', 'WEBC']
    : path === '/deep/' ? ['/deep/', 'Índice canónico']
    : path === '/atlas/' ? ['/atlas/', 'Atlas estructural']
    : path === '/atlas/similitud/' ? ['/atlas/similitud/', 'Similitud estructural']
    : path === '/atlas/conexiones/' ? ['/atlas/conexiones/', 'Conexiones bíblicas']
    : path === '/atlas/huellas-lexicas/' ? ['/atlas/huellas-lexicas/', 'Huellas léxicas']
    : path === '/atlas/similitud-textual/' ? ['/atlas/similitud-textual/', 'Similitud textual'] : null;
  if (document.documentElement.dataset.s73Mode !== 'public' ||
      location.origin !== 'https://sacra73.com' || window.top !== window || !section) return;

  const notice = document.getElementById('analytics-notice');
  const accept = document.getElementById('analytics-accept');
  const decline = document.getElementById('analytics-decline');
  const change = document.getElementById('analytics-change');
  const status = document.getElementById('analytics-status');
  const blocked = () => navigator.globalPrivacyControl === true ||
    [navigator.doNotTrack, navigator.msDoNotTrack, window.doNotTrack]
      .some(value => ['1', 'yes', 'true'].includes(String(value).toLowerCase()));

  let storageFailed = false;
  function choice() {
    try {
      const raw = localStorage.getItem(key);
      if (!raw) return null;
      let saved;
      try {
        saved = JSON.parse(raw);
      } catch {
        return null;
      }
      const now = Date.now();
      if (saved?.version !== 1 || !['accepted', 'declined'].includes(saved.choice) ||
          !Number.isSafeInteger(saved.timestamp) || saved.timestamp <= 0 ||
          saved.timestamp > now || now - saved.timestamp >= lifetime) return null;
      return saved.choice;
    } catch {
      storageFailed = true;
      return null;
    }
  }

  // Verify writes as well as reads before trusting an existing consent.
  try {
    localStorage.setItem(key + '.probe', '1');
    localStorage.removeItem(key + '.probe');
  } catch {
    storageFailed = true;
  }

  const allowed = () => !blocked() && !storageFailed && choice() === 'accepted';
  let script;
  let loaded = false;
  let pageview = false;
  let pending = null;

  // Native Umami hook: only synchronous, locally initiated events may pass.
  // Construct all fields again from constants, never forwarding tracker context.
  window.s73BeforeSend = (type, payload) => {
    if (!allowed() || type !== 'event' || !pending || payload.name !== pending.name) return null;
    const clean = { website, hostname: 'sacra73.com', url: section[0], title: section[1] };
    if (pending.name === 'download' && materials.has(pending.material)) {
      return { ...clean, name: 'download', data: { material: pending.material } };
    }
    return pending.name === undefined ? clean : null;
  };

  function track(event) {
    if (!allowed()) {
      refresh();
      return;
    }
    if (!loaded || typeof window.umami?.track !== 'function') return;
    pending = event;
    try {
      // The hook runs synchronously before Umami awaits its result.
      void window.umami.track({ website, name: event.name }).catch(() => {});
    } finally {
      pending = null;
    }
  }

  function start() {
    if (!allowed()) return;
    if (loaded) {
      if (!pageview) {
        pageview = true;
        track({});
      }
      return;
    }
    if (script) return;
    script = document.createElement('script');
    script.src = origin + '/script.js';
    script.referrerPolicy = 'no-referrer';
    script.crossOrigin = 'anonymous';
    const settings = {
      'website-id': website, 'host-url': origin, domains: 'sacra73.com',
      'auto-track': 'false', 'auto-pageview': 'false', 'do-not-track': 'true',
      'exclude-search': 'true', 'exclude-hash': 'true', 'before-send': 's73BeforeSend',
      performance: 'false', errors: 'false', 'fetch-credentials': 'omit',
    };
    for (const [name, value] of Object.entries(settings)) script.setAttribute('data-' + name, value);
    script.onload = () => {
      loaded = true;
      start(); // Consent may have changed while the script was in flight.
    };
    document.head.append(script);
  }

  function refresh() {
    const saved = choice();
    const available = !blocked() && !storageFailed;
    notice.hidden = !available || saved === 'accepted' || saved === 'declined';
    change.hidden = !available;
    const consented = available && saved === 'accepted';
    const message = consented ? 'Estadísticas aceptadas.' : 'Estadísticas desactivadas.';
    if (status.textContent !== message) status.textContent = message;
    change.textContent = consented ? 'Retirar consentimiento' : 'Cambiar elección';
    start();
  }

  function save(value) {
    const fromNotice = notice.contains(document.activeElement);
    try {
      // Remove old consent first so even a failed replacement cannot retain it.
      localStorage.removeItem(key);
      localStorage.setItem(key, JSON.stringify({ version: 1, choice: value, timestamp: Date.now() }));
    } catch {
      storageFailed = true;
    }
    refresh();
    if (fromNotice) document.getElementById('main').focus({ preventScroll: true });
  }

  notice.querySelector('a').addEventListener('click', event => {
    event.preventDefault();
    const privacy = document.getElementById('privacy');
    privacy.open = true;
    privacy.querySelector('summary').focus();
  });
  accept.addEventListener('click', event => {
    if (event.isTrusted && !blocked() && !storageFailed) save('accepted');
  });
  decline.addEventListener('click', () => save('declined'));
  change.addEventListener('click', () => {
    if (allowed()) {
      save('declined');
    } else {
      notice.hidden = false;
      accept.focus();
    }
  });
  window.addEventListener('storage', event => {
    if (event.key === key || event.key === null) refresh();
  });
  window.addEventListener('pageshow', refresh);
  window.addEventListener('focus', refresh);
  document.addEventListener('visibilitychange', refresh);

  document.addEventListener('click', event => {
    const link = event.target.closest?.('a[data-s73-download]');
    const material = link?.dataset.s73Download;
    if (event.isTrusted && path === '/' && materials.has(material)) track({ name: 'download', material });
  });

  refresh();
})();
