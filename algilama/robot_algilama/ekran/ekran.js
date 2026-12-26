"use strict";
const $ = i => document.getElementById(i), tr = (v, n = 1) => v.toFixed(n).replace(".", ","), say = s => { const v = parseFloat(String(s).replace(",", ".")); return String(s).trim() && Number.isFinite(v) ? v : NaN; };
const ADLAR = ["Sol yakın", "Sağ yakın", "Sağ uzak", "Sol uzak"], RENK = { insan: "#ffd21f", gizli: "#ff8a3d", bilinmeyen: "#c79bff", dur: "#e5484d" };
let D = null, pikseller = [null, null, null, null], secili = 0, mod = null, resim = null, ilk = true, tut = null, bekleyen = false;

async function iste(yol, govde) {
  let c; try { c = await fetch(yol, { method: "POST", headers: { "Content-Type": "application/json", "X-Robot-Siniri": "1" }, body: JSON.stringify(govde || {}) }); }
  catch { throw new Error("Program kapanmış görünüyor. Yeniden başlatın"); }
  const j = await c.json(); if (!c.ok) throw new Error(j.hata); return j;
}
function sonuc(id, metin, sinif = "") { const e = $(id); e.textContent = metin; e.className = "sonuc " + sinif; }

// ---- dört nokta tablosu
ADLAR.forEach((ad, i) => {
  const s = $("noktalar").insertRow(); s.insertCell().textContent = ad;
  for (const e of "xy") { const g = document.createElement("input"); g.id = "n" + e + i; g.inputMode = "decimal"; g.setAttribute("aria-label", `${ad}, ${e} (m)`); g.oninput = denetle; s.insertCell().append(g); }
  const b = document.createElement("button"); b.id = "ng" + i; b.onclick = () => { mod = "nokta"; secili = i; tablo(); $("kam").focus(); }; s.insertCell().append(b);
});
function tablo() {
  ADLAR.forEach((_, i) => { const b = $("ng" + i); b.textContent = pikseller[i] ? "Değiştir" : "Göster"; b.setAttribute("aria-pressed", mod === "nokta" && secili === i); });
  $("ipucu").textContent = mod === "nokta" ? `"${ADLAR[secili]}" işaretine tıkla` : mod === "kontrol" ? "Kontrol noktasına tıkla" : "";
  $("kontrol").setAttribute("aria-pressed", mod === "kontrol"); denetle();
}
function metreler() { return ADLAR.map((_, i) => [say($("nx" + i).value), say($("ny" + i).value)]); }
function denetle() { $("kaydet").disabled = pikseller.some(p => !p) || metreler().flat().some(Number.isNaN) || Number.isNaN(say($("mg").value)) || Number.isNaN(say($("md").value)); }
function doldur() {   // sunucudaki kurulum ya da örnek ölçüler
  const m = D.mekan, k = D.kurulum || D.onay; $("mg").value = tr(m.genislik, 1); $("md").value = tr(m.derinlik, 1); $("mg").disabled = $("md").disabled = D.mekan_kilitli;
  const g = m.genislik, d = m.derinlik, o = k ? k.metreler : [[.25 * g, .25 * d], [.75 * g, .25 * d], [.75 * g, .75 * d], [.25 * g, .75 * d]];
  ADLAR.forEach((_, i) => { $("nx" + i).value = tr(o[i][0], 2); $("ny" + i).value = tr(o[i][1], 2); }); if (k) pikseller = k.pikseller.slice(0, 4);
  document.querySelectorAll("#duvarlar input").forEach(e => { e.checked = D.duvar.includes(e.value); });
  if (!k) { mod = "nokta"; secili = 0; } tablo();
}
$("kaydet").onclick = async () => {
  try { const c = await iste("/kur", { pikseller, metreler: metreler(), mekan: [say($("mg").value), say($("md").value)], duvar: [...document.querySelectorAll("#duvarlar input:checked")].map(e => e.value) }); mod = null; D.kurulum = true; $("devami").classList.remove("kapali"); $("devami").inert = false; tablo(); sonuc("kurson", ["Kaydedildi.", ...c.uyari].join(" "), c.uyari.length ? "" : "iyi"); }
  catch (h) { sonuc("kurson", h.message, "kotu"); }
};
$("onayla").onclick = async () => { try { await iste("/onayla"); } catch (h) { sonuc("onayson", h.message, "kotu"); } };
$("kontrol").onclick = () => {
  if (Number.isNaN(say($("kx").value)) || Number.isNaN(say($("ky").value))) return sonuc("konson", "Önce noktanın x ve y ölçüsünü yaz", "kotu");
  mod = "kontrol"; tablo(); $("kam").focus();
};
$("bos").onclick = async () => {
  $("bos").disabled = true;
  for (let i = 8; i; i--) { sonuc("bosson", `${i} saniye sonra bakacağım`); await new Promise(r => setTimeout(r, 1000)); }
  sonuc("bosson", "Bakıyorum");
  try { await iste("/bos-oda"); sonuc("bosson", "Boş oda alındı", "iyi"); } catch (h) { sonuc("bosson", h.message, "kotu"); }
  $("bos").disabled = false;
};
$("gec").onclick = async () => {
  const f = $("flas"), bek = ms => new Promise(r => setTimeout(r, ms)), kare = () => new Promise(r => requestAnimationFrame(r));
  try {
    await iste("/gecikme", { olay: "basla" }); f.hidden = false;
    for (let i = 0; i < 6; i++) { f.className = ""; await bek(700); f.className = "beyaz"; await kare(); await iste("/gecikme", { olay: "beyaz" }); await bek(700); }
    f.hidden = true; const c = await iste("/gecikme", { olay: "bitir" });
    sonuc("gecson", `Ortanca ${tr(c.ortanca, 2)} s, en çok ${tr(c.en_cok, 2)} s. En uzunu kullanılıyor.`, "iyi");
  } catch (h) { sonuc("gecson", h.message, "kotu"); } finally { f.hidden = true; }
};

