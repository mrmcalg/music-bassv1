/* Núcleo compartido de la tablatura: lo usan index.html (generador/editor) y mixer.html (tocar encima).
 * Solo contiene lo que no depende de la página: geometría, línea de tiempo, dibujo del SVG,
 * cursor y sintetizador. No lee el DOM por id, no hace peticiones y no modifica `data`. */
const TabCore = (() => {
  const SLOTS = 16;
  const STRING_ROWS = 4;           // fila 0 = G (arriba) ... fila 3 = E (abajo)
  const THICKNESS = [1, 1.5, 2.1, 2.8];
  const OPEN = [28, 33, 38, 43];   // E1 A1 D2 G2 (MIDI), índice 0 = cuerda más grave
  const NAMES = ["E", "A", "D", "G"];
  const MAXF = 24;                 // traste máximo aceptado al editar
  const JUMP = 4;                  // salto "grande": 4 o más trastes entre notas pulsadas
  const GAP = 16, TOP = 28, MEASURE_W = 240, LEFT = 22, BOTTOM_PAD = 34;
  const MARCAR_LIGADOS = false;    // igual que pipeline.MARCAR_LIGADOS: las h/p estimadas eran casi todas falsas
  const ROW_H = TOP + GAP * 3 + BOTTOM_PAD;

  /* ---------- geometría ---------- */
  function perRow() { return window.matchMedia("(max-width: 640px)").matches ? 2 : 4; }
  function origin(m) {
    const pr = perRow();
    return { x0: LEFT + (m % pr) * MEASURE_W, y0: Math.floor(m / pr) * ROW_H + TOP };
  }
  const cellX = (o, k) => o.x0 + (k + 0.5) * MEASURE_W / SLOTS;

  function jumpSet(data) {
    const set = new Set();
    let prev = null;
    data.measures.forEach((ms, m) => ms.forEach((n, k) => {
      if (!n) return;
      if (prev && prev[1] > 0 && n[1] > 0 && Math.abs(n[1] - prev[1]) >= JUMP) set.add(m + ":" + k);
      prev = n;
    }));
    return set;
  }

  /* ---------- tiempos y eventos ---------- */
  // Igual que pipeline.grid_pos / grid_time: con data.barras (instante real de cada barra, tempo por
  // tramos) se interpola compás a compás; fuera de ellas, o sin ellas, paso fijo t0 + h*step.
  function gridPos(data, t) {
    const b = data.barras;
    if (b && b.length >= 2) {
      const n = b.length - 1;
      if (t < b[0]) return (t - b[0]) / data.step;
      if (t > b[n]) return n * SLOTS + (t - b[n]) / data.step;
      let lo = 0, hi = n;                                    // b[lo] <= t <= b[hi]
      while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (b[mid] <= t) lo = mid; else hi = mid; }
      const d = b[hi] - b[lo];
      return lo * SLOTS + (d > 0 ? (t - b[lo]) / d * SLOTS : 0);
    }
    return (t - data.t0) / data.step;
  }
  function gridTime(data, h) {
    const b = data.barras;
    if (b && b.length >= 2) {
      const n = b.length - 1;
      if (h < 0) return b[0] + h * data.step;
      if (h >= n * SLOTS) return b[n] + (h - n * SLOTS) * data.step;
      const m = Math.floor(h / SLOTS);
      return b[m] + (h - m * SLOTS) / SLOTS * (b[m + 1] - b[m]);
    }
    return data.t0 + h * data.step;
  }
  const slotTime = (data, m, k) => gridTime(data, m * SLOTS + k);

  function buildEvents(data) {
    const events = [];
    data.measures.forEach((ms, m) => ms.forEach((n, k) => {
      if (!n) return;
      const real = data.times && data.times[m] && data.times[m][k];
      const t = real ? real[0] : slotTime(data, m, k);
      let e = real ? real[1] : t + data.step * 2;
      e = Math.max(e, t + 0.12);
      events.push({ t, e, m, k, pos: m * SLOTS + k });
    }));
    events.sort((a, b) => a.t - b.t);
    return events;
  }

  // Cada nota ancla un instante a su hueco dibujado; entre dos notas se interpola, y antes de la
  // primera / después de la última se usa la rejilla. Así el cursor pasa justo por la nota que suena.
  function posAtTime(data, events, t) {
    const n = events.length;
    if (!n) return gridPos(data, t);
    if (t <= events[0].t) return events[0].pos - (events[0].t - t) / data.step;
    if (t >= events[n - 1].t) return events[n - 1].pos + (t - events[n - 1].t) / data.step;
    let lo = 0, hi = n - 1;                                  // events[lo].t <= t < events[hi].t
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (events[mid].t <= t) lo = mid; else hi = mid; }
    const a = events[lo], b = events[hi], dt = b.t - a.t;
    return dt > 1e-6 ? a.pos + (t - a.t) * (b.pos - a.pos) / dt : a.pos;
  }

  function timeAtPos(data, events, p) {                      // inversa de posAtTime
    const n = events.length;
    if (!n) return gridTime(data, p);
    if (p <= events[0].pos) return events[0].t - (events[0].pos - p) * data.step;
    if (p >= events[n - 1].pos) return events[n - 1].t + (p - events[n - 1].pos) * data.step;
    let lo = 0, hi = n - 1;                                  // events[lo].pos <= p < events[hi].pos
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (events[mid].pos <= p) lo = mid; else hi = mid; }
    const a = events[lo], b = events[hi], dp = b.pos - a.pos;
    return dp > 0 ? a.t + (p - a.pos) * (b.t - a.t) / dp : a.t;
  }

  function lastEventAtOrBefore(events, t) {   // índice del último evento con inicio <= t (con 30 ms de margen)
    let lo = 0, hi = events.length;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (events[mid].t - 0.03 <= t) lo = mid + 1; else hi = mid;
    }
    return lo - 1;
  }

  /* ---------- ritmo ---------- */
  // Mismo cálculo que pipeline.py (rhythm_from_tab, split_figures, rhythm_figures, beam_groups): la
  // web y el PDF muestran el mismo ritmo. tests/test_tabcore_ritmo.py compara las dos versiones.

  // Por compás, [inicio, duración, "nota" | "liga" | "silencio"] en semicorcheas. El fin real de cada
  // nota (times), corrido FIN_ADELANTO semicorcheas, se redondea al hueco más cercano y se corta en el
  // ataque siguiente; una nota sin tiempo real (editada a mano) suena hasta la siguiente. Mínimo una
  // semicorchea.
  const FIN_ADELANTO = 0.25;       // igual que pipeline.FIN_ADELANTO
  function buildRhythm(data) {
    const nM = data.measures.length, total = nM * SLOTS;
    const reales = data.times != null && data.t0 != null && data.step != null;
    const ks = [], fin = {};
    data.measures.forEach((ms, m) => ms.forEach((n, k) => {
      if (!n) return;
      const h = m * SLOTS + k, tt = reales && data.times[m] && data.times[m][k];
      ks.push(h);
      fin[h] = tt ? Math.round(gridPos(data, tt[1]) + FIN_ADELANTO) : null;
    }));
    ks.sort((a, b) => a - b);
    const sonido = new Array(total).fill(null);           // "nota", "liga", "sigue" o null (silencio)
    ks.forEach((k, i) => {
      const tope = i + 1 < ks.length ? ks[i + 1] : total;
      const f = Math.min(Math.max(fin[k] == null ? tope : fin[k], k + 1), tope);
      sonido[k] = "nota";
      for (let h = k + 1; h < f; h++) sonido[h] = h % SLOTS === 0 ? "liga" : "sigue";
    });
    const out = [];
    for (let m = 0; m < nM; m++) {
      const ev = [];
      for (let h = m * SLOTS; h < (m + 1) * SLOTS; h++) {
        const s = sonido[h], last = ev[ev.length - 1];
        if (s === "sigue" || (s === null && last && last[2] === "silencio")) last[1] += 1;
        else ev.push([h - m * SLOTS, 1, s || "silencio"]);
      }
      out.push(ev);
    }
    return out;
  }

  // Figuras habituales de 4/4 (16 redonda ... 1 semicorchea), ligadas si hace falta más de una.
  function splitFigures(start, length) {
    const cabe = (p, d) => d < 4 ? Math.floor(p / 4) === Math.floor((p + d - 1) / 4)
      : (d === 4 || d === 6) ? p % 4 === 0 && Math.floor(p / 8) === Math.floor((p + d - 1) / 8)
      : d === 8 ? p % 8 === 0 : p === 0;
    const out = [];
    let p = start, resto = length;
    while (resto > 0) {
      const d = [16, 12, 8, 6, 4, 3, 2, 1].find((x) => x <= resto && cabe(p, x));
      out.push(d); p += d; resto -= d;
    }
    return out;
  }

  const FIG_BASE = { 16: [16, false], 12: [8, true], 8: [8, false], 6: [4, true], 4: [4, false],
    3: [2, true], 2: [2, false], 1: [1, false] };

  function rhythmFigures(events) {
    const figs = [];
    for (const [ini, dur, tipo] of events) {
      let p = ini;
      splitFigures(ini, dur).forEach((d, i) => {
        const [base, dot] = FIG_BASE[d];
        figs.push({ slot: p, len: d, base, dot, rest: tipo === "silencio",
          attack: tipo === "nota" && i === 0, tie: tipo !== "silencio" && (i > 0 || tipo === "liga") });
        p += d;
      });
    }
    return figs;
  }

  // Corcheas y semicorcheas seguidas del mismo tiempo, sin silencio en medio: van unidas por barra.
  function beamGroups(figs) {
    const out = [];
    let cur = [];
    const cierra = () => { if (cur.length > 1) out.push(cur); };
    figs.forEach((f, i) => {
      if (f.rest || f.base > 2) { cierra(); cur = []; return; }
      if (cur.length && cur[cur.length - 1] === i - 1
          && Math.floor(figs[cur[cur.length - 1]].slot / 4) === Math.floor(f.slot / 4)) cur.push(i);
      else { cierra(); cur = [i]; }
    });
    cierra();
    return out;
  }

  // SVG del ritmo de un compás: plicas, barras, banderas y puntillos debajo de la tab; silencios dentro.
  function rhythmSvg(figs, o) {
    const x0 = o.x0, y0 = o.y0, mid = y0 + 1.5 * GAP;
    const top = y0 + 3 * GAP + 6, bot = top + 16;
    const xs = (k) => cellX(o, k);
    const grupos = beamGroups(figs), enGrupo = new Set(grupos.flat());
    const dot = (x, y) => `<circle class="rf" cx="${x}" cy="${y}" r="1.4"/>`;
    let s = "";
    figs.forEach((f, i) => {
      const x = f.rest && f.len === SLOTS ? x0 + MEASURE_W / 2 : xs(f.slot);
      if (f.rest) {
        if (f.base === 16) s += `<rect class="rf" x="${x - 4}" y="${y0 + GAP}" width="8" height="3.5"/>`;
        else if (f.base === 8) s += `<rect class="rf" x="${x - 4}" y="${y0 + 2 * GAP - 3.5}" width="8" height="3.5"/>`;
        else if (f.base === 4) {
          const t = mid - 9;
          s += `<path class="rh" stroke-width="1.8" d="M${x - 2} ${t} L${x + 2.5} ${t + 5} L${x - 1.2} ${t + 9} L${x + 2.5} ${t + 13.5} C${x - 2.5} ${t + 12.5} ${x - 3} ${t + 16.5} ${x + 0.5} ${t + 18}"/>`;
        } else {
          const n = f.base === 2 ? 1 : 2;
          for (let j = 0; j < n; j++) {
            const yy = mid - 4 + 5 * j, dx = -1.1 * j;
            s += `<circle class="rf" cx="${x - 2.2 + dx}" cy="${yy}" r="1.7"/>`;
            s += `<path class="rh" stroke-width="1.2" d="M${x - 2.2 + dx} ${yy + 1.2} C${x - 0.3 + dx} ${yy + 2.2} ${x + 1.9 + dx} ${yy + 0.8} ${x + 3 + dx} ${yy - 0.6}"/>`;
          }
          s += `<line class="rh" stroke-width="1.2" x1="${x + 3}" y1="${mid - 4.6}" x2="${x - 0.8 - (n - 1) * 1.1}" y2="${mid + 7 + (n - 1) * 3.5}"/>`;
        }
        if (f.dot) s += dot(x + 6, mid - 3);
        return;
      }
      if (f.base >= 16) { if (f.dot) s += dot(x + 4, top + 3); return; }
      const fin = f.base === 8 ? top + 9 : bot;
      s += `<line class="rh" stroke-width="1" x1="${x}" y1="${top}" x2="${x}" y2="${fin}"/>`;
      const bandera = f.base <= 2 && !enGrupo.has(i);
      if (f.dot) s += dot(x + (bandera ? 9 : 4), fin - 3);
      if (bandera) {                                     // plica hacia abajo: la bandera sube a la derecha
        for (let j = 0; j < (f.base === 2 ? 1 : 2); j++) {
          const yb = bot - 5 * j;
          s += `<path class="rf" d="M${x} ${yb} C${x + 1.6} ${yb - 4.4} ${x + 7.2} ${yb - 5.8} ${x + 6.1} ${yb - 12.4} C${x + 6.4} ${yb - 7.7} ${x + 2.5} ${yb - 6.3} ${x} ${yb - 3.6}Z"/>`;
        }
      }
    });
    for (const g of grupos) {
      const xa = xs(figs[g[0]].slot), xb = xs(figs[g[g.length - 1]].slot);
      s += `<rect class="rf" x="${xa - 0.5}" y="${bot - 2.5}" width="${xb - xa + 1}" height="2.5"/>`;
      g.forEach((i, n) => {                              // segunda barra de las semicorcheas
        if (figs[i].base !== 1) return;
        const xi = xs(figs[i].slot), sig = g[n + 1];
        if (sig !== undefined && figs[sig].base === 1) {
          s += `<rect class="rf" x="${xi - 0.5}" y="${bot - 7}" width="${xs(figs[sig].slot) - xi + 1}" height="2.2"/>`;
        } else if (!(n > 0 && figs[g[n - 1]].base === 1)) {
          const lado = n === 0 ? 5 : -5;
          s += `<rect class="rf" x="${Math.min(xi, xi + lado)}" y="${bot - 7}" width="5" height="2.2"/>`;
        }
      });
    }
    return s;
  }

  /* ---------- dibujo ---------- */
  // Dibuja la tablatura (solo lectura) dentro de `svg`. Devuelve los elementos del cursor y los saltos.
  function renderTab(svg, data) {
    const pr = perRow();
    const rows = Math.ceil(data.measures.length / pr);
    const width = LEFT + MEASURE_W * pr + 4;
    svg.setAttribute("viewBox", `0 0 ${width} ${rows * ROW_H}`);
    svg.dataset.pr = pr;
    const jumps = jumpSet(data);
    const ritmo = buildRhythm(data);
    let previa = null;                                     // {x, s, fila} de la nota que suena (ligaduras)
    let out = "";
    data.measures.forEach((slots, m) => {
      const o = origin(m), col = m % pr, x0 = o.x0, y0 = o.y0;
      if (col === 0) {
        NAMES.slice().reverse().forEach((n, i) => {
          out += `<text class="sl" x="2" y="${y0 + i * GAP + 4}">${n}</text>`;
        });
      }
      for (let i = 0; i < STRING_ROWS; i++) {
        out += `<line class="st" x1="${x0}" x2="${x0 + MEASURE_W}" y1="${y0 + i * GAP}" y2="${y0 + i * GAP}" stroke-width="${THICKNESS[i]}"/>`;
      }
      out += `<line class="st" x1="${x0}" x2="${x0}" y1="${y0}" y2="${y0 + 3 * GAP}" stroke-width="1.5"/>`;
      out += `<rect class="hit" x="${x0}" y="${y0 - 24}" width="${MEASURE_W}" height="20"><title>Ir al compás ${m + 1}</title></rect>`;
      out += `<text class="mn" x="${x0 + 3}" y="${y0 - 8}">${m + 1}</text>`;
      slots.forEach((note, k) => {
        if (!note) return;
        const [s, f] = note;
        const x = cellX(o, k), y = y0 + (3 - s) * GAP;
        const w = String(f).length * 7 + 3;
        out += `<rect class="nb" x="${x - w / 2}" y="${y - 7}" width="${w}" height="14"/>`;
        if (jumps.has(m + ":" + k)) {
          out += `<rect class="jp" x="${x - w / 2 - 2}" y="${y - 9}" width="${w + 4}" height="18" rx="4"><title>Salto de ${JUMP} o más trastes</title></rect>`;
        }
        out += `<text class="nt" x="${x}" y="${y + 4}" text-anchor="middle">${f}</text>`;
        const ex = data.extras && data.extras[m] && data.extras[m][k];
        if (ex) {                                            // segunda voz: misma columna, otra cuerda
          const ey = y0 + (3 - ex[0]) * GAP, ew = String(ex[1]).length * 7 + 3;
          out += `<rect class="nb" x="${x - ew / 2}" y="${ey - 7}" width="${ew}" height="14"/>`;
          out += `<text class="nt x2" x="${x}" y="${ey + 4}" text-anchor="middle">${ex[1]}</text><title>Dos notas a la vez</title>`;
        }
        const ar = MARCAR_LIGADOS && data.arts && data.arts[m] && data.arts[m][k];
        if (ar) {                                            // h / p sobre la cuerda, antes de la nota
          out += `<text class="ar" x="${x - w / 2 - 4}" y="${y - 6}" text-anchor="end">${ar}</text>`;
          out += `<title>${ar === "h" ? "Hammer-on (ligado ascendente)" : "Pull-off (ligado descendente)"}</title>`;
        }
      });
      // ritmo, como en las tabs oficiales de Ultimate Guitar (y en el PDF)
      const figs = rhythmFigures(ritmo[m]);
      out += `<g class="rit">${rhythmSvg(figs, o)}`;
      const fila = Math.floor(m / pr);
      for (const f of figs) {                              // ligaduras, sobre la cuerda de la nota
        const x = cellX(o, f.slot);
        if (f.rest) previa = null;
        else if (f.attack) previa = { x, s: slots[f.slot] ? slots[f.slot][0] : null, fila };
        else if (f.tie && previa && previa.s !== null) {
          const ys = y0 + (3 - previa.s) * GAP - 8;
          const xa = previa.fila === fila ? previa.x + 5 : Math.max(x - 16, x0 - 6);
          out += `<path class="rh" stroke-width="1" d="M${xa} ${ys} Q${(xa + x) / 2} ${ys - 6} ${x - 2} ${ys}"/>`;
          previa = { x, s: previa.s, fila };
        }
      }
      if (m === 0 && data.bpm) out += `<text class="mn" x="${x0 + 26}" y="${y0 - 8}">♩ = ${Math.round(data.bpm)}</text>`;
      out += `</g>`;
      if (col === pr - 1 || m === data.measures.length - 1) {
        const xe = x0 + MEASURE_W;
        out += `<line class="st" x1="${xe}" x2="${xe}" y1="${y0}" y2="${y0 + 3 * GAP}" stroke-width="1.5"/>`;
      }
    });
    out += `<g id="ov" style="display:none">
    <rect id="ovM" class="ovm" rx="3"/>
    <line id="ovP" class="ovp"/>
    <rect id="ovN" class="ovn" rx="3" style="display:none"/>
    <text id="ovT" class="ovt" text-anchor="middle" style="display:none"></text>
  </g>`;
    svg.innerHTML = out;
    const q = (id) => svg.querySelector("#" + id);
    return { ov: { g: q("ov"), m: q("ovM"), p: q("ovP"), n: q("ovN"), t: q("ovT") }, jumps: jumps.size };
  }

  // Coloca la barra, el compás activo y la nota que suena en el instante t (línea de tiempo del stem).
  // Devuelve null si t cae fuera de la tablatura; si no, {row, i, active} (i = índice del evento).
  function updateCursor(ov, data, events, t) {
    let f = posAtTime(data, events, t);
    if (f < 0 && f > -SLOTS) f = 0;            // antes de la primera nota: la barra espera al inicio del compás 1
    if (!(f >= 0 && f < data.measures.length * SLOTS)) { ov.g.style.display = "none"; return null; }
    const m = Math.floor(f / SLOTS), kf = f - m * SLOTS, o = origin(m);
    ov.g.style.display = "";
    const x = o.x0 + (kf + 0.5) * MEASURE_W / SLOTS;
    ov.m.setAttribute("x", o.x0); ov.m.setAttribute("y", o.y0 - 16);
    ov.m.setAttribute("width", MEASURE_W); ov.m.setAttribute("height", 3 * GAP + 30);
    ov.p.setAttribute("x1", x); ov.p.setAttribute("x2", x);
    ov.p.setAttribute("y1", o.y0 - 12); ov.p.setAttribute("y2", o.y0 + 3 * GAP + 10);

    const i = lastEventAtOrBefore(events, t);
    const active = i >= 0 && t < events[i].e;
    if (active) {
      const ev = events[i], n = data.measures[ev.m][ev.k], oo = origin(ev.m);
      const nx = cellX(oo, ev.k), ny = oo.y0 + (3 - n[0]) * GAP, w = String(n[1]).length * 7 + 9;
      ov.n.setAttribute("x", nx - w / 2); ov.n.setAttribute("y", ny - 9);
      ov.n.setAttribute("width", w); ov.n.setAttribute("height", 18);
      ov.t.setAttribute("x", nx); ov.t.setAttribute("y", ny + 4.5);
      ov.t.textContent = n[1];
      ov.n.style.display = ""; ov.t.style.display = "";
    } else {
      ov.n.style.display = "none"; ov.t.style.display = "none";
    }
    return { row: Math.floor(m / perRow()), i, active };
  }

  /* ---------- sintetizador de la tablatura ---------- */
  // Un canal de audio: sale por `dest`. `playNote` programa la nota en el reloj del AudioContext.
  function makeSynth(ctx, dest) {
    let voices = [];
    function playFreq(freq, when, dur) {
      const osc = ctx.createOscillator(), lp = ctx.createBiquadFilter(), g = ctx.createGain();
      osc.type = "sawtooth";
      osc.frequency.value = freq;
      lp.type = "lowpass";
      lp.frequency.value = Math.min(900, freq * 6);
      lp.Q.value = 0.7;
      g.gain.setValueAtTime(0.0001, when);
      g.gain.linearRampToValueAtTime(0.8, when + 0.006);
      g.gain.exponentialRampToValueAtTime(0.0008, when + dur);
      osc.connect(lp); lp.connect(g); g.connect(dest);
      osc.start(when);
      osc.stop(when + dur + 0.03);
      voices.push(osc);
      osc.onended = () => { voices = voices.filter((v) => v !== osc); };
    }
    function playNote(data, ev, when, rate) {
      const n = data.measures[ev.m][ev.k];
      const dur = Math.min(1.5, Math.max(0.12, ev.e - ev.t)) / rate;
      playFreq(440 * Math.pow(2, (OPEN[n[0]] + n[1] - 69) / 12), when, dur);
      const ex = data.extras && data.extras[ev.m] && data.extras[ev.m][ev.k];
      if (ex) playFreq(440 * Math.pow(2, (OPEN[ex[0]] + ex[1] - 69) / 12), when, dur);
    }
    function stop() {
      for (const v of voices) { try { v.stop(); } catch (e) { /* ya terminó */ } }
      voices = [];
    }
    return { playNote, playFreq, stop };
  }

  return {
    SLOTS, STRING_ROWS, THICKNESS, OPEN, NAMES, MAXF, JUMP, GAP, TOP, MEASURE_W, LEFT, BOTTOM_PAD, ROW_H,
    MARCAR_LIGADOS, perRow, origin, cellX, jumpSet, gridPos, gridTime, slotTime, buildEvents, posAtTime, timeAtPos, lastEventAtOrBefore,
    buildRhythm, splitFigures, rhythmFigures, beamGroups,
    renderTab, updateCursor, makeSynth,
  };
})();
