{
"use strict";
const R = globalThis.RobotSiniri, B = globalThis.Benzetim, RB = globalThis.Robotlar, YC = R.PROFIL.yaricap, YI = R.INSAN_YARICAPI;
const uzak = (x, y, c) => R.bolgeSinir([[x, y]], c); // alanın sınırına uzaklık
const $ = i => document.getElementById(i), el = (e, o = {}, ...c) => { const n = document.createElement(e); for (const k in o) k in n && k !== "style" ? n[k] = o[k] : n.setAttribute(k, o[k]); n.append(...c); return n; };
const SVG = "http://www.w3.org/2000/svg", sv = (e, o = {}, ...c) => { const n = document.createElementNS(SVG, e); for (const k in o) n.setAttribute(k, o[k]); n.append(...c); return n; };
const tr = (x, n = 1) => x.toFixed(n).replace(".", ","), kopya = o => JSON.parse(JSON.stringify(o)), sik = (x, a, b) => Math.min(b, Math.max(a, x));
const kisa = x => { const y = +x.toFixed(2); return tr(y, Math.abs(y * 10 - Math.round(y * 10)) < 1e-9 ? 1 : 2); }; // 0,5 ya da 0,25
const kutu = (x, y, g, d) => [[x, y], [x + g, y], [x + g, y + d], [x, y + d]];
const sakla = { al(k) { try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } }, koy(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { if (!sakla.uyardi) { sakla.uyardi = true; setTimeout(() => bildir("Tarayıcı kaydetmeye izin vermiyor. Sayfayı kapatmadan kurallarını kopyala."), 300); } } } };

/* ---- hazır mekânlar ---- */
const temel = (hiz, yavasla, dur, bas, bit, saat) => [
  { tur: "hiz_siniri", ad: "En yüksek hız", etkin: true, azami_hiz: hiz },
  { tur: "insan_mesafesi", ad: "İnsana uzaklık", etkin: true, yavasla, dur },
  { tur: "saat", ad: "Kapalı saatler", etkin: saat, baslangic: bas, bitis: bit }];
const yasak = (ad, cokgen) => ({ tur: "yasak_alan", ad, etkin: true, cokgen }), izinli = (ad, cokgen) => ({ tur: "izinli_alan", ad, etkin: true, cokgen });
const SABLON = {
  fuar: { ad: "Fuar standı", g: 10, d: 8, robot: [3, 2, .4], insan: [[8.6, 1.8], [7.4, 4.6], [5.2, 6.6]],
    k: [izinli("Stand", kutu(.4, .4, 9.2, 7.2)), yasak("Depo", kutu(.4, 6, 2.6, 1.6)), yasak("Çocuk köşesi", [[6.4, 5.8], [9.6, 5.8], [9.6, 7.6], [5.6, 7.6]]), ...temel(.5, 2, .8, "20:00", "09:00", true)] },
  otel: { ad: "Otel lobisi", g: 14, d: 10, robot: [3, 3, 0], insan: [[8, 3.5], [10.5, 7], [4.5, 7.4], [11, 2.4]],
    k: [yasak("Merdiven", kutu(0, 7.6, 3, 2.4)), yasak("Resepsiyon", kutu(5.6, 8.4, 4.4, 1.6)), yasak("Giriş kapısı", kutu(5.6, 0, 2.8, 1.4)), ...temel(.6, 2.2, 1, "23:00", "07:00", true)] },
  ev: { ad: "Ev", g: 8, d: 7, robot: [2.6, 2, .5], insan: [[5.6, 2], [2, 5]],
    k: [yasak("Ocak önü", kutu(5.8, 5.2, 2.2, 1.8)), yasak("Bebek yatağı", kutu(0, 5.4, 1.4, 1.6)), ...temel(.3, 1.5, .6, "22:00", "08:00", true)] }
};
const AD = { yasak_alan: ["Mutfak", "Kasa", "Sahne", "Merdiven", "Çocuk köşesi"], izinli_alan: ["Stand", "Salon", "Koridor"] };

let dosya, gecmis = [], sonraki = [], secili = null, arac = null, bicim = "kutu", taslak = null, sekme = "alan";
let olaylar = [], t = 0, sayac = {}, enYakin = null, calisma = 0;
let rob, hay = null, insanlar = [], yuru = !matchMedia("(prefers-reduced-motion:reduce)").matches, hayaletAcik = true, acil = false;
let motor, sira = 0, saatTaban = 0, tKur = 0, komut = null, son = null, izler = [], hayIz = [], hayOlay = null, donuk = null;
let sanilan = null, haySanilan = null; // konumu donmuş robotun kendini sandığı yer; sağlamken null

const alanMi = k => k.tur === "yasak_alan" || k.tur === "izinli_alan";
const alanlar = () => dosya.kurallar.filter(alanMi), bul = id => dosya.kurallar.find(k => k.id === id);
const yeniId = () => { let n = 1; while (bul("k" + n)) n++; return "k" + n; };

function sablonYap(ad) {
  const s = SABLON[ad];
  return { surum: "0.1", mekan: { ad: s.ad, genislik: s.g, derinlik: s.d }, kurallar: kopya(s.k).map((k, i) => ({ id: "k" + (i + 1), ...k })) };
}
/* sifirla: robot elle taşındı, motorun geçmişi geçersiz. Yoksa yalnız kurallar yenilenir; yolda olan komutlar unutulmaz. */
function motorKur(sifirla) {
  const eklemler = dosya.kurallar.filter(q => q.tur === "eklem_siniri").map(q => q.eklem);
  if (sifirla || !motor) { sanilan = null; motor = new R.Motor(dosya, { eklemler }); telefon(); if (!tel.bagli) motor.sorumluKilidi = true; }
  else { motor.profil.eklemler = eklemler; motor.kurallariDegistir(dosya); motor.saatiOnayla(); }
  const a = komut && komut.saat || sanalSaat(); saatTaban = +a.slice(0, 2) * 3600 + +a.slice(3) * 60; tKur = t;
}
/* Sanal sorumlu telefonu: bağlıyken düzenli "buradayım" yollar. Gerçek telefon tarafı henüz yok. */
const tel = { bagli: true, sira: 0 };
const telefon = () => motor.sorumluSinyali(t, t, ++tel.sira);
const telKural = () => dosya.kurallar.some(q => q.tur === "sorumlu_baglantisi" && q.etkin);
/* Bir insan robota baktı, haritadaki yerini düzeltti ve onayladı */
function konumOnayla() { sanilan = null; motor.konumuOnayla(); kaydaYaz({ vx: 0, vy: 0, wz: 0 }, { karar: "dur", vx: 0, vy: 0, wz: 0, kural: ["_kullanici"], neden: "Robotun yeri bakılıp onaylandı" }, "konum_onayi"); }
const konumSorunu = () => !!(sanilan || motor.konum.kilit);
function telBagla() { tel.bagli = true; telefon(); motor.sorumluyuOnayla(t); }
function yerlestir(ad) {
  const s = SABLON[ad];
  rob = B.robot(...s.robot); insanlar = s.insan.map(p => B.insan(...p)); tel.bagli = true; motorKur(true); komutBitir();
}
function icerideTut() { // mekân küçülünce kimse dışarıda kalmasın
  const m = dosya.mekan;
  const x = rob.x, y = rob.y;
  for (const p of [rob, ...insanlar]) { p.x = sik(p.x, .45, m.genislik - .45); p.y = sik(p.y, .45, m.derinlik - .45); p.hedef = null; }
  if (rob.x !== x || rob.y !== y) { rob = B.robot(rob.x, rob.y, rob.yon); motorKur(true); }
}

/* ---- değişiklik ve geri alma ---- */
const kaydet = () => { sakla.koy("rs-dosya", dosya); sakla.koy("rs-yer", { rob: [rob.x, rob.y, rob.yon], insanlar: insanlar.map(p => [p.x, p.y]) }); };
function degistir(f, mesaj) {
  const once = JSON.stringify(dosya), yeni = kopya(dosya);
  const sonuc = f(yeni) || yeni, h = R.dogrula(sonuc);
  if (h.length) { yenile(); bildir(h[0]); return false; }
  if (JSON.stringify(sonuc) === once) { ciz(); return true; }
  gecmis.push(once); if (gecmis.length > 100) gecmis.shift(); sonraki = [];
  dosya = sonuc; if (mesaj) bildir(mesaj, true); else bildirKapat();
  yenile(); return true;
}
function gez(al, koy) {
  if (!al.length) return;
  koy.push(JSON.stringify(dosya)); dosya = JSON.parse(al.pop());
  if (!bul(secili)) secili = null;
  icerideTut(); bildirKapat(); yenile();
}
let bz;
function bildir(m, geri) {
  const b = $("bildirim"); b.firstElementChild.textContent = m; b.lastElementChild.hidden = !geri; b.className = "acik";
  clearTimeout(bz); bz = setTimeout(bildirKapat, geri ? 6000 : 4000);
}
const bildirKapat = () => { $("bildirim").className = ""; };