// ---- kamera
const kam = $("kam"), har = $("har");
function tuval(c, oran) { const r = c.getBoundingClientRect(), d = devicePixelRatio || 1, w = Math.round(r.width * d), h = Math.round((oran ? r.width / oran : r.height) * d); if (c.width !== w || c.height !== h) { c.width = w; c.height = h; if (oran) c.style.height = r.width / oran + "px"; } return [c.getContext("2d"), w / d, h / d, d]; }
const kamYer = e => { const r = kam.getBoundingClientRect(); return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]; };
let imlec = null;
kam.onpointermove = e => { imlec = mod ? kamYer(e) : null; kam.style.cursor = mod ? "none" : "default"; cizKamera(); };
kam.onpointerleave = () => { imlec = null; };
kam.onclick = e => noktaKoy(kamYer(e));
kam.onkeydown = e => {
  if (!mod) return; if (e.key === "Escape") { mod = null; imlec = null; return tablo(); }
  const y = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key], a = e.shiftKey ? .02 : .002;
  if (y) { imlec = imlec || [.5, .5]; imlec = imlec.map((v, i) => Math.min(1, Math.max(0, v + y[i] * a))); e.preventDefault(); cizKamera(); }
  if (e.key === "Enter" && imlec) { e.preventDefault(); noktaKoy(imlec); }
};
async function noktaKoy(p) {
  if (mod === "nokta") { pikseller[secili] = p; const s = pikseller.findIndex(q => !q); if (s < 0) { mod = null; imlec = null; } else secili = s; tablo(); }
  else if (mod === "kontrol") {
    mod = null; imlec = null; tablo();
    try { const h = (await iste("/kontrol", { piksel: p, metre: [say($("kx").value), say($("ky").value)] })).hata; sonuc("konson", h === null ? "Bu nokta zeminde değil" : `Hata ${tr(h, 2)} m. ${h <= .2 ? "Uygun." : "Fazla, ölçüleri ve noktaları denetle."}`, h !== null && h <= .2 ? "iyi" : "kotu"); }
    catch (h) { sonuc("konson", h.message, "kotu"); }
  }
}
function cizKamera() {
  if (!D) return; const [g, w, h, d] = tuval(kam, D.kamera.w > 1 ? D.kamera.w / D.kamera.h : 16 / 9); g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, w, h);
  if (resim && !D.kamera.neden) g.drawImage(resim, 0, 0, w, h);
  else { g.fillStyle = "#fff"; g.font = "500 18px Barlow"; g.textAlign = "center"; g.fillText(D.kamera.neden || "Görüntü bekleniyor", w / 2, h / 2); g.font = "500 15px Barlow"; if (D.kamera.neden) ["Kamerayı tak, Zoom ve Teams'i kapat, Windows'ta Ayarlar > Gizlilik > Kamera iznini aç.", "Birden çok kamera varsa: baslat.bat --kamera 1"].forEach((s, i) => g.fillText(s, w / 2, h / 2 + 30 + 22 * i)); $("ipucu").hidden = true; return; }
  $("ipucu").hidden = false;
  for (const { k, ayak, tur } of D.kutular) { g.strokeStyle = tur === "bilinmeyen" ? RENK.bilinmeyen : ayak ? RENK.insan : RENK.gizli; g.lineWidth = 3; g.setLineDash(ayak ? [] : [8, 5]); g.strokeRect(k[0] * w, k[1] * h, (k[2] - k[0]) * w, (k[3] - k[1]) * h); }
  g.setLineDash([]); const n = pikseller.filter(Boolean);
  if (n.length === 4) { g.beginPath(); pikseller.forEach(p => g.lineTo(p[0] * w, p[1] * h)); g.closePath(); g.strokeStyle = "#fffc"; g.lineWidth = 1.5; g.stroke(); }
  g.font = "700 14px Barlow"; g.textAlign = "left";
  pikseller.forEach((p, i) => { if (!p) return; g.beginPath(); g.arc(p[0] * w, p[1] * h, 5, 0, 7); g.fillStyle = "#1553c7"; g.fill(); g.strokeStyle = "#fff"; g.lineWidth = 2; g.stroke(); const sag = p[0] > .85; g.textAlign = sag ? "right" : "left"; const tx = p[0] * w + (sag ? -9 : 9), ty = Math.max(16, p[1] * h - 8); g.lineWidth = 4; g.strokeStyle = "#17181a"; g.strokeText(ADLAR[i], tx, ty); g.fillStyle = "#fff"; g.fillText(ADLAR[i], tx, ty); });
  if (mod && imlec) {   // büyüteç
    const [x, y] = [imlec[0] * w, imlec[1] * h], r = 62, mx = x > w / 2 ? r + 12 : w - r - 12, my = h - r - 12, b = 4;
    g.save(); g.beginPath(); g.arc(mx, my, r, 0, 7); g.clip(); g.drawImage(resim, mx - x * b, my - y * b, w * b, h * b); g.restore();
    g.strokeStyle = "#fff"; g.lineWidth = 3; g.beginPath(); g.arc(mx, my, r, 0, 7); g.stroke();
    for (const [a, c] of [[x, y], [mx, my]]) { g.beginPath(); g.moveTo(a - 12, c); g.lineTo(a - 3, c); g.moveTo(a + 3, c); g.lineTo(a + 12, c); g.moveTo(a, c - 12); g.lineTo(a, c - 3); g.moveTo(a, c + 3); g.lineTo(a, c + 12); g.strokeStyle = "#000"; g.lineWidth = 4; g.stroke(); g.strokeStyle = "#ffd21f"; g.lineWidth = 2; g.stroke(); }
  }
}

