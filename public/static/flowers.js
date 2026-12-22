// Цветы, нарисованные кодом. Для Фарангиз 💐
// Букет распускается тысячами тонких нитей на чёрном фоне.
// Виды: lily (лилии), rose (розы), tulip (тюльпаны), daisy (ромашки), mix (микс).
(function (root) {
  "use strict";

  // детерминированный random: один seed — один и тот же букет
  function rng(seed) {
    let s = seed >>> 0;
    return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  }
  const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
  const rgba = (c, a) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;

  const WHITE = [255, 240, 246], LIME = [196, 226, 120], GREEN = [70, 150, 70];
  const ANTHER = [190, 80, 40], YELLOW = [255, 205, 60], ORANGE = [235, 140, 40];

  // палитры по видам
  const PALETTES = {
    lily: [
      { name: "розовая", main: [214, 32, 104], dark: [150, 12, 70], edge: WHITE, spots: true },
      { name: "белая", main: [245, 240, 232], dark: [205, 215, 190], edge: [255, 255, 255], spots: false },
      { name: "оранжевая", main: [245, 120, 40], dark: [200, 70, 20], edge: [255, 200, 120], spots: true },
    ],
    rose: [
      { name: "красная", main: [200, 20, 45], dark: [110, 5, 25], edge: [255, 90, 110] },
      { name: "розовая", main: [240, 110, 150], dark: [190, 50, 100], edge: [255, 205, 220] },
      { name: "белая", main: [245, 238, 230], dark: [200, 190, 180], edge: [255, 255, 255] },
    ],
    tulip: [
      { name: "красный", main: [225, 30, 40], dark: [140, 10, 20], edge: [255, 120, 90] },
      { name: "жёлтый", main: [255, 200, 40], dark: [215, 140, 20], edge: [255, 240, 150] },
      { name: "фиолетовый", main: [140, 60, 190], dark: [80, 25, 120], edge: [215, 170, 255] },
    ],
    daisy: [
      { name: "ромашка", main: [250, 250, 248], dark: [215, 215, 220], edge: [255, 255, 255] },
      { name: "розовая", main: [255, 170, 200], dark: [220, 100, 150], edge: [255, 225, 235] },
    ],
  };
  const KINDS = ["lily", "rose", "tulip", "daisy"];

  // ---------------------------------------------------------------- проекция
  function project(p, F) {
    const [x0, y0, z0] = p;
    const A = F.petalA || 0;
    const ca = Math.cos(A), sa = Math.sin(A);
    const x = x0 * ca - y0 * sa, y = x0 * sa + y0 * ca, z = z0;
    const ct = Math.cos(F.tilt), st = Math.sin(F.tilt);
    const y2 = y * ct - z * st, z2 = y * st + z * ct;
    const cr = Math.cos(F.roll), sr = Math.sin(F.roll);
    const xr = x * cr - y2 * sr, yr = x * sr + y2 * cr;
    const k = 1 / (1 + z2 * 0.0009);
    return [F.cx + xr * F.scale * k, F.cy + yr * F.scale * k];
  }

  // ---------------------------------------------------------------- виды цветов
  // add(pts, color, alpha, width, start, dur, glow) — нить; addDot(x, y, rx, ry, rot, color, start) — овал.

  function drawLily(F, pal, r, add, addDot) {
    const petal = (t, s, P) => {
      const w = P.W * Math.pow(Math.sin(Math.PI * Math.min(1, t * 0.98 + 0.02)), 0.85) * (1 - 0.35 * t);
      return [t * P.L, s * w + P.curl * t * t * P.L, -P.recurve * Math.pow(t, 2.2) * P.L];
    };
    for (let pi = 0; pi < 6; pi++) {
      const P = { L: 150 * (pi % 2 ? 0.94 : 1) * (0.95 + r() * 0.1), W: 44 * (pi % 2 ? 0.86 : 1),
        curl: (r() - 0.5) * 0.12, recurve: 0.55 + r() * 0.25 };
      const PF = Object.assign({}, F, { petalA: (pi / 6) * Math.PI * 2 + r() * 0.12 });
      const start = 0.45 + F.delay + pi * 0.025;
      for (let k = 0; k < 110; k++) {
        const s = (k / 109) * 2 - 1, pts = [];
        for (let i = 0; i <= 26; i++) pts.push(project(petal(i / 26, s + (r() - 0.5) * 0.02, P), PF));
        const e = Math.abs(s);
        let c = mix(pal.main, pal.dark, Math.max(0, 0.55 - e) * 0.9);
        c = mix(c, pal.edge, Math.pow(e, 4) * 0.85);
        if (e < 0.1) c = mix(c, LIME, 0.7 - e * 5);
        add(pts, c, 0.42, 1.1, start + r() * 0.05, 0.55, false);
      }
      for (let k = 0; k < 60; k++) {
        const t = 0.08 + r() * 0.88, s = r() < 0.5 ? -1 : 1;
        add([project(petal(t, s, P), PF), project(petal(t, s * (1.12 + r() * 0.18), P), PF)],
          pal.edge, 0.4, 0.7, start + 0.45 + r() * 0.2, 0.15, true);
      }
      if (pal.spots) for (let k = 0; k < 36; k++) {
        const a = project(petal(0.1 + r() * 0.5, (r() - 0.5) * 1.2, P), PF);
        add([a, [a[0] + 1.2, a[1] + 0.9]], mix(pal.dark, [60, 0, 20], 0.5), 0.85, 2.6 * F.scale, start + 0.5 + r() * 0.2, 0.05, false);
      }
    }
    for (let k = 0; k < 7; k++) {
      const ang = (k / 7) * Math.PI * 2 + r() * 0.4, len = 95 + r() * 25, pts = [], pistil = k === 6;
      for (let i = 0; i <= 16; i++) { const t = i / 16; pts.push(project([t * len, Math.sin(t * 2) * 8, -t * 40], Object.assign({}, F, { petalA: ang }))); }
      add(pts, pistil ? LIME : mix(LIME, WHITE, 0.3), 0.9, 1.8, 0.95 + F.delay, 0.3, false);
      const tip = pts[pts.length - 1], prev = pts[pts.length - 2];
      addDot(tip[0], tip[1], (pistil ? 5 : 9) * F.scale * 1.05, (pistil ? 5 : 3.4) * F.scale * 1.05,
        Math.atan2(tip[1] - prev[1], tip[0] - prev[0]) + Math.PI / 2, pistil ? [120, 160, 70] : ANTHER, 1.2 + F.delay);
    }
  }

  function drawRose(F, pal, r, add) {
    // слои лепестков по спирали: внутренние плотно закручены, внешние раскрыты и загнуты наружу
    const layers = 6;
    for (let L = 0; L < layers; L++) {
      const n = 3 + L, rin = 6 + L * 13, rout = 22 + L * 19;
      const start = 0.45 + F.delay + L * 0.06;   // распускается от центра наружу
      for (let pi = 0; pi < n; pi++) {
        const a0 = (pi / n) * Math.PI * 2 + L * 0.7 + r() * 0.2, span = (Math.PI * 2 / n) * 1.35;
        const strands = 26 + L * 6;
        for (let k = 0; k < strands; k++) {
          const u = k / (strands - 1), a = a0 + u * span, cup = Math.sin(Math.PI * u), pts = [];
          const wave = 1 + 0.06 * Math.sin(u * Math.PI * 3 + L);
          for (let i = 0; i <= 14; i++) {
            const t = i / 14, rad = (rin + (rout - rin) * t * (0.7 + 0.3 * cup)) * (t > 0.7 ? wave : 1);
            const z = -t * (L < 2 ? 30 : 12) + (L > 3 ? t * t * 18 : 0);
            pts.push(project([Math.cos(a) * rad, Math.sin(a) * rad, z], F));
          }
          const depth = L / (layers - 1);
          let c = mix(pal.dark, pal.main, 0.35 + depth * 0.65);
          c = mix(c, pal.edge, Math.pow(1 - cup, 3) * 0.6);
          add(pts, c, 0.55, 1.2, start + r() * 0.05, 0.5, false);
        }
        const pts = [];   // светлая кромка лепестка
        for (let i = 0; i <= 20; i++) {
          const u = i / 20, a = a0 + u * span, rad = rout * (0.7 + 0.3 * Math.sin(Math.PI * u)) * (1 + 0.06 * Math.sin(u * Math.PI * 3 + L));
          pts.push(project([Math.cos(a) * rad, Math.sin(a) * rad, L > 3 ? 18 : -12], F));
        }
        add(pts, pal.edge, 0.16, 0.8, start + 0.35, 0.3, true);
      }
    }
    for (let k = 0; k < 40; k++) {   // плотный бутон в центре
      const pts = [];
      for (let i = 0; i <= 30; i++) { const t = i / 30, a = t * Math.PI * 3 + k * 0.4, rad = 2 + t * 9; pts.push(project([Math.cos(a) * rad, Math.sin(a) * rad, -30], F)); }
      add(pts, pal.dark, 0.35, 1, 0.4 + F.delay, 0.5, false);
    }
  }

  function drawTulip(F, pal, r, add) {
    // вид сбоку: чашечка из 6 лепестков (3 задних, 3 передних)
    const h = 130 * F.scale, w = 46 * F.scale, cx = F.cx, cy = F.cy;
    const order = [[-0.55, 0], [0.55, 0], [0, 0], [-0.75, 1], [0.75, 1], [0, 1]];
    order.forEach(([off, front], pi) => {
      const start = 0.45 + F.delay + pi * 0.04, pw = w * (front ? 1.05 : 0.95), N = 90;
      for (let k = 0; k < N; k++) {
        const s = (k / (N - 1)) * 2 - 1, pts = [];
        for (let i = 0; i <= 24; i++) {
          const t = i / 24;
          const bulge = Math.pow(Math.sin(Math.PI * (0.12 + t * 0.5)), 0.9);          // шире к середине
          const taper = Math.sqrt(Math.max(0, 1 - Math.pow(t, 2.2)));                 // круглый кончик
          pts.push([cx + off * w * (0.55 + 0.5 * t) + s * pw * bulge * taper,
                    cy + h * 0.45 - t * h + (1 - taper) * 6 * F.scale]);
        }
        const e = Math.abs(s);
        let c = mix(pal.main, pal.dark, (front ? 0.1 : 0.45) + (1 - e) * 0.15);
        c = mix(c, pal.edge, Math.pow(e, 4) * 0.7);
        add(pts, c, front ? 0.45 : 0.35, 1.1, start + r() * 0.05, 0.55, false);
      }
      const vein = [];   // светлая прожилка
      for (let i = 0; i <= 20; i++) { const t = i / 20; vein.push([cx + off * w * (0.6 + 0.4 * t), cy + h * 0.45 - t * h * 0.92]); }
      add(vein, pal.edge, 0.35, 0.8, start + 0.3, 0.3, true);
    });
  }

  function drawDaisy(F, pal, r, add, addDot) {
    const N = 26, Lp = 78;
    for (let pi = 0; pi < N; pi++) {
      const PF = Object.assign({}, F, { petalA: (pi / N) * Math.PI * 2 + r() * 0.08 });
      const len = Lp * (0.9 + r() * 0.2), start = 0.45 + F.delay + (pi / N) * 0.2;
      for (let k = 0; k < 9; k++) {
        const s = (k / 8) * 2 - 1, pts = [];
        for (let i = 0; i <= 14; i++) {
          const t = i / 14, wd = 7 * Math.sin(Math.PI * Math.min(1, 0.1 + t * 0.95));
          pts.push(project([18 + t * len, s * wd, -t * t * 14], PF));
        }
        add(pts, mix(pal.main, pal.dark, (1 - Math.abs(s)) * 0.35), 0.55, 1.1, start + r() * 0.04, 0.45, false);
      }
    }
    const golden = Math.PI * (3 - Math.sqrt(5));   // жёлтая серединка — спираль точек
    for (let i = 0; i < 160; i++) {
      const rad = Math.sqrt(i / 160) * 20, a = i * golden, p = project([Math.cos(a) * rad, Math.sin(a) * rad, -6], F);
      addDot(p[0], p[1], 1.7 * F.scale, 1.7 * F.scale, 0, mix(YELLOW, ORANGE, i / 160), 0.9 + F.delay + (i / 160) * 0.25);
    }
  }

  const DRAW = { lily: drawLily, rose: drawRose, tulip: drawTulip, daisy: drawDaisy };

  // ---------------------------------------------------------------- букет
  function buildBouquet(W, H, seed, kind, fixedPalettes) {
    const r = rng(seed || 23122026);
    const S = Math.min(W, H * 0.62);
    const kinds = kind === "mix" ? ["lily", "rose", "tulip"] : [kind, kind, kind];
    const heads = [
      { cx: W * 0.30, cy: H * 0.24, scale: S / 400, tilt: 0.50, roll: -0.35, delay: 0.00 },
      { cx: W * 0.66, cy: H * 0.40, scale: S / 450, tilt: 0.38, roll: 0.55, delay: 0.16 },
      { cx: W * 0.32, cy: H * 0.66, scale: S / 440, tilt: 0.70, roll: -0.15, delay: 0.30 },
    ];
    const base = [W * 0.56, H * 1.0];
    const strokes = [];
    const add = (pts, color, alpha, width, start, dur, glow) => strokes.push({ pts, color, alpha, width, start, dur, glow: !!glow, drawn: 0 });
    const addDot = (x, y, rx, ry, rot, color, start) => strokes.push({ kind: "ellipse", x, y, rx, ry, rot, color, start, dur: 0.05, drawn: 0, pts: [0, 0] });

    // тонкие белые нити «паутинкой» за букетом
    const anchors = [];
    heads.forEach((F) => { for (let i = 0; i < 26; i++) {
      const a = r() * Math.PI * 2, d = (60 + r() * 150) * F.scale;
      anchors.push([F.cx + Math.cos(a) * d, F.cy + Math.sin(a) * d * 0.8]);
    } });
    for (let k = 0; k < 220; k++) {
      const a = anchors[Math.floor(r() * anchors.length)], b = anchors[Math.floor(r() * anchors.length)];
      if (Math.hypot(a[0] - b[0], a[1] - b[1]) < 40) continue;
      add([a, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], b], WHITE, 0.07, 0.6, r() * 0.35, 0.5, true);
    }

    const stem = (from, to, bend) => { const pts = []; for (let i = 0; i <= 40; i++) { const t = i / 40;
      pts.push([from[0] + (to[0] - from[0]) * t + Math.sin(t * Math.PI) * bend, from[1] + (to[1] - from[1]) * t]); } return pts; };

    heads.forEach((F, fi) => {   // стебли
      const top = kinds[fi] === "tulip" ? F.cy + 60 * F.scale : F.cy + 18 * F.scale;
      for (let k = 0; k < 14; k++) {
        const j = (r() - 0.5) * 4;
        add(stem([base[0] + j, base[1]], [F.cx + j * 0.5, top], (fi - 1) * 40 + j * 3), mix(GREEN, LIME, r() * 0.3), 0.18, 1.1, r() * 0.08, 0.5);
      }
    });
    const bud = { cx: W * 0.83, cy: H * 0.10 };   // бутон
    for (let k = 0; k < 10; k++) { const j = (r() - 0.5) * 3; add(stem([base[0] + j, base[1]], [bud.cx + j, bud.cy + 70], 30), GREEN, 0.18, 1, r() * 0.08, 0.55); }
    for (let k = 0; k < 90; k++) {
      const s = (k / 89) * 2 - 1, pts = [];
      for (let i = 0; i <= 24; i++) { const t = i / 24, w = 15 * Math.sin(Math.PI * Math.pow(t, 0.7)) * (1 - t * 0.4);
        pts.push([bud.cx + s * w + Math.sin(t * 2) * 4, bud.cy + 70 - t * 120]); }
      add(pts, mix(GREEN, LIME, 0.3 + 0.5 * (1 - Math.abs(s))), 0.16, 1, 0.35 + r() * 0.1, 0.5);
    }
    for (let li = 0; li < 5; li++) {   // листья
      const t0 = 0.45 + r() * 0.4, side = li % 2 ? 1 : -1, F = heads[li % 3];
      const sx = base[0] + (F.cx - base[0]) * (1 - t0), sy = base[1] + (F.cy - base[1]) * (1 - t0);
      const ang = -Math.PI / 2 + side * (0.6 + r() * 0.5), len = 90 + r() * 60;
      for (let k = 0; k < 40; k++) {
        const s = (k / 39) * 2 - 1, pts = [];
        for (let i = 0; i <= 20; i++) { const t = i / 20, w = 13 * Math.sin(Math.PI * t), x = t * len, y = s * w + side * t * t * 20;
          pts.push([sx + x * Math.cos(ang) - y * Math.sin(ang), sy + x * Math.sin(ang) + y * Math.cos(ang)]); }
        add(pts, mix(GREEN, LIME, 0.2 + 0.4 * (1 - Math.abs(s))), 0.14, 1, 0.2 + r() * 0.15, 0.45);
      }
    }
    heads.forEach((F, fi) => {   // цветы: палитра выбирается из вида (одна и та же для seed)
      const k = kinds[fi], pals = PALETTES[k], pick = Math.floor(r() * pals.length);
      const pal = pals[fixedPalettes && fixedPalettes[fi] != null ? fixedPalettes[fi] : pick];
      DRAW[k](F, pal, r, add, addDot);
    });
    return strokes;
  }

  // ---------------------------------------------------------------- проигрыватель
  function createScene(canvas, opts) {
    opts = opts || {};
    const ctx = canvas.getContext("2d");
    const dpr = opts.dpr || Math.min(window.devicePixelRatio || 1, 2);
    const W = canvas.clientWidth || canvas.width, H = canvas.clientHeight || canvas.height;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);

    // слой цветов копится (не очищается) — так рисовать дёшево даже на телефоне
    const layer = document.createElement("canvas");
    layer.width = canvas.width; layer.height = canvas.height;
    const lctx = layer.getContext("2d");
    lctx.scale(dpr, dpr); lctx.lineCap = "round";

    const kind = KINDS.concat("mix").includes(opts.kind) ? opts.kind : "lily";
    const strokes = buildBouquet(W, H, opts.seed, kind, opts.palettes);
    const BLOOM_T = opts.bloomSeconds ?? 6;
    let time = 0;

    function step(dt) {
      time += dt;
      const bloom = Math.max(0, time / BLOOM_T);
      for (const s of strokes) {
        const p = Math.min(1, Math.max(0, (bloom - s.start * 0.62) / (s.dur * 0.62)));
        if (s.kind === "ellipse") {
          if (p >= 1 && !s.drawn) {
            lctx.globalCompositeOperation = "source-over";
            lctx.fillStyle = rgba(s.color, 1);
            lctx.beginPath(); lctx.ellipse(s.x, s.y, Math.max(0.5, s.rx), Math.max(0.5, s.ry), s.rot, 0, Math.PI * 2); lctx.fill();
            s.drawn = 1;
          }
          continue;
        }
        const target = Math.floor(p * (s.pts.length - 1));
        if (target <= s.drawn) continue;
        lctx.globalCompositeOperation = s.glow ? "lighter" : "source-over";
        lctx.strokeStyle = rgba(s.color, s.alpha);
        lctx.lineWidth = s.width;
        lctx.beginPath();
        lctx.moveTo(s.pts[s.drawn][0], s.pts[s.drawn][1]);
        for (let i = s.drawn + 1; i <= target; i++) lctx.lineTo(s.pts[i][0], s.pts[i][1]);
        lctx.stroke();
        s.drawn = target;
      }
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.fillStyle = "#000"; ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(layer, 0, 0);
      return time > BLOOM_T * 0.8 + 1.5;
    }

    return { step, get time() { return time; } };
  }

  root.CodeFlowers = { createScene, KINDS, PALETTES };
})(window);