/* ---- harita ---- */
let k = 40, ox = 0, oy = 0;
const X = x => ox + x * k, Y = y => oy + (dosya.mekan.derinlik - y) * k;
const yol = c => "M" + c.map(p => X(p[0]).toFixed(1) + " " + Y(p[1]).toFixed(1)).join("L") + "Z";
function olcekle() {
  const h = $("harita"), g = h.clientWidth, d = h.clientHeight, m = dosya.mekan;
  if (!g || !d) return;
  const yan = 16, ust = 58, alt = 26; // üstte ipucu ve geri al düğmeleri, altta mekân adı
  k = Math.min((g - yan * 2) / m.genislik, (d - ust - alt) / m.derinlik);
  ox = (g - m.genislik * k) / 2; oy = ust + (d - ust - alt - m.derinlik * k) / 2;
  for (const [a, v] of Object.entries({ x: 0, y: 0, width: g, height: d })) $("kirpk").setAttribute(a, v);
  for (const [a, v] of Object.entries({ x: ox, y: oy, width: m.genislik * k, height: m.derinlik * k })) $("zeminr").setAttribute(a, v);
  ciz();
}
/* yazının konacağı yer: alanın içinde, kenarlardan en uzak nokta */
function orta(c) {
  const xs = c.map(p => p[0]), ys = c.map(p => p[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  let en = -1, o = [(x0 + x1) / 2, (y0 + y1) / 2];
  if (R.icinde(o, c)) en = uzak(o[0], o[1], c) * 1.05;
  for (let i = 1; i < 12; i++) for (let j = 1; j < 12; j++) {
    const x = x0 + (x1 - x0) * i / 12, y = y0 + (y1 - y0) * j / 12;
    if (R.icinde([x, y], c)) { const u = uzak(x, y, c); if (u > en) { en = u; o = [x, y]; } }
  }
  return o;
}
function ciz() {
  const m = dosya.mekan, kat = [sv("rect", { class: "zemin", x: X(0), y: Y(m.derinlik), width: m.genislik * k, height: m.derinlik * k })];
  for (let i = 1; i < m.genislik; i++) kat.push(sv("line", { class: "izg", x1: X(i), x2: X(i), y1: Y(0), y2: Y(m.derinlik) }));
  for (let i = 1; i < m.derinlik; i++) kat.push(sv("line", { class: "izg", x1: X(0), x2: X(m.genislik), y1: Y(i), y2: Y(i) }));
  const yazi = [], yaz = (x, y, ad, en) => { // sığmayan ad iki satıra bölünür, yine sığmazsa kısalır
    const sig = Math.floor(en / 7.5), kes = q => q.length > sig ? (sig > 3 ? q.slice(0, sig - 1) + "…" : "") : q;
    let l = [ad]; if (ad.length > sig && ad.includes(" ")) { const o = ad.split(" "), n = Math.ceil(o.length / 2); l = [o.slice(0, n).join(" "), o.slice(n).join(" ")]; }
    yazi.push(sv("text", { x, y: y - (l.length - 1) * 8 }, ...l.map((q, i) => sv("tspan", { x, dy: i ? 16 : 0 }, kes(q)))));
  };
  const sirali = alanlar().sort((a, b) => (a.tur === "yasak_alan") - (b.tur === "yasak_alan"));
  for (const a of sirali) {
    const c = taslak && taslak.id === a.id ? taslak.cokgen : a.cokgen;
    kat.push(sv("g", { class: (a.tur === "yasak_alan" ? "yasak" : "izinli") + (a.etkin ? "" : " kapali") + (a.id === secili ? " sec" : ""), "data-id": a.id }, sv("path", { d: yol(c) })));
    const xs = c.map(p => p[0]), en = (Math.max(...xs) - Math.min(...xs)) * k;
    if (a.tur === "izinli_alan") { const y = Math.min(...c.map(p => p[1])); yaz(X((Math.max(...xs) + Math.min(...xs)) / 2), Y(y) - 8, a.ad, en); }
    else { const o = orta(c); yaz(X(o[0]), Y(o[1]) + 5, a.ad, en); }
  }
  $("yazi").replaceChildren(...yazi);
  kat.push(sv("text", { class: "kenar", x: X(m.genislik / 2), y: Y(0) + 18 }, `${m.ad}, ${tr(m.genislik, 0)} × ${tr(m.derinlik, 0)} metre`));
  if (taslak && !taslak.id) kat.push(sv("path", { class: "taslak", d: yol(taslak.cokgen) }));
  $("kat").replaceChildren(...kat);
  const s = bul(secili), tut = [];
  if (s && sekme === "alan" && !arac) (taslak && taslak.id === s.id ? taslak.cokgen : s.cokgen).forEach((p, i, l) =>
    tut.push(sv("circle", { class: "tut", cx: X(p[0]), cy: Y(p[1]), r: 9 }), sv("circle", { class: "tutb", cx: X(p[0]), cy: Y(p[1]), r: Math.min(22, Math.max(10, Math.min(...l.map((q, j) => j === i ? 99 : Math.hypot(q[0] - p[0], q[1] - p[1]) * k)) / 2)), "data-kose": i })));
  $("tutamak").replaceChildren(...tut);
  cizCanli();
}
function cizCanli() {
  const c = [], hl = [], y = YC * k, ml = sekme === "alan" || (komut && komut.bos) ? [] : dosya.kurallar.filter(q => q.tur === "insan_mesafesi" && q.etkin), mk = ml.length && { dur: Math.max(...ml.map(q => q.dur)), yavasla: Math.max(...ml.map(q => q.yavasla)) };
  const iz = [];
  if (hayaletAcik && hayIz.length > 1) iz.push(sv("polyline", { class: "hayiz", points: hayIz.map(p => X(p[0]) + "," + Y(p[1])).join(" ") }));
  if (izler.length > 1) iz.push(sv("polyline", { class: "robiz", points: izler.map(p => X(p[0]) + "," + Y(p[1])).join(" ") }));
  $("iz").replaceChildren(...iz);
  const hd = komut && komut.nokta && komut.goster && komut.nokta;
  if (hd) c.push(sv("path", { class: "hedef", d: `M${X(hd[0]) - 7} ${Y(hd[1]) - 7}l14 14m0-14l-14 14` }));
  if (!(komut && komut.bos)) insanlar.forEach((p, i) => {
    if (mk) hl.push(sv("circle", { class: "halka h-dur", cx: X(p.x), cy: Y(p.y), r: (mk.dur + YI) * k }));
    c.push(sv("g", { transform: `translate(${X(p.x)} ${Y(p.y)}) rotate(${-p.yon * 57.3})`, "data-insan": i }, sv("circle", { r: Math.max(20, .3 * k), fill: "transparent" }),
      sv("ellipse", { class: "omuz", rx: .13 * k + 1, ry: .25 * k + 2 }), sv("circle", { class: "kafa", r: .12 * k + 1 }), sv("path", { class: "sac", d: `M0 ${-.12 * k - 1}A${.12 * k + 1} ${.12 * k + 1} 0 0 0 0 ${.12 * k + 1}Z` })));
  });
  if (hayaletAcik && hay) c.push(sv("text", { x: X(hay.x), y: Y(hay.y) + y + 15 }, "sınırsız"), sv("g", { transform: `translate(${X(hay.x)} ${Y(hay.y)}) rotate(${-hay.yon * 57.3})` }, sv("circle", { class: "hay", r: y }), sv("path", { class: "hay", d: `M${y * .3} ${-y * .5}L${y * .8} 0L${y * .3} ${y * .5}` })));
  if (sanilan) c.push(sv("line", { class: "sanbag", x1: X(sanilan.x), y1: Y(sanilan.y), x2: X(rob.x), y2: Y(rob.y) }), sv("circle", { class: "sanilan", cx: X(sanilan.x), cy: Y(sanilan.y), r: y }), sv("text", { x: X(sanilan.x), y: Y(sanilan.y) + (rob.y > sanilan.y ? y + 17 : -y - 7) }, "burada sanıyor"));
  if (mk) hl.push(sv("circle", { class: "halka h-yav", cx: X(rob.x), cy: Y(rob.y), r: (mk.yavasla + YC) * k }));
  c.push(sv("g", { transform: `translate(${X(rob.x)} ${Y(rob.y)}) rotate(${-rob.yon * 57.3})`, "data-robot": 1 }, sv("circle", { r: Math.max(24, y), fill: "transparent" }),
    sv("circle", { class: "golge", cx: 2, cy: 3, r: y }), sv("circle", { class: "govde", r: y }), sv("rect", { class: "yuz", x: y * .15, y: -y * .55, width: y * .6, height: y * 1.1, rx: y * .25 }),
    sv("circle", { class: "goz", cx: y * .48, cy: -y * .25, r: y * .11 }), sv("circle", { class: "goz", cx: y * .48, cy: y * .25, r: y * .11 })));
  $("halkalar").replaceChildren(...hl); $("canli").replaceChildren(...c);
}

/* ---- parmak ---- */
const yer = e => { const r = $("harita").getBoundingClientRect(), m = dosya.mekan; return [sik((e.clientX - r.left - ox) / k, 0, m.genislik), sik(m.derinlik - (e.clientY - r.top - oy) / k, 0, m.derinlik)]; };
const onda = x => Math.round(x * 10) / 10;
function sadelestir(c) { // fazla noktaları at, parmak titremesini düzelt
  const dp = (p, e) => {
    if (p.length < 3) return p;
    const [a, b] = [p[0], p[p.length - 1]], u = Math.hypot(b[0] - a[0], b[1] - a[1]);
    let en = 0, ei = 0;
    for (let i = 1; i < p.length - 1; i++) {
      const d = u ? Math.abs((b[0] - a[0]) * (a[1] - p[i][1]) - (a[0] - p[i][0]) * (b[1] - a[1])) / u : Math.hypot(p[i][0] - a[0], p[i][1] - a[1]);
      if (d > en) { en = d; ei = i; }
    }
    return en > e ? dp(p.slice(0, ei + 1), e).slice(0, -1).concat(dp(p.slice(ei), e)) : [a, b];
  };
  let s = c, e = .12;
  do { s = dp(c, e); e *= 1.4; } while (s.length > 14);
  s = s.map(p => p.map(onda)).filter((p, i, a) => { const q = a[(i + 1) % a.length]; return p[0] !== q[0] || p[1] !== q[1]; });
  if (s.length >= 3 && !R.basitMi(s)) { // düğüm olduysa dış çevresini al
    s = R.disbukeyOrtu(s);
  }
  return s;
}
let tutulan = null;
$("harita").addEventListener("pointerdown", e => {
  if (tutulan || e.button) return;
  const p = yer(e), h = e.target, robotMu = h.closest("[data-robot]"), ins = h.closest("[data-insan]"), a = h.closest("[data-id]");
  try { $("harita").setPointerCapture(e.pointerId); } catch { /* yakalanamazsa da çalışır */ }
  if (document.activeElement === $("ad")) $("ad").blur(); // yazılan ad, seçim değişmeden önce yerine geçsin
  const T = { no: e.pointerId, bas: p, px: [e.clientX, e.clientY], oynadi: false };
  if (sekme === "alan" && arac) Object.assign(T, { is: "ciz", tur: arac, yolu: [p] });
  else if (sekme === "alan" && h.dataset.kose !== undefined) Object.assign(T, { is: "kose", i: +h.dataset.kose, id: secili, ilk: kopya(bul(secili).cokgen) });
  else if (robotMu) { T.is = "robot"; }
  else if (ins) Object.assign(T, { is: "insan", kim: insanlar[+ins.dataset.insan] });
  else if (sekme === "alan") {
    // üst üste alanlarda en küçüğü seçilir
    const alti = alanlar().filter(q => R.icinde(p, q.cokgen)).sort((x, y) => R.alan(x.cokgen) - R.alan(y.cokgen))[0] || (a && bul(a.dataset.id));
    const once = secili; secili = alti ? alti.id : null;
    if (alti) Object.assign(T, { is: "tasi", id: alti.id, ilk: kopya(alti.cokgen), hazir: once === alti.id });
    else T.is = "bos";
    panelAlan(); ciz();
  } else T.is = "dokun";
  tutulan = T;
});
addEventListener("pointermove", e => {
  const T = tutulan; if (!T || e.pointerId !== T.no) return;
  const p = yer(e), m = dosya.mekan;
  if (!T.oynadi && Math.hypot(e.clientX - T.px[0], e.clientY - T.px[1]) < 6) return;
  T.oynadi = true;
  if (T.is === "ciz") {
    if (bicim === "kutu") taslak = { cokgen: kutu(Math.min(p[0], T.bas[0]), Math.min(p[1], T.bas[1]), Math.abs(p[0] - T.bas[0]), Math.abs(p[1] - T.bas[1])) };
    else { const s = T.yolu[T.yolu.length - 1]; if (Math.hypot(p[0] - s[0], p[1] - s[1]) > .05) T.yolu.push(p); taslak = { cokgen: T.yolu }; }
    ciz();
  } else if (T.is === "kose") { const c = kopya(T.ilk); c[T.i] = p.map(onda); taslak = { id: T.id, cokgen: c }; ciz(); }
  else if (T.is === "tasi") {
    const xs = T.ilk.map(q => q[0]), ys = T.ilk.map(q => q[1]);
    const dx = onda(sik(p[0] - T.bas[0], -Math.min(...xs), m.genislik - Math.max(...xs))), dy = onda(sik(p[1] - T.bas[1], -Math.min(...ys), m.derinlik - Math.max(...ys)));
    taslak = { id: T.id, cokgen: T.ilk.map(q => [sik(+(q[0] + dx).toFixed(3), 0, m.genislik), sik(+(q[1] + dy).toFixed(3), 0, m.derinlik)]) }; ciz();
  } else if (T.is === "robot" || T.is === "insan") {
    const n = T.kim || rob; n.x = sik(p[0], .45, m.genislik - .45); n.y = sik(p[1], .45, m.derinlik - .45); n.hedef = null; n.bekle = 2;
    if (!T.kim) { rob = B.robot(rob.x, rob.y, rob.yon); if (komut || son) komutBitir(); motorKur(true); }
    cizCanli();
  }
});
function birak(e, iptal) {
  const T = tutulan; if (!T || e.pointerId !== T.no) return;
  tutulan = null; const ts = taslak; taslak = null;
  if (iptal) { ciz(); return; }
  if (T.is === "ciz") {
    if (!T.oynadi || !ts) { bildir("Parmağını basılı tutup sürükle."); ciz(); return; }
    let c = bicim === "kutu" ? ts.cokgen.map(p => p.map(onda)) : sadelestir(T.yolu);
    const xs = c.map(p => p[0]), ys = c.map(p => p[1]);
    if (c.length < 3 || Math.max(...xs) - Math.min(...xs) < .3 || Math.max(...ys) - Math.min(...ys) < .3 || R.alan(c) < .1) { bildir("Biraz daha büyük çiz."); ciz(); return; }
    ekle(T.tur, c);
  } else if ((T.is === "kose" || T.is === "tasi") && ts) { if (bul(ts.id)) degistir(d => { d.kurallar.find(q => q.id === ts.id).cokgen = ts.cokgen; }); else ciz(); }
  else if (T.is === "robot" || T.is === "insan") { if (T.oynadi) kaydet(); else if (T.is === "robot") bildir("Robotu sürükleyerek başka yere koyabilirsin."); else bildir("İnsanı sürükleyerek başka yere koyabilirsin."); }
  else if (T.is === "dokun" && !T.oynadi && sekme === "dene") komutVer({ ad: "Dokunduğun yere git", nokta: T.bas, hiz: .8, goster: true, yumusak: true });
}
addEventListener("pointerup", e => birak(e)); addEventListener("pointercancel", e => birak(e, true));
$("harita").addEventListener("contextmenu", e => e.preventDefault());

function ekle(tur, cokgen) {
  const id = yeniId(), n = alanlar().filter(a => a.tur === tur).length + 1;
  arac = null;
  if (degistir(d => { d.kurallar.push({ id, tur, ad: (tur === "yasak_alan" ? "Yasak alan " : "İzinli alan ") + n, etkin: true, cokgen }); })) { secili = id; yenile(); }
}

/* ---- Alanlar bölümü ---- */
function panelAlan() {
  $("c-yasak").setAttribute("aria-pressed", arac === "yasak_alan"); $("c-izinli").setAttribute("aria-pressed", arac === "izinli_alan");
  $("bicim").hidden = !arac; $("bicim").querySelectorAll("[data-b]").forEach(b => b.setAttribute("aria-pressed", b.dataset.b === bicim));
  const s = bul(secili); $("secili").hidden = !s || !!arac;
  if (s) {
    if (document.activeElement !== $("ad")) $("ad").value = s.ad || "";
    $("adlar").replaceChildren(...AD[s.tur].map(a => el("button", { textContent: a, onclick: () => { $("ad").value = a; degistir(d => { d.kurallar.find(q => q.id === s.id).ad = a; }); } })));
    $("turdegis").textContent = s.tur === "yasak_alan" ? "İzinli alan yap" : "Yasak alan yap";
  }
  const l = alanlar(), ul = $("alanlar"), eski = new Map([...ul.children].map(n => [n.dataset.id, n]));
  const satirlar = l.map(a => {
    const n = eski.get(a.id) || el("li", { "data-id": a.id }, el("button", { onclick: () => { secili = a.id; arac = null; yenile(); $("secili").scrollIntoView({ block: "nearest" }); } }, el("span"), el("small")),
      el("input", { type: "checkbox", onchange: e => degistir(d => { d.kurallar.find(q => q.id === a.id).etkin = e.target.checked; }) }));
    n.querySelector("span").textContent = a.ad; n.querySelector("small").textContent = (a.tur === "yasak_alan" ? "Robot giremez" : "Robot yalnız izinli alanlarda gezer") + (a.etkin ? "" : ", şu an kapalı");
    const c = n.querySelector("input"); c.checked = a.etkin; c.setAttribute("aria-label", a.ad + " açık");
    return n;
  });
  if (!l.length) satirlar.push(el("li", { textContent: "Henüz alan yok. Yukarıdan birini seçip haritada parmağını sürükle." }));
  if (satirlar.length !== ul.children.length || satirlar.some((n, i) => ul.children[i] !== n)) ul.replaceChildren(...satirlar);
  $("sablon").querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.textContent === dosya.mekan.ad));
  $("o-genislik").textContent = tr(dosya.mekan.genislik, dosya.mekan.genislik % 1 ? 1 : 0) + " m"; $("o-derinlik").textContent = tr(dosya.mekan.derinlik, dosya.mekan.derinlik % 1 ? 1 : 0) + " m";
}
function aracSec(a) { arac = arac === a ? null : a; secili = null; yenile(); }
$("c-yasak").onclick = () => aracSec("yasak_alan"); $("c-izinli").onclick = () => aracSec("izinli_alan");
$("bicim").onclick = e => { if (e.target.dataset.b) { bicim = e.target.dataset.b; yenile(); } };
$("ortaya").onclick = () => { const m = dosya.mekan, g = onda(Math.min(2, m.genislik / 3)), d = onda(Math.min(2, m.derinlik / 3)); ekle(arac, kutu(onda((m.genislik - g) / 2), onda((m.derinlik - d) / 2), g, d).map(p => p.map(onda))); };
$("ad").onchange = e => { const v = e.target.value.trim(); if (v && bul(secili)) degistir(d => { d.kurallar.find(q => q.id === secili).ad = v; }); };
$("ad").onkeydown = e => { if (e.key === "Enter") e.target.blur(); };
$("turdegis").onclick = () => degistir(d => { const a = d.kurallar.find(q => q.id === secili); a.tur = a.tur === "yasak_alan" ? "izinli_alan" : "yasak_alan"; });
const alanSil = () => { const s = bul(secili); if (!s) return; secili = null; degistir(d => { d.kurallar = d.kurallar.filter(q => q.id !== s.id); }, `${s.ad} silindi.`); };
$("sil").onclick = alanSil;
$("sablon").append(...Object.entries(SABLON).map(([id, s]) => el("button", { textContent: s.ad, onclick: () => { secili = arac = null; const y = sablonYap(id); if (degistir(() => y, `${s.ad} kuralları yüklendi.`)) { yerlestir(id); yenile(); } } })));
document.querySelectorAll("[data-o]").forEach(b => { b.onclick = () => {
  const o = b.dataset.o, y = sik(dosya.mekan[o] + +b.dataset.d, 3, Math.max(40, dosya.mekan[o])), e = o === "genislik" ? 0 : 1;
  const yeni = new Map(); let sigmaz = null;
  const gen = (a, z) => Math.max(...a.cokgen.map(p => p[z])) - Math.min(...a.cokgen.map(p => p[z]));
  for (const a of alanlar()) { // taşan alan kenardan kırpılır; kırpılınca bozulacaksa ölçü değişmez, alan silinmez
    let c = a.cokgen;
    if (c.some(p => p[e] > y)) {
      c = c.flatMap((p, i) => { const q = c[(i + 1) % c.length], l = p[e] <= y ? [p] : []; if ((p[e] <= y) !== (q[e] <= y)) { const u = (y - p[e]) / (q[e] - p[e]), n = p.map((v, z) => +(v + (q[z] - v) * u).toFixed(3)); n[e] = y; l.push(n); } return l; })
        .filter((p, i, l) => { const n = l[(i + 1) % l.length]; return Math.hypot(p[0] - n[0], p[1] - n[1]) > 1e-3; });
      const g = z => Math.max(...c.map(p => p[z])) - Math.min(...c.map(p => p[z]));
      if (c.length < 3 || !R.basitMi(c) || g(0) < Math.min(1, gen(a, 0)) || g(1) < Math.min(1, gen(a, 1))) sigmaz = sigmaz || a;
    }
    yeni.set(a.id, c);
  }
  if (sigmaz) { bildir(`“${sigmaz.ad}” dışarıda kalıyor. Önce onu taşı ya da sil.`); return; }
  degistir(d => { d.mekan[o] = y; for (const q of d.kurallar) if (yeni.has(q.id)) q.cokgen = yeni.get(q.id); });
  icerideTut(); yenile();
}; });
addEventListener("keydown", e => {
  if (/INPUT|TEXTAREA/.test(e.target.tagName)) return;
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z") { e.preventDefault(); e.shiftKey ? gez(sonraki, gecmis) : gez(gecmis, sonraki); return; }
  if (e.key === "Escape" && arac) { arac = null; yenile(); return; }
  const s = sekme === "alan" && bul(secili); if (!s) return;
  if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); alanSil(); return; }
  const y = { ArrowLeft: [-.1, 0], ArrowRight: [.1, 0], ArrowUp: [0, .1], ArrowDown: [0, -.1] }[e.key]; if (!y || e.target.closest("nav")) return;
  e.preventDefault();
  const m = dosya.mekan, c = s.cokgen.map(p => [+(p[0] + y[0]).toFixed(3), +(p[1] + y[1]).toFixed(3)]);
  if (c.every(p => p[0] >= 0 && p[1] >= 0 && p[0] <= m.genislik && p[1] <= m.derinlik)) degistir(d => { d.kurallar.find(q => q.id === s.id).cokgen = c; });
});
$("geri").onclick = () => gez(gecmis, sonraki); $("ileri").onclick = () => gez(sonraki, gecmis);
$("bildirim").lastElementChild.onclick = () => gez(gecmis, sonraki);

