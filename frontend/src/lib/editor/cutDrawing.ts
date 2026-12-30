import type { CutRow, CutVariant, CutView, CutWork, TerrariumWorkshop } from '../models/terrarium';

// Dimensioned drawings of the pieces to cut, as SVG text: the same drawing on screen and on paper.
// All numbers come from the backend; here they are only laid out.

const MARGIN = { left: 58, top: 18, right: 24, bottom: 52 };
const LONG = 640;
const LINE = 11.5; // room for one number

export const mm = (v: number) => String(Math.round(v * 10) / 10).replace('.', ',');
const esc = (s: string) => s.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
const n = (v: number) => String(Math.round(v * 100) / 100);

export const isEnd = (view: CutView) => view.face === 'A' || view.face === 'B';

export function viewTitle(variant: CutVariant, view: CutView): string {
  return isEnd(view) ? `Capo ${view.face} (${variant.ends[view.face === 'A' ? 0 : 1]})` : `Faccia ${view.face}`;
}

/** Pixels per mm along and across. Long thin parts are drawn thicker than they are, or nothing could be read on them. */
export function viewScale(view: CutView): { x: number; y: number; stretched: boolean } {
  if (isEnd(view)) {
    const s = Math.min(170 / view.width, 130 / view.height);
    return { x: s, y: s, stretched: false };
  }
  const s = Math.min(LONG / view.width, 280 / view.height);
  if (s * view.height >= 70) return { x: s, y: s, stretched: false };
  return { x: s, y: 70 / view.height, stretched: true };
}

/** Places for the numbers: in order, at least `gap` apart, as near as possible to their marks. */
export function spread(at: number[], gap: number, min: number, max: number): number[] {
  const out = [...at];
  for (let i = 0; i < out.length; i++) out[i] = Math.max(out[i], i ? out[i - 1] + gap : min);
  for (let i = out.length - 1; i >= 0; i--) out[i] = Math.min(out[i], i < out.length - 1 ? out[i + 1] - gap : max);
  return out;
}

export function viewSvg(view: CutView, active = ''): string {
  const s = viewScale(view);
  const w = view.width * s.x;
  const h = view.height * s.y;
  // many numbers need more room than a small end offers
  const wide = Math.max(w, (view.marks[0].length - 1) * LINE);
  const high = Math.max(h, (view.marks[1].length - 1) * LINE);
  const x0 = MARGIN.left + (wide - w) / 2;
  const y0 = MARGIN.top + (high - h) / 2;
  const X = (v: number) => x0 + v * s.x;
  const Y = (v: number) => y0 + h - v * s.y;
  const W = MARGIN.left + wide + MARGIN.right;
  const H = MARGIN.top + high + MARGIN.bottom;
  const out: string[] = [];

  const [bx, by, bw, bh] = view.body;
  out.push(
    view.round
      ? `<ellipse class="body" cx="${n(X(bx + bw / 2))}" cy="${n(Y(by + bh / 2))}" rx="${n((bw * s.x) / 2)}" ry="${n((bh * s.y) / 2)}"/>`
      : `<rect class="body" x="${n(X(bx))}" y="${n(Y(by + bh))}" width="${n(bw * s.x)}" height="${n(bh * s.y)}"/>`
  );
  const tags: string[] = [];
  const order = [...view.items].sort((a, b) => Number(b.hidden) - Number(a.hidden) || b.w * b.h - a.w * a.h);
  for (const i of order) {
    const cls = `${i.add ? 'add' : 'cut'}${i.hidden ? ' hidden' : ''}${active && i.letter === active ? ' on' : ''}`;
    const cx = X(i.x + i.w / 2);
    const cy = Y(i.y + i.h / 2);
    if (i.circle) {
      const r = (Math.min(i.w, i.h) / 2) * s.y; // round also where the length is shortened
      out.push(`<circle class="${cls}" cx="${n(cx)}" cy="${n(cy)}" r="${n(r)}"/>`);
      if (!i.hidden) out.push(`<path class="axis" d="M${n(cx - r - 3)} ${n(cy)}H${n(cx + r + 3)}M${n(cx)} ${n(cy - r - 3)}V${n(cy + r + 3)}"/>`);
    } else if (i.points) out.push(`<polygon class="${cls}" points="${i.points.map((p) => `${n(X(p[0]))},${n(Y(p[1]))}`).join(' ')}"/>`);
    else out.push(`<rect class="${cls}" x="${n(X(i.x))}" y="${n(Y(i.y + i.h))}" width="${n(Math.max(1, i.w * s.x))}" height="${n(Math.max(1, i.h * s.y))}"/>`);
    if (!i.hidden) tags.push(`<text class="tag" x="${n(cx)}" y="${n(cy + 4)}">${esc(i.letter)}</text>`);
  }

  const [along, across] = view.marks;
  const ax = spread(along.map(X), LINE, MARGIN.left, MARGIN.left + wide);
  const base = y0 + h;
  along.forEach((v, k) => {
    out.push(`<path class="dim" d="M${n(X(v))} ${n(base + 2)}V${n(base + 7)}L${n(ax[k])} ${n(base + 15)}"/>`);
    out.push(`<text class="num" transform="translate(${n(ax[k] + 3.5)} ${n(base + 18)}) rotate(-90)" text-anchor="end">${mm(v)}</text>`);
  });
  // from the lower edge up: the places are worked out downwards, then turned over
  const up = spread(across.map((v) => H - Y(v)), LINE, H - MARGIN.top - high, H - MARGIN.top).map((v) => H - v);
  across.forEach((v, k) => {
    out.push(`<path class="dim" d="M${n(x0 - 2)} ${n(Y(v))}H${n(x0 - 7)}L${n(x0 - 15)} ${n(up[k])}"/>`);
    out.push(`<text class="num" x="${n(x0 - 18)}" y="${n(up[k] + 3.5)}" text-anchor="end">${mm(v)}</text>`);
  });
  return `<svg xmlns="http://www.w3.org/2000/svg" class="cut-svg" viewBox="0 0 ${n(W)} ${n(H)}" width="${n(W)}" height="${n(H)}" role="img">${out.join('')}${tags.join('')}</svg>`;
}

