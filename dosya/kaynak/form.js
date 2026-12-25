/* Form ekranı. Bütün denetim ve metin denetim.js ile belge.js'tedir. */
"use strict";
const S = DosyaSorular, D = DosyaDenetim, B = DosyaBelge, R = RobotSiniri, $ = i => document.getElementById(i), AD = "rs-guvenlik-dosyasi";
let kural = null, hamKural = "", cev = { surum: "0.1", cevaplar: {}, plan: {} }, arac = null, yarim = null, sonHtml = "";
const e = s => String(s).replace(/[&<>"']/g, x => `&#${x.charCodeAt(0)};`), tr = D.tr;
const sakla = () => { try { localStorage.setItem(AD, JSON.stringify({ hamKural, cev })); } catch { /* saklanamazsa da çalışır */ } };

/* ---- sorular ---- */
function formKur() {
  $("sorular").innerHTML = S.GRUPLAR.map(([ad, l]) => `<h2>${e(ad)}</h2>` + l.map(([k, soru, tur, ek, ipucu]) => {
    const v = cev.cevaplar[k], ip = `<small id="i-${k}">${e(ipucu ?? "")}</small><small class="uyar" id="u-${k}" role="alert"></small>`, d = `id="s-${k}" data-k="${k}" aria-describedby="i-${k} u-${k}"`;
    if (tur === "cok") return `<fieldset class="soru"><legend>${e(soru)}</legend>${Object.entries(ek).map(([a, t]) => `<label class="secim"><input type="checkbox" data-k="${k}" value="${a}" ${(v ?? []).includes(a) ? "checked" : ""}>${e(t)}</label>`).join("")}${ip}</fieldset>`;
    const g = tur === "sec" ? `<select ${d}><option value="">Bilmiyorum, boş kalsın</option>${Object.entries(ek).map(([a, t]) => `<option value="${a}" ${v === a ? "selected" : ""}>${e(t)}</option>`).join("")}</select>`
      : tur === "saat" ? `<input type="time" ${d} value="${v ?? ""}">`
      : tur === "sayi" ? `<span class="birim"><input ${d} inputmode="decimal" value="${v === undefined ? "" : String(v).replace(".", ",")}"><span>${ek[2]}</span></span>` : `<input type="text" maxlength="200" ${d} value="${e(v ?? "")}">`;
    return `<div class="soru"><label for="s-${k}">${e(soru)}</label>${g}${ip}</div>`;
  }).join("")).join("");
}
const sayiOku = t => { const m = /^\s*(\d{1,5})(?:[.,](\d{1,4}))?\s*$/.exec(t); return m ? Number(m[1] + "." + (m[2] ?? "0")) : NaN; };
$("sorular").addEventListener("submit", o => o.preventDefault());
$("sorular").addEventListener("input", o => {
  const a = o.target, k = a.dataset.k, s = S.TABLO[k]; if (!s) return;
  let v = a.value, uyar = "";
  if (s.tur === "cok") { v = [...document.querySelectorAll(`input[type=checkbox][data-k="${k}"]:checked`)].map(x => x.value); if (!v.length) v = undefined; }
  else if (!v.trim()) v = undefined;
  else if (s.tur === "sayi") { v = sayiOku(v); if (!(v >= s.ek[0] && v <= s.ek[1])) { uyar = `${tr(s.ek[0], 2)} ile ${s.ek[1]} ${s.ek[2]} arasında bir sayı yaz. Şu an boş sayılıyor.`; v = undefined; } }
  if (v === undefined) delete cev.cevaplar[k]; else cev.cevaplar[k] = v;
  if (s.tur !== "cok") a.classList.toggle("yanlis", !!uyar);
  $("u-" + k).textContent = uyar; yenile();
});

/* ---- plan işaretleri ---- */
const ARACLAR = [["cikis", "Çıkış"], ["bariyer", "Bariyer"], ["seyirci", "Seyirci"], ["gorevli", "Görevli"], ["yangin", "Yangın tüpü"], ["durdurma", "Acil durdurma"], ["sarj", "Şarj yeri"]];
const IPUCU = { cikis: "Önce genişliği yaz, sonra planda çıkışın olduğu kenara dokun.", bariyer: "Bariyerin köşelerine sırayla dokun, sonra Bariyeri bitir'e bas.", seyirci: "Seyircinin duracağı yere dokun.", gorevli: "Görevlinin duracağı yere dokun.", yangin: "Tüpün yerine dokun.", durdurma: "Sabit durdurma düğmesinin yerine dokun.", sarj: "Şarj yerine dokun." };
$("araclar").innerHTML = ARACLAR.map(([a, t]) => `<button type="button" data-a="${a}" aria-pressed="false">${t}</button>`).join("");
function aracSec(a) {
  if (yarim) bariyerBitir(); arac = arac === a ? null : a;
  for (const b of $("araclar").children) b.setAttribute("aria-pressed", b.dataset.a === arac);
  $("ipucu").textContent = arac ? IPUCU[arac] : "Bir işaret seç, sonra plana dokun."; $("enl").hidden = arac !== "cikis"; $("bitir").hidden = arac !== "bariyer"; $("harita").className = arac ? "ciz" : "";
}
$("araclar").addEventListener("click", o => { const b = o.target.closest("button"); if (b) aracSec(b.dataset.a); });
function bariyerBitir() { if (yarim && yarim.length >= 2) (cev.plan.bariyer ??= []).push(yarim); yarim = null; yenile(); }
$("bitir").onclick = bariyerBitir;
const yuv = (v, son) => { v = Math.min(son, Math.max(0, Math.round(v * 20) / 20)); return +(v < .16 ? 0 : son - v < .16 ? son : v).toFixed(2); };
function dokun(x, y) { // metre
  const m = kural.mekan; if (!arac || x < -.6 || y < -.6 || x > m.genislik + .6 || y > m.derinlik + .6) return;
  let p = [yuv(x, m.genislik), yuv(y, m.derinlik)];
  if (arac === "cikis") {
    const en = sayiOku($("en").value); if (!(en >= .1 && en <= 100)) { $("ipucu").textContent = "Önce çıkışın genişliğini metre olarak yaz."; $("en").focus(); return; }
    const l = [[p[1], [p[0], 0]], [m.derinlik - p[1], [p[0], m.derinlik]], [p[0], [0, p[1]]], [m.genislik - p[0], [m.genislik, p[1]]]].sort((a, b) => a[0] - b[0])[0][1];
    (cev.plan.cikis ??= []).push({ x: l[0], y: l[1], en });
  } else if (arac === "bariyer") { const s = yarim?.at(-1); if (!s || s[0] !== p[0] || s[1] !== p[1]) (yarim ??= []).push(p); }
  else (cev.plan[arac] ??= []).push(p);
  yenile();
}
$("harita").addEventListener("click", o => { const g = $("harita").firstElementChild, r = g?.getBoundingClientRect(), q = harita; if (!r || !q) return;
  const o2 = Math.min(r.width / q.tw, r.height / q.th), sx = r.left + (r.width - q.tw * o2) / 2, sy = r.top + (r.height - q.th * o2) / 2;
  dokun(((o.clientX - sx) / o2 - q.sl) / q.k, (q.h - ((o.clientY - sy) / o2 - q.us)) / q.k); });
$("isaretler").addEventListener("click", o => { const b = o.target.closest("button"); if (!b) return; const l = cev.plan[b.dataset.t]; l.splice(+b.dataset.i, 1); if (!l.length) delete cev.plan[b.dataset.t]; yenile(); });

/* ---- ekranı yenile ---- */
let harita = null;
function yenile() {
  if (!kural) return; sakla();
  const goster = yarim ? { ...cev, plan: { ...cev.plan, bariyer: [...(cev.plan.bariyer ?? []), yarim.length > 1 ? yarim : [yarim[0], [yarim[0][0] + .02, yarim[0][1]]]] } } : cev;
  harita = B.plan(kural, goster); $("harita").innerHTML = harita.svg;
  $("isaretler").innerHTML = Object.entries(cev.plan).flatMap(([t, l]) => l.map((p, i) => { const ad = t === "bariyer" ? "Bariyer" : S.ISARETLER[t], no = l.length > 1 ? " " + (i + 1) : ""; return `<button type="button" data-t="${t}" data-i="${i}" aria-label="${ad}${no} işaretini sil">${ad}${no}${t === "cikis" ? `, ${tr(p.en, 2)} m` : ""} ✕</button>`; })).join("");
  const s = D.denetle(kural, cev), a = d => s.bulgular.filter(b => b.derece === d), l = x => `<ol>${x.map(b => `<li>${e(b.metin)}</li>`).join("")}</ol>`, o = a("once"), k = a("bak");
  $("durum").innerHTML = `<h2>${o.length ? `${o.length} sorun çözülmeli` : "Planda ölçü sorunu bulunmadı"}</h2>${o.length ? `<div class="once">${l(o)}</div>` : "<p>Bu, güvenli demek değildir. Son sözü uzman söyler.</p>"}${k.length ? `<h3>Kontrol et</h3>${l(k)}` : ""}${s.bos.length ? `<h3>Boş kalan ${s.bos.length} bilgi</h3><p>${e(s.bos.join(", "))}. Boş kalanlar dosyada işaretli görünür.</p>` : ""}`;
}
function planAl(metin) {
  const { dosya, hatalar } = R.coz(metin); $("hata").hidden = !hatalar.length;
  if (hatalar.length) { $("hata").textContent = "Dosya açılamadı.\n" + hatalar.slice(0, 5).join("\n"); return false; }
  const yeni = kural && (kural.mekan.genislik !== dosya.mekan.genislik || kural.mekan.derinlik !== dosya.mekan.derinlik);
  kural = dosya; hamKural = metin; if (yeni) cev.plan = {}; yarim = null; goster(); return true;
}
function goster() { $("pdurum").textContent = `${kural.mekan.ad}: ${tr(kural.mekan.genislik, 2)} × ${tr(kural.mekan.derinlik, 2)} m, ${kural.kurallar.filter(k => k.etkin).length} açık sınır.`; $("sorular").hidden = $("sag").hidden = false; document.querySelector("main").className = "acik"; formKur(); arac = null; aracSec(null); yenile(); }
const dosyaOku = (i, f) => $(i).addEventListener("change", async o => { const d = o.target.files[0]; o.target.value = ""; if (d) f(await d.text()); });
dosyaOku("fkural", m => { if (cev.ornek) cev = { surum: "0.1", cevaplar: {}, plan: {} }; planAl(m); });
dosyaOku("fcevap", m => { let d; try { d = JSON.parse(m); } catch { d = null; } const h = S.cevapDogrula(d); $("hata").hidden = !h.length; if (h.length) { $("hata").textContent = "Cevaplar açılamadı.\n" + h.slice(0, 5).join("\n"); $("hata").scrollIntoView?.({ block: "center" }); return; } cev = { surum: "0.1", ...(d.ornek ? { ornek: true } : {}), cevaplar: d.cevaplar ?? {}, plan: d.plan ?? {} }; yarim = null; goster(); });
$("ornek").onclick = () => { if (!ORNEK) return; if (Object.keys(cev.cevaplar).length && !cev.ornek) { $("hata").hidden = false; $("hata").textContent = "Yazdıkların silinmesin diye örnek açılmadı. Önce cevaplarını kaydet, sonra Baştan başla'ya bas."; return; } cev = structuredClone(ORNEK.cevap); kural = null; planAl(JSON.stringify(ORNEK.kural)); };
let silOnay = 0;
$("temizle").onclick = o => { if (Date.now() - silOnay > 4000) { silOnay = Date.now(); o.target.textContent = "Silmek için bir daha bas"; setTimeout(() => { o.target.textContent = "Baştan başla"; }, 4000); return; } silOnay = 0; try { localStorage.removeItem(AD); } catch { /* yok */ } location.reload(); };

/* ---- taslak ---- */
const indir = (ad, tur, m) => { const a = document.createElement("a"), u = URL.createObjectURL(new Blob([m], { type: tur })); a.href = u; a.download = ad; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 5000); };
$("ac").onclick = async () => { if (yarim) bariyerBitir();
  const yazi = document.querySelector("style").textContent.match(/@font-face\{[^}]*\}/g)?.join("\n") ?? "";
  sonHtml = B.belge(kural, cev, { stil: yazi + BELGE_STIL, ozet: R.sha256(hamKural) }).html; $("cerceve").srcdoc = sonHtml; $("onizle").showModal(); };
$("yazdir").onclick = () => { const w = $("cerceve").contentWindow; w.focus(); w.print(); };
$("indir").onclick = () => indir("guvenlik-dosyasi-taslak.html", "text/html", sonHtml);
$("kapat").onclick = () => $("onizle").close();
$("ckaydet").onclick = () => indir("cevaplar.json", "application/json", JSON.stringify(cev, null, 1));
try { const d = JSON.parse(localStorage.getItem(AD)); if (d && !S.cevapDogrula(d.cev).length) { cev = { cevaplar: {}, plan: {}, ...d.cev }; planAl(d.hamKural); } } catch { /* ilk açılış */ }