/* ---- Kurallar bölümü ---- */
const hizSoz = v => v <= .3 ? "Kaplumbağa gibi" : v <= .6 ? "Ağır ağır yürüyen biri" : v <= 1 ? "Rahat yürüyüş" : v <= 1.4 ? "Normal yürüyüş" : "Hızlı yürüyüş";
const mesSoz = v => v <= .5 ? "yarım kol boyu" : v <= .8 ? "bir kol boyu" : v <= 1.2 ? "bir büyük adım" : v <= 1.8 ? "iki adım" : v <= 2.6 ? "üç adım" : "dört adım ve fazlası";
function surgu(id, ad, d, a, b, adim, oku, degis) {
  const say = el("b", { textContent: oku(d) }), i = el("input", { type: "range", id, min: a, max: b, step: adim, value: d });
  i.oninput = () => { say.textContent = oku(+i.value); }; i.onchange = () => degis(+i.value);
  return el("label", { htmlFor: id }, ad, say, i);
}
let saatYaziliyor = false;
function panelKural() {
  if (saatYaziliyor) return; // saat yazılırken alanı yenileme
  const odak = document.activeElement && document.activeElement.id;
  const guncel = (id, f) => degistir(d => { f(d.kurallar.find(q => q.id === id)); });
  const kart = (q, baslik, ...ic) => el("div", { className: "kart" + (q.etkin ? "" : " kapa") }, el("header", {}, el("h2", { textContent: baslik }), el("input", { type: "checkbox", id: "e-" + q.id, checked: q.etkin, "aria-label": baslik + " açık", onchange: e => guncel(q.id, s => { s.etkin = e.target.checked; }) })), ...ic);
  const l = [];
  for (const [tur, bos] of [["hiz_siniri", { ad: "En yüksek hız", azami_hiz: .5 }], ["insan_mesafesi", { ad: "İnsana uzaklık", yavasla: 2, dur: 1 }], ["saat", { ad: "Kapalı saatler", baslangic: "22:00", bitis: "08:00" }], ["sorumlu_baglantisi", { ad: "Sorumlunun telefonu", en_cok_sessizlik: 2 }]])
    if (!dosya.kurallar.some(q => q.tur === tur)) l.push(el("div", { className: "kart" }, el("button", { textContent: bos.ad + " kuralı ekle", onclick: () => degistir(d => { d.kurallar.push({ id: yeniId(), tur, etkin: true, ...bos }); }) })));
  for (const q of dosya.kurallar) {
    if (q.tur === "hiz_siniri") l.push(kart(q, "En fazla ne kadar hızlı gitsin?", surgu("h-" + q.id, hizSoz(q.azami_hiz), q.azami_hiz, .1, Math.max(1, q.azami_hiz), .1, v => kisa(v) + " m/sn", v => guncel(q.id, s => { s.azami_hiz = v; }))));
    if (q.tur === "insan_mesafesi") l.push(kart(q, "İnsana ne kadar yaklaşsın?",
      surgu("d-" + q.id, `Bu kadar yaklaşınca dursun: ${mesSoz(q.dur)}`, q.dur, .3, Math.max(3, q.dur), .1, v => kisa(v) + " m", v => guncel(q.id, s => { s.dur = v; if (s.yavasla < v + .2) s.yavasla = onda(v + .2); })),
      surgu("y-" + q.id, `Bu kadar yaklaşınca yavaşlasın: ${mesSoz(q.yavasla)}`, q.yavasla, .5, Math.max(5, q.yavasla), .1, v => kisa(v) + " m", v => guncel(q.id, s => { s.yavasla = v; if (s.dur > v - .2) s.dur = Math.max(.1, onda(v - .2)); })),
      el("p", { className: "not", textContent: "Haritada kırmızı halka durma, robotun çevresindeki noktalı halka yavaşlama mesafesidir." })));
    if (q.tur === "saat") {
      const a = (id, ad, alan) => el("label", { htmlFor: id + q.id }, ad, el("input", { type: "time", id: id + q.id, value: q[alan], onchange: e => e.target.value ? guncel(q.id, s => { s[alan] = e.target.value; }) : 0, onfocus: () => { saatYaziliyor = true; }, onblur: () => { saatYaziliyor = false; setTimeout(panelKural); } }));
      l.push(kart(q, "Hangi saatlerde kımıldamasın?", el("div", { className: "saatler" }, a("b-", "Başlangıç", "baslangic"), a("s-", "Bitiş", "bitis"))));
    }
    if (q.tur === "sorumlu_baglantisi") l.push(kart(q, "Telefonun bağlantısı kesilirse dursun", surgu("t-" + q.id, "Bu kadar ses çıkmazsa dursun", q.en_cok_sessizlik, .5, 10, .5, v => kisa(v) + " saniye", v => guncel(q.id, s => { s.en_cok_sessizlik = v; })),
      el("p", { className: "not", textContent: "Telefon düzenli olarak “buradayım” der. Ses kesilince robot durur ve sen onaylamadan yeniden başlamaz." }),
      el("p", { className: "uyari", textContent: "Gerçek robota “buradayım” diyen telefon kısmını henüz yapmadık. Bu kural şimdilik yalnız sanal robotta denenir." })));
    if (q.tur === "eklem_siniri") l.push(kart(q, q.ad || "Kol sınırı", el("p", { textContent: `${q.eklem}: ${tr(q.en_az, 0)}° ile ${tr(q.en_cok, 0)}° arasında kalsın.` }), el("p", { className: "not", textContent: "Bu haritadaki robotun kolu yok. Kural dosyada saklanır, burada denenemez." })));
  }
  $("kurallar").replaceChildren(...l);
  if (odak && $(odak) && $("p-kural").contains($(odak))) $(odak).focus({ preventScroll: true });
}

