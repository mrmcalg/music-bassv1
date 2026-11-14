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
  const slotTime = (data, m, k) => data.t0 + (m * SLOTS + k) * data.step;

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
    if (!n) return (t - data.t0) / data.step;
    if (t <= events[0].t) return events[0].pos - (events[0].t - t) / data.step;
    if (t >= events[n - 1].t) return events[n - 1].pos + (t - events[n - 1].t) / data.step;
    let lo = 0, hi = n - 1;                                  // events[lo].t <= t < events[hi].t
    while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (events[mid].t <= t) lo = mid; else hi = mid; }
    const a = events[lo], b = events[hi], dt = b.t - a.t;
    return dt > 1e-6 ? a.pos + (t - a.t) * (b.pos - a.pos) / dt : a.pos;
  }

  function timeAtPos(data, events, p) {                      // inversa de posAtTime
    const n = events.length;
    if (!n) return data.t0 + p * data.step;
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

  /* ---------- dibujo ---------- */
  // Dibuja la tablatura (solo lectura) dentro de `svg`. Devuelve los elementos del cursor y los saltos.
  function renderTab(svg, data) {
    const pr = perRow();
    const rows = Math.ceil(data.measures.length / pr);
    const width = LEFT + MEASURE_W * pr + 4;
    svg.setAttribute("viewBox", `0 0 ${width} ${rows * ROW_H}`);
    svg.dataset.pr = pr;
    const jumps = jumpSet(data);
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
        const ar = data.arts && data.arts[m] && data.arts[m][k];
        if (ar) {                                            // h / p sobre la cuerda, antes de la nota
          out += `<text class="ar" x="${x - w / 2 - 4}" y="${y - 6}" text-anchor="end">${ar}</text>`;
          out += `<title>${ar === "h" ? "Hammer-on (ligado ascendente)" : "Pull-off (ligado descendente)"}</title>`;
        }
      });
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
    perRow, origin, cellX, jumpSet, slotTime, buildEvents, posAtTime, timeAtPos, lastEventAtOrBefore,
    renderTab, updateCursor, makeSynth,
  };
})();
