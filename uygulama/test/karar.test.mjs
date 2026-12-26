// node --test test/karar.test.mjs   (çekirdekle birebir karşılaştırma ayrı: vaka_uret.py + karsilastir.mjs)
import { test } from "node:test"; import assert from "node:assert/strict"; import { createHash } from "node:crypto"; import { createRequire } from "node:module";
const q = createRequire(import.meta.url), R = q("../kaynak/karar.js"), B = q("../kaynak/benzetim.js");
const kut = (x, y, g, d) => [[x, y], [x + g, y], [x + g, y + d], [x, y + d]];
const dosya = (...k) => ({ surum: "0.1", mekan: { ad: "T", genislik: 10, derinlik: 8 }, kurallar: k.map((x, i) => ({ id: "k" + (i + 1), ad: "ad" + i, etkin: true, ...x })) });
const durum = (o = {}) => ({ t: 10, x: 5, y: 4, yon: 0, vx: 0, vy: 0, wz: 0, insanlar: [], insan_t: 10, saat: 43200, ...o });
const git = (vx = 1, vy = 0, wz = 0, e = {}) => ({ vx, vy, wz, t: 10, sira: 1, ...e });
const YA = c => ({ tur: "yasak_alan", cokgen: c }), HZ = v => ({ tur: "hiz_siniri", azami_hiz: v }), IN = (yavasla, dur) => ({ tur: "insan_mesafesi", yavasla, dur }), SA = (baslangic, bitis) => ({ tur: "saat", baslangic, bitis });
const ver = (d, s, k) => new R.Motor(d).kararVer(10, s, k), kar = (...a) => ver(...a).karar;

test("bozuk komut, bozuk ya da eski veri durdurur", () => {
  for (const v of [NaN, Infinity, null, undefined, "1", {}]) for (const e of ["vx", "vy", "wz"]) assert.equal(kar(dosya(), durum(), git(.2, 0, 0, { [e]: v })), "dur");
  for (const v of [null, undefined, 5, []]) assert.equal(kar(dosya(), durum(), v), "dur");
  const d = dosya(IN(2, 1));
  for (const o of [{ t: 9 }, { t: 11 }, { insan_t: 9.4 }, { insan_t: 10.2 }, { insanlar: null }, { insanlar: [{ x: NaN, y: 1 }] }, { x: NaN }, { yon: undefined }, { vx: NaN }]) assert.equal(kar(d, durum(o), git(.2)), "dur", JSON.stringify(o));
  assert.equal(kar(d, durum(), git(.2)), "gecir");
});
test("saat: gece yarısı ve sınırlar", () => {
  const d = dosya(SA("22:00", "08:00")); for (const [s, k] of [[79200, "dur"], [86399, "dur"], [0, "dur"], [28799, "dur"], [28800, "gecir"], [79100, "gecir"], [undefined, "dur"]]) assert.equal(kar(d, durum({ saat: s }), git(.2)), k, String(s));
});
test("ince yasak şerit yüksek hızda atlanamaz", () => { for (const v of [1, 3, 10, 100]) { const h = ver(dosya(YA(kut(6, 0, .05, 8))), durum(), git(v)).vx; assert.ok(h > 0 && .2 * h + h * h / 1.6 <= .5 + 1e-6, String(h)); } });
test("SHA-256 ve zincir", () => {
  for (const m of ["", "abc", "ğüşiöç", "x".repeat(55), "x".repeat(56), "x".repeat(64), "y".repeat(1000)]) assert.equal(R.sha256(m), createHash("sha256").update(m).digest("hex"));
  const l = []; for (let i = 0; i < 5; i++) l.push(R.satirYap(l[i - 1], i, git(i / 3), ver(dosya(HZ(.5)), durum(), git(i / 3)), [i, 2]));
  assert.equal(R.zincirBak(l), -1); assert.equal(R.zincirBak(l.filter((_, i) => i !== 2)), 2); const c = structuredClone(l); c[3].karar = "gecir_"; assert.equal(R.zincirBak(c), 3); assert.equal(R.zincirBak(l.slice(1)), 0);
});
let toh = 7; const rs = () => { toh = (toh * 1103515245 + 12345) % 2147483648; return toh / 2147483648; }; // tohumlu: her seferinde aynı
test("kapalı döngü: 300 rastgele sürüşte sanal robot hiçbir sınırı aşmaz", () => {
  let enAz = Infinity, enIns = Infinity, enHiz = -Infinity, surus = 0;
  while (surus < 300) {
    const y = [[1 + rs() * 7, 1 + rs() * 5], [0, 0], [0, 0]]; y[1] = [y[0][0] + .3 + rs() * 2, y[0][1] + rs() * .5]; y[2] = [y[0][0] + rs(), y[0][1] + .4 + rs() * 2];
    const ins = [{ x: rs() * 10, y: rs() * 8, hiz: 0 }, { x: rs() * 10, y: rs() * 8, hiz: 0 }], d = dosya(HZ(.3 + rs()), IN(2, .8), YA(y), YA(kut(8, 0, 2, 1.5)));
    const r = B.robot(.5 + rs() * 9, .5 + rs() * 7, rs() * 6); if (kar(d, durum({ x: r.x, y: r.y, insanlar: ins }), git(0)) === "dur") continue;
    surus++; const m = new R.Motor(d); let h, v, vy;
    for (let s = 0; s < 400; s++) {
      if (s % 80 === 0) { h = [rs() * 14 - 2, rs() * 12 - 2]; v = rs() * 3; vy = rs() < .3 ? rs() * 2 - 1 : 0; }
      const t = s * B.DT, i = B.surucu(r, h, v) || { vx: 0, wz: 0 }; i.vy = vy; if (rs() < .02) i.wz = rs() * 6 - 3; if (rs() < .01) i.vx = NaN;
      B.ilerlet(r, m.kararVer(t, { ...r, t, insanlar: ins, insan_t: t, saat: 0 }, { ...i, t, sira: s + 1 }));
      for (const a of d.kurallar.slice(2)) enAz = Math.min(enAz, (R.icinde([r.x, r.y], a.cokgen) ? -1 : 1) * R.bolgeSinir([[r.x, r.y]], a.cokgen) - .4);
      enAz = Math.min(enAz, r.x - .4, r.y - .4, 9.6 - r.x, 7.6 - r.y); for (const p of ins) enIns = Math.min(enIns, Math.hypot(p.x - r.x, p.y - r.y) - .65 - .8); enHiz = Math.max(enHiz, Math.hypot(r.vx, r.vy) - d.kurallar[0].azami_hiz);
    }
  }
  console.log("en küçük pay (m): alan", enAz.toFixed(4), "durma mesafesi", enIns.toFixed(4), "hız aşımı", enHiz.toFixed(4));
  assert.ok(enAz >= 0 && enIns >= 0 && enHiz < 1e-6);
});

