// ÆRx Player — web: osciloscopio de la portada, pestañas, copiar y descargas.
'use strict';

const REPO = 'fredycibersec/aerx-player';

// ── Osciloscopio de la portada ───────────────────────────────────────────────
// La misma idea que el visualizador por defecto de la app: una línea que sigue
// la música, aquí con una "señal" sintética que respira despacio.
function startScope() {
  const canvas = document.querySelector('.scope');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)');
  let w = 0, h = 0, dpr = 1, raf = 0, visible = true;

  // Puntero "pegajoso": cerca de la línea, esta se deja atraer un poco hacia
  // él y lo sigue con algo de retraso; al alejarse vuelve a su sitio con
  // suavidad. El tirón se limita para que sea un gesto, no un arrastre.
  const STICK = { radius: 70, reach: 120, pull: 0.45, max: 28 };
  const hover = { x: 0, y: 0, tx: 0, ty: 0, k: 0, target: 0 };

  function onPointer(e) {
    const r = canvas.getBoundingClientRect();
    const x = e.clientX - r.left, y = e.clientY - r.top;
    // Solo cuenta si el puntero está sobre la franja (con un margen vertical).
    const near = x >= 0 && x <= r.width && y >= -STICK.radius && y <= r.height + STICK.radius;
    hover.target = near ? 1 : 0;
    if (near) {
      if (hover.k < 0.02) { hover.x = x; hover.y = y; }   // entra: sin "salto" desde lejos
      hover.tx = x; hover.ty = y;
    }
  }
  window.addEventListener('pointermove', onPointer, { passive: true });
  document.documentElement.addEventListener('pointerleave', () => { hover.target = 0; });

  function resize() {
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = canvas.clientWidth; h = canvas.clientHeight;
    canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function gradient() {
    const g = ctx.createLinearGradient(0, 0, w, 0);
    [[0, '#06D9FF'], [.3, '#00BFFF'], [.58, '#4169FF'], [.8, '#8B5CF6'], [1, '#EC22FF']]
      .forEach(([o, c]) => g.addColorStop(o, c));
    return g;
  }

  function signal(x, t) {
    // Suma de senos con envolvente: graves lentos, medios y un poco de "aire".
    const env = 0.55 + 0.45 * Math.sin(t * 0.35 + x * 0.9);
    return env * (
      0.55 * Math.sin(x * 4.1 + t * 1.3) +
      0.25 * Math.sin(x * 9.7 - t * 2.1) +
      0.12 * Math.sin(x * 23.0 + t * 3.4) +
      0.08 * Math.sin(x * 47.0 - t * 5.0)
    );
  }

  function draw(t) {
    ctx.clearRect(0, 0, w, h);
    const base = h * 0.5;
    const amp = h * 0.36;
    const g = gradient();
    const steps = Math.max(120, Math.round(w / 6));

    // El punto de enganche persigue al puntero con retraso (la "pegajosidad")
    // y la intensidad entra y sale despacio.
    hover.x += (hover.tx - hover.x) * 0.12;
    hover.y += (hover.ty - hover.y) * 0.12;
    hover.k += (hover.target - hover.k) * (hover.target ? 0.08 : 0.05);

    const lineAt = u => base - signal(u * 3, t) * amp * Math.sin(Math.PI * u) ** 1.4;
    let pullY = 0;
    if (hover.k > 0.001 && w > 0) {
      const d = hover.y - lineAt(hover.x / w);
      // Solo se engancha si el puntero está cerca de la línea, no en toda la franja.
      const closeness = Math.max(0, 1 - Math.abs(d) / STICK.reach);
      pullY = Math.max(-STICK.max, Math.min(STICK.max, d * STICK.pull * closeness)) * hover.k;
    }

    const path = () => {
      ctx.beginPath();
      for (let i = 0; i <= steps; i++) {
        const u = i / steps, x = u * w;
        // Más amplitud en el centro, plana en los extremos (como en la app).
        let y = lineAt(u);
        if (pullY) {
          const dx = (x - hover.x) / STICK.radius;
          y += pullY * Math.exp(-dx * dx);   // campana alrededor del puntero
        }
        i ? ctx.lineTo(x, y) : ctx.moveTo(x, y);
      }
    };

    ctx.lineJoin = 'round';
    ctx.strokeStyle = g;
    ctx.globalAlpha = 0.18; ctx.lineWidth = 14; path(); ctx.stroke();   // halo
    ctx.globalAlpha = 0.9;  ctx.lineWidth = 2.5; path(); ctx.stroke();  // línea
    ctx.globalAlpha = 1;
  }

  function frame(ms) {
    draw(ms / 1000);
    raf = visible && !reduce.matches ? requestAnimationFrame(frame) : 0;
  }

  function restart() {
    cancelAnimationFrame(raf);
    if (reduce.matches) { draw(2.2); return; }   // una imagen fija
    if (visible) raf = requestAnimationFrame(frame);
  }

  new ResizeObserver(() => { resize(); restart(); }).observe(canvas);
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; restart(); }).observe(canvas);
  document.addEventListener('visibilitychange', () => { visible = !document.hidden; restart(); });
  reduce.addEventListener('change', restart);
}