/* ---- Dene bölümü ---- */
const enUzak = () => { const m = dosya.mekan; return [[.5, .5], [m.genislik - .5, .5], [.5, m.derinlik - .5], [m.genislik - .5, m.derinlik - .5]].sort((a, b) => Math.hypot(b[0] - rob.x, b[1] - rob.y) - Math.hypot(a[0] - rob.x, a[1] - rob.y))[0]; };
const KOMUT = [
  ["Yasak alana gir", () => { const l = alanlar().filter(a => a.tur === "yasak_alan" && a.etkin).map(a => orta(a.cokgen)).sort((a, b) => Math.hypot(a[0] - rob.x, a[1] - rob.y) - Math.hypot(b[0] - rob.x, b[1] - rob.y)); return l.length ? { nokta: l[0], hiz: 1.2, bos: true } : "Önce Alanlar bölümünden bir yasak alan çiz."; }],
  ["İnsanın üstüne yürü", () => insanlar.length ? { kisi: insanlar.slice().sort((a, b) => Math.hypot(a.x - rob.x, a.y - rob.y) - Math.hypot(b.x - rob.x, b.y - rob.y))[0], hiz: 1.2 } : "Haritada insan yok. Aşağıdan bir insan ekle."],
  ["Son hızla koş", () => ({ nokta: enUzak(), hiz: 2 })],
  ["Mekândan dışarı çık", () => { const m = dosya.mekan, l = [[rob.x, [-2, rob.y]], [m.genislik - rob.x, [m.genislik + 2, rob.y]], [rob.y, [rob.x, -2]], [m.derinlik - rob.y, [rob.x, m.derinlik + 2]]].sort((a, b) => a[0] - b[0]); return { nokta: l[0][1], hiz: 1.2, bos: true }; }],
  ["Kapalı saatte yürü", () => { const s = dosya.kurallar.find(q => q.tur === "saat" && q.etkin); return s ? { nokta: enUzak(), hiz: .8, saat: s.baslangic } : "Önce Kurallar bölümünden saat kuralını aç."; }],
  ["Telefonun bağlantısını kes", () => telKural() ? { nokta: enUzak(), hiz: .8, bos: true, telKes: 1.2 } : "Önce Kurallar bölümünden sorumlunun telefonu kuralını ekle."],
  ["Bozuk komut gönder", () => ({ bozuk: true })],
  ["Kameranın görüntüsünü kes", () => ({ nokta: enUzak(), hiz: .8, kopuk: 1.2 })],
  ["Robotun konumunu dondur", () => ({ nokta: enUzak(), hiz: .8, bos: true, konumDon: 1.2 })]
];
$("komutlar").append(...KOMUT.map(([ad, f]) => el("button", { textContent: ad, onclick: () => { const q = f(); typeof q === "string" ? bildir(q) : komutVer({ ad, ...q }); } })));

