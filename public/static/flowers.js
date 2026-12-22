// Лилии, нарисованные кодом. Для Фарангиз 💐
// Букет распускается тысячами тонких нитей на чёрном фоне.
// (Опционально: бегущий код в начале и подпись — через opts.code / caption / signature.)
(function (root) {
  "use strict";

  // детерминированный random, чтобы букет был одинаковым и на сайте, и в видео
  function rng(seed) {
    let s = seed >>> 0;
    return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  }

  const PINK = [214, 32, 104], DEEP = [150, 12, 70], WHITE = [255, 236, 244];
  const LIME = [196, 226, 120], GREEN = [70, 150, 70], ANTHER = [190, 80, 40];
  const mix = (a, b, t) => a.map((v, i) => Math.round(v + (b[i] - v) * t));
  const rgba = (c, a) => `rgba(${c[0]},${c[1]},${c[2]},${a})`;

  // ---------------------------------------------------------------- геометрия
  // Лепесток вдоль локальной оси x: длина L, ширина w(t), кончик загибается.
  function petalPoint(t, s, P) {
    const w = P.W * Math.pow(Math.sin(Math.PI * Math.min(1, t * 0.98 + 0.02)), 0.85) * (1 - 0.35 * t);
    const x = t * P.L;
    const y = s * w + P.curl * t * t * P.L;          // загиб кончика
    const z = -P.recurve * Math.pow(t, 2.2) * P.L;   // кончик уходит назад
    return [x, y, z];
  }

  function project(p, F) {
    // поворот лепестка вокруг центра цветка, наклон цветка, перспектива
    const [x0, y0, z0] = p;
    const ca = Math.cos(F.petalA), sa = Math.sin(F.petalA);
    let x = x0 * ca - y0 * sa, y = x0 * sa + y0 * ca, z = z0;
    const ct = Math.cos(F.tilt), st = Math.sin(F.tilt);
    const y2 = y * ct - z * st, z2 = y * st + z * ct;
    const cr = Math.cos(F.roll), sr = Math.sin(F.roll);
    const xr = x * cr - y2 * sr, yr = x * sr + y2 * cr;
    const k = 1 / (1 + z2 * 0.0009);
    return [F.cx + xr * F.scale * k, F.cy + yr * F.scale * k];
  }

  // ---------------------------------------------------------------- сцена
  function buildBouquet(W, H, seed) {
    const r = rng(seed || 23122026);
    const S = Math.min(W, H * 0.62);
    const flowers = [
      { cx: W * 0.30, cy: H * 0.24, scale: S / 400, tilt: 0.50, roll: -0.35, delay: 0.00 },
      { cx: W * 0.66, cy: H * 0.40, scale: S / 450, tilt: 0.38, roll: 0.55, delay: 0.16 },
      { cx: W * 0.32, cy: H * 0.66, scale: S / 440, tilt: 0.70, roll: -0.15, delay: 0.30 },
    ];
    const base = [W * 0.56, H * 1.0];
    const strokes = [];   // {pts:[[x,y]...], color, alpha, width, start, dur, glow}

    function addStroke(pts, color, alpha, width, start, dur, glow) {
      strokes.push({ pts, color, alpha, width, start, dur, glow: !!glow, drawn: 0 });
    }

    // тонкие белые нити «паутинкой» за букетом, как в string art
    const anchors = [];
    flowers.forEach((F) => { for (let i = 0; i < 26; i++) {
      const a = r() * Math.PI * 2, d = (60 + r() * 150) * F.scale;
      anchors.push([F.cx + Math.cos(a) * d, F.cy + Math.sin(a) * d * 0.8]);
    } });
    for (let k = 0; k < 220; k++) {
      const a = anchors[Math.floor(r() * anchors.length)], b = anchors[Math.floor(r() * anchors.length)];
      if (Math.hypot(a[0] - b[0], a[1] - b[1]) < 40) continue;
      addStroke([a, [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], b], WHITE, 0.07, 0.6, r() * 0.35, 0.5, true);
    }

    // стебли
    const stemPts = (from, to, bend) => {
      const pts = [];
      for (let i = 0; i <= 40; i++) {
        const t = i / 40;
        const x = from[0] + (to[0] - from[0]) * t + Math.sin(t * Math.PI) * bend;
        const y = from[1] + (to[1] - from[1]) * t;
        pts.push([x, y]);
      }
      return pts;
    };
    flowers.forEach((F, fi) => {
      for (let k = 0; k < 14; k++) {
        const j = (r() - 0.5) * 4;
        addStroke(stemPts([base[0] + j, base[1]], [F.cx + j * 0.5, F.cy + 18 * F.scale], (fi - 1) * 40 + j * 3),
          mix(GREEN, LIME, r() * 0.3), 0.18, 1.1, 0.0 + r() * 0.08, 0.5, false);
      }
    });
    // бутон
    const bud = { cx: W * 0.83, cy: H * 0.10 };
    for (let k = 0; k < 10; k++) {
      const j = (r() - 0.5) * 3;
      addStroke(stemPts([base[0] + j, base[1]], [bud.cx + j, bud.cy + 70], 30), GREEN, 0.18, 1, r() * 0.08, 0.55);
    }
    for (let k = 0; k < 90; k++) {
      const s = (k / 89) * 2 - 1, pts = [];
      for (let i = 0; i <= 24; i++) {
        const t = i / 24, w = 15 * Math.sin(Math.PI * Math.pow(t, 0.7)) * (1 - t * 0.4);
        pts.push([bud.cx + s * w + Math.sin(t * 2) * 4, bud.cy + 70 - t * 120]);
      }
      addStroke(pts, mix(GREEN, LIME, 0.3 + 0.5 * (1 - Math.abs(s))), 0.16, 1, 0.35 + r() * 0.1, 0.5);
    }
    // листья
    for (let li = 0; li < 5; li++) {
      const t0 = 0.45 + r() * 0.4, side = li % 2 ? 1 : -1;
      const F = flowers[li % 3];
      const sx = base[0] + (F.cx - base[0]) * (1 - t0), sy = base[1] + (F.cy - base[1]) * (1 - t0);
      const ang = -Math.PI / 2 + side * (0.6 + r() * 0.5), len = 90 + r() * 60;
      for (let k = 0; k < 40; k++) {
        const s = (k / 39) * 2 - 1, pts = [];
        for (let i = 0; i <= 20; i++) {
          const t = i / 20, w = 13 * Math.sin(Math.PI * t), x = t * len, y = s * w + side * t * t * 20;
          pts.push([sx + x * Math.cos(ang) - y * Math.sin(ang), sy + x * Math.sin(ang) + y * Math.cos(ang)]);
        }
        addStroke(pts, mix(GREEN, LIME, 0.2 + 0.4 * (1 - Math.abs(s))), 0.14, 1, 0.2 + r() * 0.15, 0.45);
      }
    }

    // цветы: 6 лепестков, нити, «пух» по краям, крапинки, тычинки
    flowers.forEach((F) => {
      for (let pi = 0; pi < 6; pi++) {
        const P = {
          L: 150 * (pi % 2 ? 0.94 : 1.0) * (0.95 + r() * 0.1),
          W: 44 * (pi % 2 ? 0.86 : 1.0),
          curl: (r() - 0.5) * 0.12,
          recurve: 0.55 + r() * 0.25,
        };
        const PF = Object.assign({}, F, { petalA: (pi / 6) * Math.PI * 2 + (pi % 2 ? 0.52 : 0) * 0 + r() * 0.12 });
        const start = 0.45 + F.delay + pi * 0.025;
        const N = 120;
        for (let k = 0; k < N; k++) {
          const s = (k / (N - 1)) * 2 - 1, pts = [];
          for (let i = 0; i <= 28; i++) {
            const t = i / 28;
            pts.push(project(petalPoint(t, s + (r() - 0.5) * 0.02, P), PF));
          }
          const edge = Math.abs(s);
          let c = mix(PINK, DEEP, Math.max(0, 0.55 - edge) * 0.9);
          c = mix(c, WHITE, Math.pow(edge, 4) * 0.85);
          if (edge < 0.1) c = mix(c, LIME, 0.7 - edge * 5);
          addStroke(pts, c, 0.42, 1.1, start + r() * 0.05, 0.55, false);
        }
        // пушистая кромка
        for (let k = 0; k < 70; k++) {
          const t = 0.08 + r() * 0.88, s = r() < 0.5 ? -1 : 1;
          const a = project(petalPoint(t, s, P), PF), b = project(petalPoint(t, s * (1.12 + r() * 0.18), P), PF);
          addStroke([a, b], WHITE, 0.4, 0.7, start + 0.45 + r() * 0.2, 0.15, true);
        }
        // крапинки
        for (let k = 0; k < 40; k++) {
          const t = 0.1 + r() * 0.5, s = (r() - 0.5) * 1.2;
          const a = project(petalPoint(t, s, P), PF);
          addStroke([a, [a[0] + 1.2, a[1] + 0.9]], [110, 6, 45], 0.85, 2.6 * F.scale, start + 0.5 + r() * 0.2, 0.05, false);
        }
      }
      // тычинки и пестик
      for (let k = 0; k < 7; k++) {
        const ang = (k / 7) * Math.PI * 2 + r() * 0.4, len = 95 + r() * 25, pts = [];
        const isPistil = k === 6;
        for (let i = 0; i <= 16; i++) {
          const t = i / 16;
          pts.push(project([t * len, Math.sin(t * 2) * 8, -t * 40], Object.assign({}, F, { petalA: ang })));
        }
        addStroke(pts, isPistil ? LIME : mix(LIME, WHITE, 0.3), 0.9, 1.8, 0.95 + F.delay, 0.3, false);
        const tip = pts[pts.length - 1], prev = pts[pts.length - 2];
        strokes.push({ kind: "ellipse", x: tip[0], y: tip[1], rx: (isPistil ? 5 : 9) * F.scale * 1.05,
          ry: (isPistil ? 5 : 3.4) * F.scale * 1.05, rot: Math.atan2(tip[1] - prev[1], tip[0] - prev[0]) + Math.PI / 2,
          color: isPistil ? [120, 160, 70] : ANTHER, start: 1.2 + F.delay, dur: 0.05, drawn: 0, pts: [0, 0] });
      }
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

    const strokes = buildBouquet(W, H, opts.seed);
    const CODE_T = opts.code ? (opts.codeSeconds ?? 2.6) : 0, BLOOM_T = opts.bloomSeconds ?? 6;
    const code = (opts.code || "").split("\n").filter(Boolean);
    const caption = opts.caption || [];
    const signature = opts.signature || "";
    let time = 0;

    function drawCode(alpha) {
      if (!code.length || alpha <= 0) return;
      ctx.save(); ctx.globalAlpha = alpha;
      const fs = Math.max(9, Math.round(W / 34)), lh = fs * 1.35;
      ctx.font = `${fs}px ui-monospace, Menlo, Consolas, monospace`;
      const scroll = Math.min(1, time / CODE_T) * Math.max(0, code.length * lh - H * 0.7);
      ctx.translate(14, 40 - scroll);
      for (let i = 0; i < code.length; i++) {
        const y = i * lh;
        if (y - scroll < -lh || y - scroll > H) continue;
        const line = code[i];
        ctx.fillStyle = /^\s*\/\//.test(line) ? "rgba(140,150,170,.75)" : /function|const|for|return|let/.test(line) ? "rgba(255,170,205,.9)" : "rgba(220,225,235,.85)";
        ctx.fillText(line.slice(0, 60), 0, y);
      }
      ctx.restore();
    }

    function drawCaption(alpha) {
      if (alpha <= 0 || (!caption.length && !signature)) return;
      ctx.save(); ctx.globalAlpha = alpha; ctx.textAlign = "center";
      const fs = Math.round(W / 17);
      const by = H * 0.50 - fs * 1.1, bh = fs * 1.25 * caption.length + fs * 0.6;
      const g = ctx.createLinearGradient(0, by - 20, 0, by + bh + 20);
      g.addColorStop(0, "rgba(0,0,0,0)"); g.addColorStop(0.3, "rgba(0,0,0,.55)");
      g.addColorStop(0.7, "rgba(0,0,0,.55)"); g.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = g; ctx.fillRect(0, by - 20, W, bh + 40);
      ctx.shadowColor = "rgba(0,0,0,.95)"; ctx.shadowBlur = 14;
      ctx.font = `600 ${fs}px "Manrope", system-ui, sans-serif`; ctx.fillStyle = "#fff";
      caption.forEach((l, i) => ctx.fillText(l, W / 2, H * 0.50 + i * fs * 1.25));
      if (signature) {
        ctx.font = `italic 600 ${Math.round(fs * 1.15)}px "Cormorant Garamond", Georgia, serif`;
        ctx.fillStyle = "rgba(255,200,222,1)";
        ctx.fillText(signature, W / 2, H * 0.91);
      }
      ctx.restore();
    }

    function step(dt) {
      time += dt;
      const bloom = Math.max(0, (time - CODE_T * 0.75) / BLOOM_T);   // 0..1+
      // докрашиваем новые куски нитей на накопительный слой
      for (const s of strokes) {
        const p = Math.min(1, Math.max(0, (bloom - s.start * 0.62) / (s.dur * 0.62)));
        if (s.kind === "ellipse") {
          if (p >= 1 && !s.drawn) {
            lctx.globalCompositeOperation = "source-over";
            lctx.fillStyle = rgba(s.color, 1);
            lctx.beginPath(); lctx.ellipse(s.x, s.y, s.rx, s.ry, s.rot, 0, Math.PI * 2); lctx.fill();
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
      // кадр
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.fillStyle = "#000"; ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(layer, 0, 0);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      drawCode(1 - Math.max(0, (time - CODE_T * 0.6) / (CODE_T * 0.5)));
      const capT = CODE_T * 0.75 + BLOOM_T * 0.8;
      drawCaption(Math.min(1, Math.max(0, (time - capT) / 1.2)));
      return time > capT + 1.5;   // всё показано
    }

    return { step, get time() { return time; } };
  }

  root.CodeFlowers = { createScene };
})(window);