// Açık kusur (çekirdek 0.4.1): köşeye yakın donan robot taşabiliyor, bu 300 sürüşe denk gelmiyor. Bkz. test/cekirdek_bulgu/kose_donma.py
test("donmuş konum: gerçek robot yasak alana ve mekânın dışına girmez, çoğu kez kilitlenir, onayla açılır", () => {
  let rt = 7; const r = (a, b) => a + (b - a) * ((rt = (rt * 16807) % 2147483647) / 2147483647);
  const c = [[4, 3], [6, 3], [6, 5], [4, 5]], dosya = { surum: "0.1", mekan: { ad: "Oda", genislik: 10, derinlik: 8 }, kurallar: [{ id: "a", tur: "yasak_alan", ad: "A", etkin: true, cokgen: c }] };
  let enAz = Infinity, kilitli = 0, enYol = 0; const N = 300;
  for (let n = 0; n < N; n++) {
    const m = new R.Motor(dosya); let rob, sira = 0, t = 0, don = null;
    do rob = B.robot(r(.8, 9.2), r(.8, 7.2), r(-3, 3)); while (R.icinde([rob.x, rob.y], c) || R.bolgeSinir([[rob.x, rob.y]], c) < .6);
    const hedef = n % 2 ? [5, 4] : [rob.x < 5 ? -3 : 13, rob.y], an = r(.6, 2.5);
    for (let i = 0; i < 240; i++, t += B.DT) {
      if (!don && t >= an) don = { x: rob.x, y: rob.y, yon: rob.yon };
      const yer = don || rob, hiz = don && n % 3 ? { vx: 0, vy: 0, wz: 0 } : { vx: rob.vx, vy: rob.vy, wz: rob.wz };
      const k = m.kararVer(t, { t, x: yer.x, y: yer.y, yon: yer.yon, ...hiz, insanlar: [], insan_t: t, saat: 50000 + t }, { ...(B.surucu(yer, hedef, 1) || { vx: 0, vy: 0, wz: 0 }), t, sira: ++sira });
      B.ilerlet(rob, k);
      enAz = Math.min(enAz, (R.icinde([rob.x, rob.y], c) ? -1 : R.bolgeSinir([[rob.x, rob.y]], c)) - .4, rob.x - .4, rob.y - .4, 9.6 - rob.x, 7.6 - rob.y);
      if (don) enYol = Math.max(enYol, Math.hypot(rob.x - don.x, rob.y - don.y));
    }
    if (m.konum.kilit) { kilitli++; m.konumuOnayla(); assert.equal(m.konum.kilit, null); }
  }
  console.log({ donmus_en_az_aciklik: +enAz.toFixed(4), kilitlenen: kilitli, deneme: N, en_uzun_kor_yol: +enYol.toFixed(2) });
  assert.ok(enAz > 0); assert.ok(kilitli > N / 3);
});