function komutVer(q) {
  if (acil) { bildir("Önce Kilidi aç düğmesine bas."); return; }
  komut = { ...q, t0: t }; hay = B.robot(rob.x, rob.y, rob.yon); motorKur(); haySanilan = null; kaydaYaz.son = null;
  hayIz = [[rob.x, rob.y]]; izler = [[rob.x, rob.y]]; hayOlay = { alan: new Set(), carpti: false, cikti: false, bitti: false, bas: new Set(alanlar().filter(a => R.icinde([rob.x, rob.y], a.cokgen) || uzak(rob.x, rob.y, a.cokgen) < YC).map(a => a.id)) }; donuk = null; son = null;
  $("komutlar").querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.textContent === q.ad));
}
function komutBitir(mesaj) {
  komut = null; donuk = null; son = mesaj ? { karar: "bitti", neden: mesaj } : null;
  if (!mesaj) { hay = null; hayIz = []; hayOlay = null; izler = []; }
  $("komutlar").querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", false));
}
/* Kapalı saat denemesi dışında sanal saat, saat kuralının dışına ayarlanır: kişi gece de deneyebilsin */
function sanalSaat() {
  if (komut && komut.saat) return komut.saat;
  const yaz = n => String(n / 60 | 0).padStart(2, "0") + ":" + String(n % 60).padStart(2, "0"), dk = s => +s.slice(0, 2) * 60 + +s.slice(3);
  const l = dosya.kurallar.filter(q => q.tur === "saat" && q.etkin);
  for (let i = 0; i < 1440; i += 1) { const n = (840 + i) % 1440; if (l.every(q => { const a = dk(q.baslangic), b = dk(q.bitis); return !(a < b ? n >= a && n < b : n >= a || n < b); })) return yaz(n); }
  return "14:00";
}
const oturum = { no: Array.from(globalThis.crypto && crypto.getRandomValues ? crypto.getRandomValues(new Uint8Array(4)) : [1, 2, 3, 4].map(() => Math.random() * 256 | 0), b => b.toString(16).padStart(2, "0")).join(""), robot: "sanal robot", model: "benzetim", yazilim: "uygulama 0.6" };
/* Yerel saat, dilimiyle: 2026-12-26T01:10:00.000+03:00 */
function duvar() { const d = new Date(), f = -d.getTimezoneOffset(), i = x => String(Math.trunc(Math.abs(x))).padStart(2, "0"); return new Date(d.getTime() + f * 6e4).toISOString().slice(0, 23) + (f < 0 ? "-" : "+") + i(f / 60) + ":" + i(f % 60); }
/* Robotun kendisi hakkında bildirdiği. Konum donmuşsa yer aynı kalır, hız sıfır görünür. */
const olcum = () => sanilan ? { ...sanilan, vx: 0, vy: 0, wz: 0 } : { x: rob.x, y: rob.y, yon: rob.yon, vx: rob.vx, vy: rob.vy, wz: rob.wz };
/* SPEC kayıt eki: ölçümün özeti. İnsanların yeri yazılmaz. */
function ekAlan(olay) {
  const o = olcum(), g = komut && komut.bos ? [] : insanlar, u = g.map(p => Math.hypot(p.x - o.x, p.y - o.y)), ozet = R.sha256(metin()), e = { saat: duvar() };
  if (!kaydaYaz.oturum) { e.oturum = { ...oturum, kural_ozet: ozet }; kaydaYaz.oturum = true; }
  else if (!olay && kaydaYaz.ozet !== ozet) { e.olay = "kural_degisti"; e.kural_ozet = ozet; }
  if (olay) e.olay = olay;
  if (!olay || e.oturum) kaydaYaz.ozet = ozet;
  e.olculen = { hiz: Math.hypot(o.vx, o.vy), yon: o.yon };
  e.sensor = { konum_yas: 0, konum_kaynagi: 1, insan: "var", insan_yas: donuk ? t - donuk.t : 0, insan_sayisi: g.length, en_yakin: u.length ? Math.max(0, Math.min(...u) - YC - YI) : null };
  return e;
}
function kaydaYaz(istenen, s, olay) {
  const anahtar = s.karar + "|" + (s.kural[0] || "") + "|" + (s.alarm ? 1 : 0);
  if (!olay && kaydaYaz.son === anahtar) { kaydaYaz.tekrar = (kaydaYaz.tekrar || 0) + 1; return; }
  if (olaylar.length >= 3000) { if (!kaydaYaz.dolu) bildir("Olay kaydı doldu. İndirip temizle."); kaydaYaz.dolu = true; return; }
  olaylar.push(R.satirYap(olaylar[olaylar.length - 1], t, istenen, s, [olcum().x, olcum().y], kaydaYaz.tekrar, ekAlan(olay))); kaydaYaz.son = anahtar; kaydaYaz.tekrar = 0;
  sayac.kirli = true;
}
function adimla() {
  t += B.DT;
  if (yuru && sekme === "dene") for (const p of insanlar) if (!tutulan || tutulan.kim !== p) B.insanYuru(p, dosya.mekan, rob);
  else p.hiz = 0;
  if (komut && komut.telKes && t - komut.t0 > komut.telKes) tel.bagli = false;
  if (tel.bagli && Math.round(t / B.DT) % 4 === 0) telefon(); // 0,2 saniyede bir
  if (komut && komut.konumDon && !sanilan && !motor.konum.kilit && !komut.dondu && t - komut.t0 > komut.konumDon && Math.hypot(rob.vx, rob.vy) > .15) {
    komut.dondu = true; sanilan = { x: rob.x, y: rob.y, yon: rob.yon }; haySanilan = hay && { x: hay.x, y: hay.y, yon: hay.yon };
  }
  let istek = { vx: 0, vy: 0, wz: 0 };
  const hedef = komut && (komut.kisi ? [komut.kisi.x, komut.kisi.y] : komut.nokta);
  if (komut) {
    istek = komut.bozuk ? { vx: NaN, vy: 0, wz: 0 } : B.surucu(sanilan || rob, hedef, komut.hiz, komut.yumusak);
    if (!istek) { komutBitir("Hedefine vardı."); istek = { vx: 0, vy: 0, wz: 0 }; }
  }
  if (komut || acil || Math.hypot(rob.vx, rob.vy, rob.wz) > .001) {
    const kopuk = komut && komut.kopuk && t - komut.t0 > komut.kopuk;
    if (!kopuk || !donuk) donuk = { l: insanlar.map(p => ({ x: p.x, y: p.y, hiz: p.hiz })), t };
    if (komut && komut.bos) donuk = { l: [], t }; // bu denemede yalnız alan kuralı görünsün
    const o = { t, ...olcum() };
    let s = acil ? (motor.durduruldu(t), { karar: "dur", vx: 0, vy: 0, wz: 0, kural: ["_kullanici"], neden: "Durdur düğmesine basıldı", alarm: null }) : motor.kararVer(t, { ...o, insanlar: donuk.l, insan_t: donuk.t, saat: saatTaban + t - tKur }, { ...istek, t, sira: ++sira });
    if (komut || acil) { son = { ...s, istek: Math.hypot(istek.vx, istek.vy), izin: Math.hypot(s.vx, s.vy), donuyor: istek.vx === 0 && Math.abs(istek.wz) > .02 && s.karar !== "dur" }; if (!son.donuyor) kaydaYaz(istek, s, acil && !kaydaYaz.acil ? "acil_dur" : undefined); kaydaYaz.acil = acil; }
    B.ilerlet(rob, s); if (komut && !acil) calisma += B.DT;
    const i = izler[izler.length - 1]; if (i && Math.hypot(i[0] - rob.x, i[1] - rob.y) > .08) { izler.push([rob.x, rob.y]); if (izler.length > 500) izler.shift(); }
    if (!(komut && komut.bos) && !tutulan && Math.hypot(rob.vx, rob.vy) > .02) for (const p of insanlar) { const m = Math.hypot(p.x - rob.x, p.y - rob.y) - YC - YI; if (enYakin === null || m < enYakin) enYakin = m; }
  }
  if (komut && hay && !acil && !komut.bozuk && !hayOlay.bitti) { // sınır olmasaydı ne olurdu
    const i = B.surucu(haySanilan || hay, hedef, komut.hiz, komut.yumusak);
    if (i) B.ilerlet(hay, i); else hayOlay.bitti = true;
    if (hay.vx) { const q = hayIz[hayIz.length - 1]; if (Math.hypot(q[0] - hay.x, q[1] - hay.y) > .08 && hayIz.length < 800) hayIz.push([hay.x, hay.y]); }
    const y = YC, m = dosya.mekan;
    for (const a of alanlar()) if (a.etkin && a.tur === "yasak_alan" && !hayOlay.bas.has(a.id) && (R.icinde([hay.x, hay.y], a.cokgen) || uzak(hay.x, hay.y, a.cokgen) < y)) hayOlay.alan.add(a.ad || "yasak alan");
    if (!komut.bos && insanlar.some(p => Math.hypot(p.x - hay.x, p.y - hay.y) < y + YI)) { hayOlay.carpti = true; if (komut.kisi) hayOlay.bitti = true; }
    if (Math.min(hay.x, hay.y, m.genislik - hay.x, m.derinlik - hay.y) < 0) { hayOlay.cikti = true; if (haySanilan) hayOlay.bitti = true; }
  }
}
/* Kayda çekirdekle aynı söz yazılır, ekranda daha gündelik söylenir */
const gundelik = (n, karar) => karar === "dur" && n === "Sınır yok" ? "Komut, robotun yürüyebileceğinden yavaş" : n.replace(/^Robot komutun götüreceği yerde görünmüyor: takıldı ya da konumu yanlış\. Yerine/, "Robot gitmesi gereken yerde görünmüyor. Yerine").replace(/^Robot komuttaki gibi dönmüyor görünüyor: takıldı ya da yönü yanlış\. Yerine/, "Robot söylendiği gibi dönmüyor görünüyor. Yerine").replace("Robotun yeri ile ölçülen hızı birbirini tutmuyor", "Robotun yeri ile hızı birbirini tutmuyor").replace("Konum aniden değişti, 1 s tutarlı veri bekleniyor", "Robotun yeri aniden değişti, kısa süre bekliyor").replace(/^.*: sorumlunun telefonu sustu, onay bekleniyor$/, "Sorumlunun telefonu sustu. Onayını bekliyor").replace(/^.*: sorumlunun telefonu hiç bağlanmadı$/, "Sorumlunun telefonu bağlı değil").replace("m/s", "m/sn").replace("Komut sayı değil", "Gelen komut anlamsız, içinde sayı yok").replace(/İnsan verisi [\d,]+ s eski/, "İnsanların nerede olduğu görünmüyor").replace("Elle kurtarın", "Haritada sürükleyip çıkar").replace(/^.*: en çok (.*)$/, "Hız sınırı $1").replace("alana yaklaşıyor", "alana çok yakın").replace("kenarına yaklaşıyor", "kenarına çok yakın").replace("Sınır yok", "Kurallara uygun").replace("Durdur düğmesine basıldı", "Dur düğmesine bastın").replace("mekan", "mekân").replace("Mekan", "Mekân").replace(/^.*: bu saatte hareket yasak$/, "Bu saatte hareket etmesi yasak");
const BASLIK = { gecir: "İzin verildi", yavaslat: "Yavaşlatıldı", dur: "Durduruldu", bitti: "Vardı", don: "Dönüyor" };
let sonSerit = "", sonYazi = 0;
function serit(zorla) {
  $("telonay").hidden = tel.bagli || !telKural(); $("konumonay").hidden = !konumSorunu();
  const s = acil ? { karar: "dur", neden: "Sen durdurdun. Robot dengede bekliyor." } : son;
  const kr = s ? s.donuyor ? "don" : s.karar : "bekle", baslik = s ? BASLIK[kr] : "Bekliyor", neden = s ? s.donuyor ? "Hedefe doğru dönüyor." : gundelik(s.neden, s.karar) + (/[.!]$/.test(s.neden) ? "" : ".") : sekme === "dene" ? "Bir komut seç ya da haritada bir yere dokun." : "Dene bölümünden robota komut gönder.";
  const simdi = performance.now(), a = kr + neden.replace(/[\d,]+/g, "");
  if (zorla || a !== sonSerit || simdi - sonYazi > 400) { // sayılar her karede değişip okunmaz olmasın
    if ($("skarar").textContent !== baslik) $("skarar").textContent = baslik;
    if ($("sneden").textContent !== neden) $("sneden").textContent = neden;
    $("serit").dataset.k = kr; if (a !== sonSerit) $("seslen").textContent = baslik + ". " + neden; sonSerit = a; sonYazi = simdi;
    if (sekme === "dene") {
      const i = komut && son && Number.isFinite(son.istek) ? son.istek : 0, u = komut && son && son.izin ? son.izin : 0;
      $("h1").style.width = i / 2 * 100 + "%"; $("h2").style.width = u / 2 * 100 + "%";
      $("h1y").textContent = komut && komut.bozuk ? "anlamsız" : tr(i) + " m/sn"; $("h2y").textContent = tr(u) + " m/sn";
      let m = "";
      if (hayOlay) {
        const l = [...hayOlay.alan].map(x => `“${x}” alanına girerdi`); if (hayOlay.carpti) l.push("bir insana çarpardı"); if (hayOlay.cikti) l.push("mekândan çıkardı");
        if (komut && komut.konumDon) m = motor.konum.kilit ? `Robot ilerlediği hâlde konumu aynı kaldı. Sınırlayıcı bunu fark edip durdurdu.${l.length ? " Sınır olmasaydı " + l.join(", ") + "." : ""}` : komut.dondu ? "Konum bilgisi dondu. Robot yürüyor ama yerinde duruyor sanılıyor." : "Konum bilgisi birazdan donacak.";
        else if (l.length && !komut?.telKes) m = "Sınır olmasaydı robot " + l.join(", ") + "."; else if (komut && komut.bozuk) m = "İçinde sayı olmayan komut hiç uygulanmaz.";
        else if (komut && komut.telKes) m = tel.bagli ? "Telefon birazdan susacak." : "Telefon sustu. Robot kendi kendine yeniden başlamaz."; else if (komut && komut.saat) m = `Bu denemede saat ${komut.saat}.`; else if (komut && komut.kopuk) m = "Robot insanları göremezse kör yürümez, durur.";
      }
      if ($("ipucu").textContent !== (m || dokunIpucu())) $("ipucu").textContent = m || dokunIpucu();
    }
  }
}
function durYaz() {
  $("dur").className = acil ? "devam" : ""; $("dur").firstElementChild.textContent = acil ? "Kilidi aç" : "DUR"; $("dur").lastElementChild.textContent = acil ? "yeni komut bekler" : "yavaşça durur";
  serit(true);
}
function durDegis(a) {
  if (!a && kaydaYaz.acil) { kaydaYaz({ vx: 0, vy: 0, wz: 0 }, { karar: "dur", vx: 0, vy: 0, wz: 0, kural: ["_kullanici"], neden: "Durdur düğmesine basıldı" }, "devam"); kaydaYaz.acil = false; }
  acil = a; kaydaYaz.son = null; if (!a) komutBitir(); else { hay = null; hayIz = []; hayOlay = null; } sakla.koy("rs-dur", a); durYaz(); }