// ── Pestañas accesibles (flechas, Inicio/Fin) ────────────────────────────────
function setupTabs(list, onSelect) {
  const tabs = [...list.querySelectorAll('[role="tab"]')];
  function select(tab, focus) {
    tabs.forEach(t => {
      const on = t === tab;
      t.setAttribute('aria-selected', on);
      t.tabIndex = on ? 0 : -1;
    });
    onSelect(tab);
    if (focus) tab.focus();
  }
  tabs.forEach((tab, i) => {
    tab.addEventListener('click', () => select(tab, false));
    tab.addEventListener('keydown', e => {
      const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: tabs.length - 1 }[e.key];
      if (next === undefined) return;
      e.preventDefault();
      select(tabs[(next + tabs.length) % tabs.length], true);
    });
  });
}

function setupGallery() {
  const list = document.querySelector('.gallery .tabs');
  const stage = document.getElementById('shot');
  if (!list || !stage) return;
  const img = stage.querySelector('img');
  const caption = stage.querySelector('figcaption');
  setupTabs(list, tab => {
    stage.setAttribute('aria-labelledby', tab.id);
    if (img.getAttribute('src') === tab.dataset.src) return;
    img.classList.add('is-loading');
    img.onload = () => img.classList.remove('is-loading');
    img.width = +tab.dataset.w; img.height = +tab.dataset.h;
    img.src = tab.dataset.src;
    caption.textContent = tab.dataset.caption;
  });
}

function setupInstallTabs() {
  const list = document.querySelector('.install .tabs');
  if (!list) return;
  setupTabs(list, tab => {
    list.querySelectorAll('[role="tab"]').forEach(t => {
      document.getElementById(t.getAttribute('aria-controls')).hidden = t !== tab;
    });
  });
}

// ── Copiar comandos ──────────────────────────────────────────────────────────
function setupCopy() {
  document.querySelectorAll('pre .copy').forEach(btn => {
    btn.addEventListener('click', async () => {
      const text = btn.parentElement.querySelector('code').textContent.trim();
      try {
        await navigator.clipboard.writeText(text);
        btn.textContent = 'Copiado';
      } catch {
        btn.textContent = 'Selecciónalo y cópialo';
      }
      setTimeout(() => { btn.textContent = 'Copiar'; }, 1800);
    });
  });
}

// ── Descargas de la última versión ───────────────────────────────────────────
// Los botones apuntan por defecto a la página de releases; si la API responde,
// se enlaza directamente al fichero y se muestran la versión y el tamaño.
async function setupDownloads() {
  try {
    const res = await fetch(`https://api.github.com/repos/${REPO}/releases/latest`,
                            { headers: { Accept: 'application/vnd.github+json' } });
    if (!res.ok) return;
    const rel = await res.json();
    const version = String(rel.tag_name || '').replace(/^v/, '');
    const pick = re => (rel.assets || []).find(a => re.test(a.name));
    const assets = { deb: pick(/_all\.deb$/), flatpak: pick(/\.flatpak$/) };
    const mb = n => (n / 1048576).toLocaleString('es-ES', { maximumFractionDigits: 1 }) + ' MB';
    const safe = u => typeof u === 'string' && u.startsWith(`https://github.com/${REPO}/releases/download/`);

    for (const [kind, asset] of Object.entries(assets)) {
      if (!asset || !safe(asset.browser_download_url)) continue;
      document.querySelectorAll(`[data-asset="${kind}"]`).forEach(a => {
        a.href = asset.browser_download_url;
        const sub = a.querySelector('.btn-sub');
        if (sub) sub.textContent += `, ${mb(asset.size)}`;
      });
      document.querySelectorAll(`[data-asset-name="${kind}"]`).forEach(s => { s.textContent = asset.name; });
      document.querySelectorAll(`[data-cmd="${kind}"]`).forEach(c => {
        c.textContent = c.textContent.replace(/aerx-player_\*(_all\.deb|\.flatpak)/, asset.name);
      });
    }
    if (version) {
      document.querySelectorAll('[data-version]').forEach(v => { v.textContent = `Versión ${version}`; });
    }
  } catch {
    // Sin red o sin API: los enlaces a la página de releases siguen funcionando.
  }
}

startScope();
setupGallery();
setupInstallTabs();
setupCopy();
setupDownloads();
