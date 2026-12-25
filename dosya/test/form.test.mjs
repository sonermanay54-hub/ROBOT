// Form sayfasını jsdom'da dener:  JSDOM=/yol/node_modules/ node test/form.test.mjs   (gerçek tarayıcı değildir: görünüm ve yazdırma denenmez)
import { createRequire } from "node:module"; import { readFileSync as oku } from "node:fs"; import assert from "node:assert/strict";
const { JSDOM, VirtualConsole } = createRequire(process.env.JSDOM)("jsdom"), html = oku(new URL("../guvenlik-dosyasi.html", import.meta.url), "utf8"), ornek = oku(new URL("../ornek/kurallar.json", import.meta.url), "utf8");
const bekle = n => new Promise(r => setTimeout(r, n));
async function ac() { const hata = [], vc = new VirtualConsole(); vc.on("jsdomError", e => { if (!/Not implemented/.test(e.message)) hata.push(e.message); });
  const d = new JSDOM(html, { runScripts: "dangerously", url: "https://ornek.test/", virtualConsole: vc, pretendToBeVisual: true, beforeParse(w) { w.structuredClone = structuredClone; w.TextEncoder = TextEncoder; w.HTMLDialogElement.prototype.showModal = function () { this.open = true; }; w.HTMLDialogElement.prototype.close = function () { this.open = false; };
    w.Element.prototype.getBoundingClientRect = function () { const v = this.getAttribute?.("viewBox")?.split(" ").map(Number); return v ? { left: 0, top: 0, width: v[2] * 4, height: v[3] * 4 } : { left: 0, top: 0, width: 0, height: 0 }; }; } });
  const w = d.window, $ = i => w.document.getElementById(i), dosya = async (i, m) => { Object.defineProperty($(i), "files", { configurable: true, value: [{ text: async () => m }] }); $(i).dispatchEvent(new w.Event("change")); await bekle(20); };
  const yaz = (k, v) => { const a = $("s-" + k); a.value = v; a.dispatchEvent(new w.Event("input", { bubbles: true })); }, kayit = () => JSON.parse(w.localStorage.getItem("rs-guvenlik-dosyasi")).cev;
  const dokun = (x, y) => { const s = $("harita").firstElementChild, [ox, oy, , th] = s.getAttribute("viewBox").split(" ").map(Number), h = th + oy - 20 + 0, k = w.eval("harita.k"), H = w.eval("harita.h"); $("harita").dispatchEvent(new w.MouseEvent("click", { bubbles: true, clientX: (x * k - ox) * 4, clientY: (H - y * k - oy) * 4 })); };
  return { w, $, dosya, yaz, kayit, dokun, hata, arac: a => w.document.querySelector(`[data-a=${a}]`).click() }; }

const s = await ac(); assert.ok(s.$("sorular").hidden && s.$("sag").hidden);
await s.dosya("fkural", "{bozuk"); assert.match(s.$("hata").textContent, /açılamadı/); assert.ok(s.$("sag").hidden);
await s.dosya("fkural", ornek); assert.ok(!s.$("sag").hidden && s.$("hata").hidden); assert.deepEqual(s.kayit().cevaplar, {});
s.yaz("boy", "1,27"); assert.equal(s.kayit().cevaplar.boy, 1.27); s.yaz("boy", "abc"); assert.equal(s.kayit().cevaplar.boy, undefined); assert.match(s.$("u-boy").textContent, /boş sayılıyor/); s.yaz("boy", "1.3"); assert.equal(s.$("u-boy").textContent, "");
s.yaz("ce", "yok"); assert.match(s.$("durum").textContent, /uygunluk beyanı yok/); s.yaz("ce", ""); assert.ok(!("ce" in s.kayit().cevaplar));
const ku = s.w.document.querySelector("input[value=dans]"); ku.checked = true; ku.dispatchEvent(new s.w.Event("input", { bubbles: true })); assert.deepEqual(s.kayit().cevaplar.hareket, ["dans"]);
s.arac("cikis"); s.dokun(0.1, 2); assert.equal(s.kayit().plan.cikis, undefined); s.$("en").value = "1,6"; s.dokun(0.1, 2); assert.deepEqual(s.kayit().plan.cikis, [{ x: 0, y: 2, en: 1.6 }]);
s.arac("bariyer"); s.dokun(2.6, 5.9); s.dokun(2.6, 2.4); s.dokun(7.95, 2.4); s.arac("gorevli"); assert.deepEqual(s.kayit().plan.bariyer, [[[2.6, 6], [2.6, 2.4], [8, 2.4]]]);
s.dokun(2, 3.4); assert.deepEqual(s.kayit().plan.gorevli, [[2, 3.4]]); s.w.document.querySelector("#isaretler [data-t=gorevli]").click(); assert.equal(s.kayit().plan.gorevli, undefined);
s.$("ac").click(); await bekle(20); assert.ok(s.$("onizle").open); const t = s.$("cerceve").srcdoc || s.$("cerceve").getAttribute("srcdoc"); assert.ok(t.includes("TASLAK") && t.includes("@font-face")); assert.ok(t.includes("1,30 m")); assert.ok(!t.includes("<script"));
s.$("ornek").click(); assert.match(s.$("hata").textContent, /silinmesin/); assert.equal(s.kayit().cevaplar.boy, 1.3);
await s.dosya("fcevap", '{"surum":"0.1","cevaplar":{"boy":99}}'); assert.match(s.$("hata").textContent, /Boy/); assert.equal(s.kayit().cevaplar.boy, 1.3);
const o = await ac(); o.$("ornek").click(); assert.equal(o.kayit().ornek, true); assert.match(o.$("durum").textContent, /1 sorun/); await o.dosya("fkural", ornek); assert.equal(o.kayit().ornek, undefined); assert.deepEqual(o.kayit().cevaplar, {});
assert.deepEqual([...s.hata, ...o.hata], []); for (const l of s.w.document.querySelectorAll("#sorular input:not([type=checkbox]),#sorular select")) assert.ok(s.w.document.querySelector(`label[for="${l.id}"]`), l.id);
console.log("form tamam"); process.exit(0);