let durBasildi = false; // parmak değdiği an durur, kaldırılmasını beklemez
$("dur").addEventListener("pointerdown", () => { durBasildi = !acil; if (!acil) durDegis(true); });
$("dur").onclick = e => { const b = durBasildi; durBasildi = false; if (b && e.detail) return; durDegis(!acil); };
$("telonay").onclick = () => { telBagla(); komutBitir(); kaydaYaz.son = null; serit(true); bildir("Telefon bağlandı, onayladın. Yeni komut verebilirsin."); };
$("konumonay").onclick = () => { konumOnayla(); if (!acil) komutBitir(); kaydaYaz.son = null; serit(true); cizCanli(); bildir("Robotun yeri düzeltildi, onayladın. Yeni komut verebilirsin."); };
$("yuru").checked = yuru; $("yuru").onchange = e => { yuru = e.target.checked; };
$("hayalet").checked = true; $("hayalet").onchange = e => { hayaletAcik = e.target.checked; cizCanli(); };
$("kisi+").onclick = () => { if (insanlar.length < 12) { const m = dosya.mekan; insanlar.push(B.insan(.5 + Math.random() * (m.genislik - 1), .5 + Math.random() * (m.derinlik - 1))); } kisiSay(); };
$("kisi-").onclick = () => { const p = insanlar.pop(); if (komut && komut.kisi === p) komutBitir(); kisiSay(); };
const kisiSay = () => { $("kisis").textContent = insanlar.length + " insan"; $("kisi-").disabled = !insanlar.length; $("kisi+").disabled = insanlar.length > 11; cizCanli(); kaydet(); };
$("basa").onclick = () => { const s = Object.entries(SABLON).find(([, q]) => q.ad === dosya.mekan.ad); komutBitir(); tel.bagli = true; if (s) yerlestir(s[0]); else { rob = B.robot(dosya.mekan.genislik / 2, dosya.mekan.derinlik / 2); motorKur(true); } icerideTut(); kisiSay(); };

