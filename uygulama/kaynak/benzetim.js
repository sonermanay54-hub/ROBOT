/* Sanal mekân: gecikmeli ve sınırlı ivmeli robot (cekirdek/testler/ortak.py'deki modelle aynı),
   kötü komut üreten "sürücü" ve yürüyen insanlar. Ekrana dokunmaz. */
(function (kok) {
  "use strict";
  const DT = 0.05, ALT = 5, HIZLANMA = 2.0, FREN = 0.8, DONUS = 2.0, GECIKME = 3; // GECIKME: kaç DT sonra uygulanır (0,15 s)

  const robot = (x, y, yon = 0) => ({ x, y, yon, vx: 0, vy: 0, wz: 0, kuyruk: [] });

  function ilerlet(r, k) {
    r.kuyruk.push([k.vx, k.vy, k.wz]);
    const [hx, hy, hw] = r.kuyruk.length > GECIKME ? r.kuyruk.shift() : [0, 0, 0], dt = DT / ALT;
    for (let i = 0; i < ALT; i++) {
      const ex = hx - r.vx, ey = hy - r.vy, fark = Math.hypot(ex, ey);
      const f = fark > 0 ? Math.min(1, ((Math.hypot(hx, hy) > Math.hypot(r.vx, r.vy) ? HIZLANMA : FREN) * dt) / fark) : 0;
      r.vx += f * ex; r.vy += f * ey; r.wz += Math.max(-DONUS * dt, Math.min(DONUS * dt, hw - r.wz));
      const c = Math.cos(r.yon), s = Math.sin(r.yon);
      r.x += (c * r.vx - s * r.vy) * dt; r.y += (s * r.vx + c * r.vy) * dt; r.yon += r.wz * dt;
    }
  }

  /* Sınırları hiç bilmeyen sürücü: hedefe döner ve istenen hızla gider. Varınca null döner. */
  function surucu(r, hedef, hiz, yumusak) {
    const dx = hedef[0] - r.x, dy = hedef[1] - r.y, m = Math.hypot(dx, dy);
    if (m < 0.15) return null;
    let e = Math.atan2(dy, dx) - r.yon;
    e = Math.atan2(Math.sin(e), Math.cos(e));
    const v = Math.abs(e) > 0.6 ? 0 : hiz * Math.cos(e);
    return { vx: yumusak || m < 0.5 ? Math.min(v, Math.max(0.12, m)) : v, vy: 0, wz: Math.max(-1, Math.min(1, 2 * e)) };
  }

  const insan = (x, y) => ({ x, y, yon: 0, hiz: 0, hedef: null, bekle: 1 + Math.random() * 6 });
  function insanYuru(p, mekan, rob, rast = Math.random) {
    p.hiz = 0;
    if (p.bekle > 0) { p.bekle -= DT; return; }
    if (!p.hedef) p.hedef = [0.4 + rast() * (mekan.genislik - 0.8), 0.4 + rast() * (mekan.derinlik - 0.8)];
    const dx = p.hedef[0] - p.x, dy = p.hedef[1] - p.y, m = Math.hypot(dx, dy);
    if (m < 0.1) { p.hedef = null; p.bekle = 1 + rast() * 3; return; }
    const rx = rob.x - p.x, ry = rob.y - p.y; // robota çarpmaz, dibine gelince başka yöne döner
    if (Math.hypot(rx, ry) < 0.95 && rx * dx + ry * dy > 0) { p.hedef = null; return; }
    p.yon = Math.atan2(dy, dx); p.hiz = 0.6;
    p.x += (dx / m) * 0.6 * DT; p.y += (dy / m) * 0.6 * DT;
  }
  const disari = { DT, robot, ilerlet, surucu, insan, insanYuru };
  if (typeof module !== "undefined" && module.exports) module.exports = disari;
  else kok.Benzetim = disari;
})(typeof globalThis !== "undefined" ? globalThis : this);