/** Colours of a sheet of paper, whatever the theme around it. */
export const CUT_CSS = `
.cut-svg{background:#fff;max-width:100%;height:auto;font-family:system-ui,sans-serif}
.cut-svg .body{fill:#f3e6cf;stroke:#40352a;stroke-width:1.4}
.cut-svg .add{fill:#ffd08a;stroke:#9a5b00;stroke-width:1.3}
.cut-svg .cut{fill:#9cc7e8;stroke:#0d5488;stroke-width:1.3}
.cut-svg .hidden{fill:none;stroke-dasharray:4 3;stroke-width:.8;opacity:.65}
.cut-svg .on{stroke:#c2185b;stroke-width:3;opacity:1}
.cut-svg .axis{stroke:#0d5488;stroke-width:.6;fill:none}
.cut-svg .dim{stroke:#6b6b6b;stroke-width:.7;fill:none}
.cut-svg .num{font-size:10.5px;fill:#222}
.cut-svg .tag{font-size:12px;font-weight:700;text-anchor:middle;fill:#111;stroke:#fff;stroke-width:3px;paint-order:stroke}
`;

/** «Vano · Montante anteriore sinistro» → «Montante anteriore sinistro» */
export const shortName = (name: string) => name.split(' · ').slice(1).join(' · ') || name;

export const workLine = (k: CutWork) =>
  `${k.count > 1 ? `${k.count} × ` : ''}${k.what} ${k.measure}; ${/^[AB]$/.test(k.face) ? `capo ${k.face}` : `faccia ${k.face}`}, ${k.place}${k.mates.length ? `; per ${k.mates.join(', ')}` : ''}`;

export function variantTitle(row: CutRow, i: number): string {
  const v = row.variants?.[i];
  if (!v) return row.name;
  return `${v.count} × ${v.count === 1 ? shortName(v.parts[0].name) : row.name}`;
}

/** Row and variant that hold a part of the scene, by module and full name. */
export function findPart(rows: CutRow[], name: string, module?: string): { row: number; variant: number } | null {
  let loose: { row: number; variant: number } | null = null;
  name = name.replace(/ · (pezzo \d+\/\d+|(spina|spezzone di filamento) Ø.*|chiave a farfalla)$/, '');     // piece of a printed part divided for the printer
  for (const [row, r] of rows.entries())
    for (const [variant, v] of (r.variants ?? []).entries())
      for (const p of v.parts) {
        if (p.name !== name) continue;
        if (!module || p.module === module) return { row, variant };
        loose ??= { row, variant };
      }
  return loose;
}

