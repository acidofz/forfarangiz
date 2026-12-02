// Лёгкий снег на canvas. Отключается, если в системе просят меньше анимаций.
(function () {
  if (window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const c = document.createElement("canvas");
  c.className = "snow";
  document.body.appendChild(c);
  const ctx = c.getContext("2d");
  let W, H, flakes;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  function resize() {
    W = c.width = innerWidth * dpr; H = c.height = innerHeight * dpr;
    c.style.width = innerWidth + "px"; c.style.height = innerHeight + "px";
    const n = Math.round(Math.min(70, innerWidth / 8));
    flakes = Array.from({ length: n }, () => ({
      x: Math.random() * W, y: Math.random() * H,
      r: (1 + Math.random() * 2.4) * dpr, s: (0.3 + Math.random() * 0.9) * dpr,
      w: Math.random() * Math.PI * 2, a: 0.35 + Math.random() * 0.5,
    }));
  }
  resize(); addEventListener("resize", resize);
  const color = getComputedStyle(document.documentElement).getPropertyValue("--snow").trim() || "255,255,255";
  (function tick() {
    ctx.clearRect(0, 0, W, H);
    for (const f of flakes) {
      f.y += f.s; f.w += 0.01; f.x += Math.sin(f.w) * 0.4 * dpr;
      if (f.y > H + 5) { f.y = -5; f.x = Math.random() * W; }
      ctx.beginPath(); ctx.arc(f.x, f.y, f.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(${color},${f.a})`; ctx.fill();
    }
    requestAnimationFrame(tick);
  })();
})();