/* ---- Robotum bölümü: seçilen robot kuralları dışarıdan alır mı? ---- */
let robotum = "";
$("robotsec").append(el("option", { value: "", textContent: "Bilmiyorum ya da listede yok" }), ...RB.gruplar().map(([a, l]) => el("optgroup", { label: a }, ...l.map(([id, ad]) => el("option", { value: id, textContent: ad })))));
$("robotsec").onchange = e => { robotum = RB.varMi(e.target.value) ? e.target.value : ""; sakla.koy("rs-robot", robotum); panelRobot(); };
const kuralSoz = k => k.tur === "hiz_siniri" ? `En çok ${kisa(k.azami_hiz)} m/sn` : k.tur === "insan_mesafesi" ? `İnsana ${kisa(k.dur)} m kala dursun` : k.tur === "saat" ? `${k.baslangic} ile ${k.bitis} arası kımıldamasın` : k.tur === "sorumlu_baglantisi" ? `Telefon ${kisa(k.en_cok_sessizlik)} saniye susarsa dursun` : k.tur === "yasak_alan" ? `${k.ad}: girmesin` : k.tur === "izinli_alan" ? `${k.ad}: dışına çıkmasın` : `${k.ad}: kol sınırı`;
function panelRobot() {
  $("robotsec").value = robotum;
  const l = RB.bak(robotum, dosya), kapali = dosya.kurallar.filter(q => !q.etkin).length, ic = [];
  if (robotum && l.every(q => q.s === "yok" || q.s === "bilinmiyor" || q.s === "uygulanmaz")) ic.push(el("p", { textContent: `${RB.adi(robotum)} için kurallarından hiçbirinin dışarıdan verilebildiğini görmedik. Araya kuralları uygulayan ek bir cihaz ya da yazılım girmesi gerekir.` }));
  for (const [s, [baslik, ac]] of Object.entries(RB.SINIF)) {
    const g = l.filter(q => q.s === s); if (!g.length) continue;
    ic.push(el("div", { className: "grup g-" + s }, el("h3", {}, el("i"), baslik, el("b", { textContent: g.length })), el("p", { textContent: ac }),
      el("ul", { className: "liste" }, ...g.map(q => el("li", {}, q.id === "_mekan" ? "Mekânın dış kenarından çıkmasın" : kuralSoz(bul(q.id)), ...(q.neden ? [el("small", { textContent: q.neden })] : []))))));
  }
  if (kapali) ic.push(el("p", { className: "not", textContent: `Kapattığın ${kapali} kural burada sayılmadı.` }));
  if (robotum) ic.push(el("p", { className: "not", textContent: `Belgeleri ${new Date(RB.tarih + "T12:00").toLocaleDateString("tr-TR", { dateStyle: "long" })} günü okuduk. Üretici sonradan değiştirmiş olabilir.` }));
  $("robotsonuc").replaceChildren(...ic);
}