export function cutListCsv(rows: CutRow[], hardware: { name: string; count: number }[]): string {
  const cell = (v: string | number) => (typeof v === 'number' ? String(v).replace('.', ',') : `"${v.replaceAll('"', '""')}"`);
  const lines: (string | number)[][] = [['Gruppo', 'Pezzo', 'Materiale', 'Quantità', 'Lunghezza mm', 'Larghezza mm', 'Spessore mm', 'Giunti e lavorazioni']];
  for (const r of rows) {
    if (!r.variants) lines.push([r.stock_label, r.name, r.material, r.count, r.length, r.width, r.thickness, '']);
    for (const v of r.variants ?? [])
      lines.push([r.stock_label, v.parts.map((p) => p.name).join(', '), r.material, v.count, r.length, r.width, r.thickness, v.works.map(workLine).join(' | ')]);
  }
  for (const h of hardware) lines.push(['Da comprare', h.name, '', h.count, '', '', '', '']);
  return '\ufeff' + lines.map((r) => r.map(cell).join(';')).join('\r\n');
}

export const HOW_TO_READ =
  'I numeri sotto partono dal capo A, quelli a sinistra dal bordo in basso. Per passare alla faccia dopo, fai rotolare il pezzo verso di te. Tratteggiato: lavorazione su un’altra faccia.';

/** Every drawing on paper: one self-contained page, a block for each different piece. */
export function workshopHtml(title: string, w: TerrariumWorkshop): string {
  const block = (r: CutRow, v: CutVariant) => `<section><h2>${v.count} × ${esc(r.name)} <small>${mm(r.length)} × ${mm(r.width)} × ${mm(r.thickness)} mm · ${esc(r.material)}</small></h2>
<p>${v.parts.map((p) => esc(p.name)).join('; ')} · capo A = ${v.ends[0]}, capo B = ${v.ends[1]}${v.mirror_of === null ? '' : ' <b>(speculare a un altro pezzo della stessa misura)</b>'}</p>
<div class="views">${v.views.map((x) => `<figure><figcaption>${esc(viewTitle(v, x))}</figcaption>${viewSvg(x)}</figure>`).join('')}</div>
${v.works.length ? `<table><tr><th></th><th>N.</th><th>Che cosa</th><th>Misure</th><th>Dove</th><th>Per</th></tr>${v.works.map((k) => `<tr><td><b>${k.letter}</b></td><td>${k.count}</td><td>${esc(k.what)}</td><td>${esc(k.measure)}</td><td>${/^[AB]$/.test(k.face) ? 'Capo' : 'Faccia'} ${k.face}: ${esc(k.place)}</td><td>${esc(k.mates.join(', '))}</td></tr>`).join('')}</table>` : '<p>Solo da tagliare a misura.</p>'}</section>`;
  const list = w.cut_list.map((r) => `<tr><td>${r.count}</td><td>${esc(r.name)}</td><td>${esc(r.material)}</td><td>${mm(r.length)} × ${mm(r.width)} × ${mm(r.thickness)}</td></tr>`).join('');
  return `<!doctype html><html lang="it"><head><meta charset="utf-8"><title>${esc(title)}</title><style>
body{font:12px system-ui,sans-serif;color:#111;margin:14mm}h1{font-size:20px}h2{font-size:15px;margin:0 0 4px}small{font-weight:400}
table{border-collapse:collapse;width:100%;margin:6px 0}th,td{border:1px solid #bbb;padding:3px 6px;text-align:left}
section{break-inside:avoid;border-top:2px solid #333;padding:10px 0}figure{display:inline-block;margin:0 10px 6px 0;max-width:100%}figcaption{font-weight:600}
${CUT_CSS}*{print-color-adjust:exact;-webkit-print-color-adjust:exact}</style></head><body><h1>${esc(title)}</h1>
<p>Ingombro ${mm(w.size.width)} × ${mm(w.size.depth)} × ${mm(w.size.height)} mm. Misure in mm, da cui partire, tenoni compresi. ${HOW_TO_READ}</p>
<table><tr><th>N.</th><th>Pezzo</th><th>Materiale</th><th>Misure</th></tr>${list}</table>
${w.hardware.length ? `<h2>Da comprare</h2><ul>${w.hardware.map((x) => `<li>${x.count} × ${esc(x.name)}</li>`).join('')}</ul>` : ''}
${w.cut_list.flatMap((r) => (r.variants ?? []).map((v) => block(r, v))).join('')}</body></html>`;
}