// ---- harita
let H = null;
function cizHarita() {
  if (!D) return; const [g, w, h, d] = tuval(har), m = D.mekan, o = Math.min((w - 40) / m.genislik, (h - 40) / m.derinlik), X = x => w / 2 + (x - m.genislik / 2) * o, Y = y => h / 2 - (y - m.derinlik / 2) * o; H = { X, Y, o, m };
  g.setTransform(d, 0, 0, d, 0, 0); g.fillStyle = "#101113"; g.fillRect(0, 0, w, h); g.fillStyle = "#33363b"; g.fillRect(X(0), Y(m.derinlik), m.genislik * o, m.derinlik * o);
  if (D.gorunen.length) { const q = D.gorunen.length, n = D.gorunen[0].length, a = m.genislik / n * o, b = m.derinlik / q * o; g.fillStyle = "#f1f0ec"; D.gorunen.forEach((s, j) => { for (let i = 0; i < n; i++) if (s[i] === "1") g.fillRect(X(0) + i * a, Y(0) - (j + 1) * b, a + .6, b + .6); }); }
  g.strokeStyle = "#8886"; g.lineWidth = 1; g.beginPath(); for (let i = 0; i <= m.genislik; i++) { g.moveTo(X(i), Y(0)); g.lineTo(X(i), Y(m.derinlik)); } for (let i = 0; i <= m.derinlik; i++) { g.moveTo(X(0), Y(i)); g.lineTo(X(m.genislik), Y(i)); } g.stroke();
  for (const k of D.kurallar) if (k.cokgen) { g.beginPath(); k.cokgen.forEach(p => g.lineTo(X(p[0]), Y(p[1]))); g.closePath(); g.strokeStyle = k.tur === "yasak_alan" ? "#d3202b" : "#1553c7"; g.lineWidth = 2.5; g.stroke(); if (k.tur === "yasak_alan") { g.fillStyle = "#d3202b33"; g.fill(); } }
  const r = D.robot, dr = (R, s, ds) => { g.beginPath(); g.arc(X(r.x), Y(r.y), R * o, 0, 7); g.strokeStyle = s; g.lineWidth = 2; g.setLineDash(ds || []); g.stroke(); g.setLineDash([]); };
  for (const k of D.kurallar) if (k.tur === "insan_mesafesi") { dr(.4 + k.dur, "#d3202b"); dr(.4 + k.yavasla, "#777", [4, 5]); }
  for (const i of D.insanlar) {
    const c = i.tur === "bilinmeyen" ? "#7a3fd1" : i.yer.length > 1 ? "#c55a00" : "#17181a"; g.globalAlpha = i.tutulan ? .45 : 1;
    for (const [x, y, p] of i.yer) { g.beginPath(); g.arc(X(x), Y(y), (.25 + p) * o, 0, 7); g.fillStyle = c + "22"; g.fill(); }
    for (const [x, y] of i.yer) { g.beginPath(); g.arc(X(x), Y(y), i.yer.length > 1 ? 4 : 8, 0, 7); g.fillStyle = c; g.fill(); g.strokeStyle = "#fff"; g.lineWidth = 1.5; g.stroke(); } g.globalAlpha = 1;
  }
  g.beginPath(); g.arc(X(r.x), Y(r.y), .4 * o, 0, 7); g.fillStyle = "#ffd21f"; g.fill(); g.strokeStyle = "#17181a"; g.lineWidth = 2.5; g.stroke();
  const ux = X(r.x + .75 * Math.cos(r.yon)), uy = Y(r.y + .75 * Math.sin(r.yon)); g.beginPath(); g.moveTo(X(r.x), Y(r.y)); g.lineTo(ux, uy); g.stroke(); g.beginPath(); g.arc(ux, uy, 8, 0, 7); g.fillStyle = "#17181a"; g.fill(); g.strokeStyle = "#ffd21f"; g.stroke();
}
const harYer = e => { const r = har.getBoundingClientRect(); return [(e.clientX - r.left - H.X(0)) / H.o, (H.Y(0) - (e.clientY - r.top)) / H.o]; };
async function robotGonder() { if (bekleyen) return; bekleyen = true; try { await iste("/robot", D.robot); } catch { } bekleyen = false; }
har.onpointerdown = e => { if (!D || !H) return; const [x, y] = harYer(e), r = D.robot, uc = Math.hypot(x - r.x - .75 * Math.cos(r.yon), y - r.y - .75 * Math.sin(r.yon)); tut = uc < .3 ? "yon" : Math.hypot(x - r.x, y - r.y) < .6 ? "yer" : null; if (tut) har.setPointerCapture(e.pointerId); };
har.onpointermove = e => { if (!tut) return; const [x, y] = harYer(e), r = D.robot; if (tut === "yon") r.yon = Math.atan2(y - r.y, x - r.x); else { r.x = Math.min(H.m.genislik, Math.max(0, x)); r.y = Math.min(H.m.derinlik, Math.max(0, y)); } cizHarita(); robotGonder(); };
har.onpointerup = har.onpointercancel = async () => { if (!tut) return; while (bekleyen) await new Promise(r => setTimeout(r, 20)); await robotGonder(); tut = null; };
har.onkeydown = e => { const y = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[e.key]; if (!y || !D) return; e.preventDefault(); D.robot.x += y[0] * .1; D.robot.y += y[1] * .1; robotGonder(); cizHarita(); };