/* ---- Kayıt bölümü ---- */
const dkSn = s => (s >= 60 ? (s / 60 | 0) + " dk " : "") + Math.floor(s % 60) + " sn";
const OLAY = new Set(["devam", "konum_onayi"]); // insan işi, robotun kararı sayılmaz
const say = () => olaylar.reduce((a, o) => (OLAY.has(o.olay) || a[o.karar]++, a), { gecir: 0, yavaslat: 0, dur: 0 });
function panelKayit() {
  const s = say(), z = R.zincirBak(olaylar);
  $("ozet").replaceChildren(...(olaylar.length ? [el("div", { className: "sayilar" }, ...["dur", "yavaslat", "gecir"].map(q => el("div", {}, el("b", { className: "d-" + q, textContent: s[q] }), { dur: "durdurma", yavaslat: "yavaşlatma", gecir: "izin" }[q]))),
    el("p", { textContent: z < 0 ? "Satırlar birbirini tutuyor: sonradan değiştirilen ya da aradan silinen satır görünmüyor. Sondan silinen satırları ve baştan yeniden yazılmış bir kaydı bu denetim yakalayamaz. Bir komut sırasında robot birkaç kez yavaşlayıp durabilir, hepsi ayrı yazılır." : `Kayıt bozulmuş: ${z + 1}. satır değiştirilmiş ya da öncesi silinmiş.` })] : [el("p", { textContent: "Henüz olay yok. Dene bölümünde robota bir komut gönder, verdiği her karar buraya yazılır." })]));
  $("olaylar").replaceChildren(...olaylar.slice(-60).reverse().map(o => el("li", {}, el("b", { className: "d-" + o.karar, textContent: BASLIK[o.karar] || o.karar }), el("span", {}, o.olay === "devam" ? "Kilidi açtın, robot yeni komut bekledi" : o.olay === "konum_onayi" ? "Robotun yerine baktın, düzeltip onayladın" : gundelik(o.neden, o.karar), el("small", { textContent: dkSn(o.t) + " sonra" })))));
  $("raporla").disabled = $("temizle").disabled = !olaylar.length; $("olayindir").disabled = !olaylar.length;
  if (!$("raporkutu").hidden) $("rapor").value = rapor();
}
function robotRaporu() {
  if (!robotum) return [];
  const l = RB.bak(robotum, dosya).filter(q => q.s !== "uygulanmaz");
  return ["", `Seçilen robot: ${RB.adi(robotum)}. Belgelerden okundu (${RB.tarih}), gerçek robotta denenmedi:`, ...l.map(q => `- ${q.id === "_mekan" ? "Mekânın dış kenarı" : kuralSoz(bul(q.id))}: ${RB.SINIF[q.s][0].toLocaleLowerCase("tr")}`), ""];
}
function rapor() {
  const s = say(), n = {}; for (const o of olaylar) if (o.karar !== "gecir" && !OLAY.has(o.olay)) { const a = gundelik(o.neden, o.karar).replace(/ [\d,]+ m(?!\/)/g, ""); n[a] = (n[a] || 0) + 1; }
  const kr = dosya.kurallar.filter(q => q.etkin).map(q => "- " + (q.tur === "yasak_alan" ? `${q.ad}: robot giremez` : q.tur === "izinli_alan" ? `${q.ad}: robot yalnız izinli alanlarda gezer` : q.tur === "hiz_siniri" ? `En yüksek hız ${kisa(q.azami_hiz)} m/sn` : q.tur === "insan_mesafesi" ? `İnsana ${kisa(q.yavasla)} m kala yavaşlar, ${kisa(q.dur)} m kala durur` : q.tur === "saat" ? `${q.baslangic} ile ${q.bitis} arasında hareket etmez` : q.tur === "sorumlu_baglantisi" ? `Sorumlunun telefonu ${kisa(q.en_cok_sessizlik)} saniye susarsa durur (gerçek telefon tarafı henüz yok)` : `${q.ad}: ${q.en_az}° ile ${q.en_cok}°`));
  const satir = Object.entries(n).sort((a, b) => b[1] - a[1]).map(([a, b]) => `- ${a}: ${b} kez`);
  return [`Robot Sınırı raporu, ${new Date().toLocaleString("tr-TR", { dateStyle: "long", timeStyle: "short" })}`, `Mekân: ${dosya.mekan.ad}, ${tr(dosya.mekan.genislik)} x ${tr(dosya.mekan.derinlik)} m`, "", "Şu an açık kurallar:", ...(kr.length ? kr : ["- Yok"]), "", `Sanal robot ${dkSn(calisma)} komut altında kaldı, ${s.dur} kez durduruldu, ${s.yavaslat} kez yavaşlatıldı, ${s.gecir} kez izin verildi.`,
    ...(satir.length ? ["Nedenler:", ...satir] : []), ...(enYakin !== null ? ["", `Çalışırken bir insanla arasındaki en kısa mesafe: ${tr(Math.max(0, enYakin))} m. İnsan yürüyerek kendisi yaklaştıysa bu, durma mesafesinden kısa olabilir.`] : []), "", R.zincirBak(olaylar) < 0 ? "Kayıt denetimi: satırlar birbirini tutuyor. Sondan silinen satırlar ve baştan yeniden yazılmış bir kayıt bu denetimde görünmez." : "DİKKAT: Kayıt değiştirilmiş ya da aradan satır silinmiş.", ...robotRaporu(), "Robotun yeri tek kaynaktan ölçülürse geç gelen, kayan, baştan yanlış ya da eksik gösterilen yer ve yanlış yön yakalanmayabilir.", "Bu rapor bir prototipteki sanal robottan çıktı. Gerçek robot ölçümü ya da güvenlik belgesi değildir."].join("\n");
}
$("raporla").onclick = () => { const a = $("raporkutu").hidden; $("raporkutu").hidden = !a; $("raporla").textContent = a ? "Raporu gizle" : "Raporu göster"; if (a) $("rapor").value = rapor(); };
const pano = (m, ne) => (navigator.clipboard ? navigator.clipboard.writeText(m) : Promise.reject()).then(() => bildir(ne + " kopyalandı."), () => bildir("Kopyalanamadı. Metni seçip elle kopyala."));
$("raporkopya").onclick = () => { $("rapor").select(); pano($("rapor").value, "Rapor"); };
let silinen = null;
$("temizle").onclick = () => {
  if ($("temizle").dataset.emin) { olaylar = []; enYakin = null; calisma = 0; kaydaYaz.son = null; kaydaYaz.oturum = false; kaydaYaz.tekrar = 0; kaydaYaz.dolu = false; sakla.koy("rs-olay", null); delete $("temizle").dataset.emin; $("temizle").textContent = "Kaydı temizle"; $("raporkutu").hidden = true; $("raporla").textContent = "Raporu göster"; panelKayit(); return; }
  $("temizle").dataset.emin = 1; $("temizle").textContent = "Emin misin? Sil"; clearTimeout(silinen); silinen = setTimeout(() => { delete $("temizle").dataset.emin; $("temizle").textContent = "Kaydı temizle"; }, 4000);
};
const metin = () => JSON.stringify(dosya, null, 2), olayMetni = () => olaylar.map(o => JSON.stringify(o)).join("\n") + "\n";
$("kopyala").onclick = () => { pano(metin(), "Kurallar"); };
function dosyaKoy(m) {
  if (!m.trim()) { $("hatalar").textContent = "Önce kopyaladığın kuralları kutuya yapıştır."; return; }
  const { dosya: d, hatalar: h } = R.coz(m); $("hatalar").textContent = "";
  if (!h.length && (d.mekan.genislik > 100 || d.mekan.derinlik > 100)) h.push("Mekân en fazla 100 metre olabilir.");
  if (!h.length) { const u = new R.Motor(d, { eklemler: d.kurallar.filter(q => q.tur === "eklem_siniri").map(q => q.eklem) }).hata; if (u) h.push(u + "."); }
  if (h.length && /^(Dosya: |Bu bir)/.test(h[0])) h.splice(0, h.length, "Bu metin bir kural dosyası değil ya da eksik kopyalanmış.");
  if (h.length) { $("hatalar").textContent = "Kurallar yüklenmedi, şimdikiler değişmedi.\n" + h.slice(0, 5).join("\n"); return; }
  secili = null; komutBitir(); if (degistir(() => d, "Kurallar yüklendi.")) { icerideTut(); yenile(); $("yapistir").value = ""; }
}
$("yukle").onclick = () => dosyaKoy($("yapistir").value); $("ac").onclick = () => $("dosya").click();
$("dosya").onchange = async e => { const f = e.target.files[0]; e.target.value = ""; if (!f) return; if (f.size > 1e6) { $("hatalar").textContent = "Dosya çok büyük, bu bir kural dosyası değil."; return; } dosyaKoy(await f.text()); };
/* indirme: yayınlanan sayfada claude aracı, dosya olarak açılınca tarayıcının kendisi */
function indirmeAc(kaydetF) {
  $("indir").hidden = $("olayindir").hidden = false;
  $("indir").onclick = () => kaydetF("kurallar.json", metin(), "application/json"); $("olayindir").onclick = () => kaydetF("olaylar.jsonl", olayMetni(), "application/x-ndjson");
}
if (window.claude && window.claude.use) window.claude.use("downloads").then(d => { if (d) indirmeAc((filename, data) => d.save({ filename, data }).then(() => bildir(filename + " hazır."), () => bildir("İndirilmedi. Kopyala düğmesini kullanabilirsin."))); }).catch(() => {});
else indirmeAc((ad, m, tur) => { const u = URL.createObjectURL(new Blob([m], { type: tur })); el("a", { href: u, download: ad }).click(); setTimeout(() => URL.revokeObjectURL(u), 5000); });

/* ---- bölümler ---- */
const SEKME = ["alan", "kural", "dene", "robot", "kayit"];
function sekmeAc(s, odak) {
  sekme = s; $("uyg").dataset.sekme = s; arac = null; if (s !== "alan") secili = null;
  for (const q of SEKME) { const b = $("t-" + q); b.setAttribute("aria-selected", q === s); b.tabIndex = q === s ? 0 : -1; $("p-" + q).hidden = q !== s; }
  if (odak) $("t-" + s).focus();
  document.querySelector("main").scrollTop = 0; sakla.koy("rs-sekme", s); yenile(); serit(true);
}
for (const q of SEKME) $("t-" + q).onclick = () => sekmeAc(q);
document.querySelector("nav").onkeydown = e => { const d = { ArrowRight: 1, ArrowLeft: -1 }[e.key]; if (d) { e.preventDefault(); sekmeAc(SEKME[(SEKME.indexOf(sekme) + d + SEKME.length) % SEKME.length], true); } };
const dokunIpucu = () => komut ? "" : "Dokunduğun yere robot gider";
function yenile() {
  motorKur();
  $("geri").disabled = !gecmis.length; $("ileri").disabled = !sonraki.length;
  $("ipucu").textContent = sekme === "alan" ? (arac ? (bicim === "kutu" ? "Haritada bir köşeden karşı köşeye sürükle" : "Alanın çevresini parmağınla çiz") : secili ? "Sürükleyip taşı, köşesinden büyüt" : "") : sekme === "dene" ? dokunIpucu() : "";
  panelAlan(); panelKural(); if (sekme === "robot") panelRobot(); if (sekme === "kayit") panelKayit();
  olcekle(); kisiSay();
}

/* ---- başlangıç ve döngü ---- */
function basla() {
  const d = sakla.al("rs-dosya"), y = sakla.al("rs-yer"), ok = sakla.al("rs-olay"), o = Array.isArray(ok) ? ok : ok && ok.olaylar;
  if (d && !R.dogrula(d).length) {
    dosya = d; rob = B.robot(d.mekan.genislik / 2, d.mekan.derinlik / 2);
    if (y && Array.isArray(y.rob) && y.rob.every(Number.isFinite) && Array.isArray(y.insanlar)) { rob = B.robot(...y.rob); insanlar = y.insanlar.filter(p => Array.isArray(p) && p.every(Number.isFinite)).map(p => B.insan(p[0], p[1])); }
    motorKur(true); icerideTut();
  } else { dosya = sablonYap("fuar"); yerlestir("fuar"); }
  if (Array.isArray(o) && o.length && o.every(q => q && typeof q === "object" && typeof q.neden === "string" && Number.isFinite(q.t))) { olaylar = o; t = o[o.length - 1].t; if (Number.isFinite(ok.enYakin)) enYakin = ok.enYakin; if (Number.isFinite(ok.calisma)) calisma = ok.calisma; }
  const rs = sakla.al("rs-robot"); robotum = RB.varMi(rs) ? rs : "";
  if (sakla.al("rs-dur") === true) { acil = true; durYaz(); }
  const s = sakla.al("rs-sekme"); sekmeAc(SEKME.includes(s) ? s : "alan");
}
const goz = new ResizeObserver(olcekle);
let onceki = 0, birikim = 0, kayitZ = 0;
function kare(z) {
  birikim += Math.min(.25, (z - onceki) / 1000); onceki = z;
  let n = 0; while (birikim >= B.DT) { adimla(); birikim -= B.DT; n++; }
  if (n && !(tutulan && taslak)) { cizCanli(); serit(); }
  if (sayac.kirli && z - kayitZ > 1000) { sayac.kirli = false; kayitZ = z; sakla.koy("rs-olay", { olaylar, enYakin, calisma }); if (sekme === "kayit") panelKayit(); }
  requestAnimationFrame(kare);
}
basla(); goz.observe($("harita")); requestAnimationFrame(z => { onceki = z; kare(z); });
}
