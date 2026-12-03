// Loaded with ?audit: checks R5 (contrast), R6 (type scale), R9 (control size), R1 (map share), R2 (panel fold).
window.addEventListener('load', () => setTimeout(() => {
  if (new URLSearchParams(location.search).get('theme') === 'dark') document.documentElement.dataset.theme = 'dark';
  const rgb = (s) => (s.match(/[\d.]+/g) || []).map(Number);
  const lin = (c) => { c /= 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
  const lum = ([r, g, b]) => 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const bg = (el) => { for (let e = el; e; e = e.parentElement) { const c = rgb(getComputedStyle(e).backgroundColor); if (c.length >= 3 && (c[3] ?? 1) > 0.5) return c; } return [255, 255, 255]; };
  const sizes = new Set(), weights = new Set(), fams = new Set(), fails = [], small = [];
  for (const el of document.querySelectorAll('body *')) {
    if (el.closest('svg') || el.offsetParent === null) continue;
    const own = [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
    const cs = getComputedStyle(el);
    if (own) {
      const fs = parseFloat(cs.fontSize), fw = +cs.fontWeight;
      sizes.add(fs); weights.add(fw); fams.add(cs.fontFamily.split(',')[0].replace(/"/g, ''));
      const r = ratio(rgb(cs.color), bg(el)); const large = fs >= 18 || (fs >= 14 && fw >= 700);
      if (r < (large ? 3 : 4.5)) fails.push(el.textContent.trim().slice(0, 30) + ' ' + r.toFixed(2));
    }
    if ((el.tagName === 'BUTTON' || el.getAttribute('role') === 'button') && el.getBoundingClientRect().height < 32) small.push((el.textContent.trim() || el.getAttribute('aria-label') || el.className).slice(0, 20) + ':' + Math.round(el.getBoundingClientRect().height));
  }
  const map = document.querySelector('.map')?.getBoundingClientRect();
  const panel = document.querySelector('aside .content');
  const out = {
    sizes: [...sizes].sort((a, b) => a - b), weights: [...weights].sort(), families: [...fams],
    contrastFails: fails, smallControls: small,
    mapShare: map ? +(100 * map.width * map.height / (innerWidth * innerHeight)).toFixed(1) : null,
    panelOverflowPx: panel ? Math.round(panel.lastElementChild.getBoundingClientRect().bottom + 20 - innerHeight) : null,
    tabsOverflowPx: (() => { const t = document.querySelector('.tabs'); return t ? t.scrollWidth - t.clientWidth : null; })(),
    viewport: [innerWidth, innerHeight], textNodes: document.querySelectorAll('body *').length,
  };
  const pre = document.createElement('pre'); pre.id = 'audit'; pre.textContent = JSON.stringify(out); document.body.appendChild(pre);
}, 300));