// ---- döngü
const KARAR = { gecir: "Geçebilir", yavaslat: "Yavaşlar", dur: "Durur" };
async function dongu() {
  try {
    const y = await (await fetch("/durum.json")).json(); if (tut) y.robot = D.robot; D = y; if (ilk) { ilk = false; doldur(); }
    if (!D.kamera.neden) { const c = await fetch("/kare.jpg"); if (c.ok) { const b = await createImageBitmap(await c.blob()); resim?.close?.(); resim = b; } }
    const k = D.karar; $("serit").dataset.k = k ? k.karar : ""; $("skarar").textContent = k ? `Deneme robotu: ${KARAR[k.karar]}` : "Hazırlanıyor"; $("sneden").textContent = D.uyari || (k ? k.neden : "");
    const n = D.insanlar.length; $("kbilgi").textContent = (D.alg.gercek ? "" : "VEKİL ALGILAYICI, gerçek değil. ") + (D.biliniyor ? (n ? `${n} insan veya cisim` : "Görünen yerde kimse yok") : `İnsanların yeri bilinmiyor: ${D.neden}`) + (D.atlanan ? ` (${D.atlanan} kural bu ekranda denenmiyor: saat, telefon, eklem)` : "") + `. Algılama ${tr(D.alg.sure * 1000, 0)} ms, ${D.alg.nerede}. Kamera gecikmesi ${tr(D.kamera.gecikme, 2)} s. Boş oda ${D.bos_oda ? "biliniyor" : "gösterilmedi"}.` + (D.alg.uyari ? ` ${D.alg.uyari}.` : "");
    $("onayk").hidden = !D.onay; $("devami").classList.toggle("kapali", !D.kurulum); $("devami").inert = !D.kurulum; cizKamera(); cizHarita();
  } catch { $("serit").dataset.k = "dur"; $("skarar").textContent = "Bağlantı yok"; $("sneden").textContent = "Program kapanmış görünüyor. Siyah pencereyi yeniden açın."; }
  setTimeout(dongu, document.hidden ? 1000 : 90);
}
dongu(); addEventListener("resize", () => { cizKamera(); cizHarita(); });
