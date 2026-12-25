// node --test test/robotlar.test.mjs
import { test } from "node:test"; import assert from "node:assert/strict"; import { createRequire } from "node:module"; import { readFileSync, existsSync } from "node:fs";
const q = createRequire(import.meta.url), S = q("../kaynak/robotlar.js"), T = ["yasak_alan", "izinli_alan", "hiz_siniri", "insan_mesafesi", "saat", "eklem_siniri"];
const D = { yasak_alan: {}, izinli_alan: {}, hiz_siniri: { azami_hiz: 1 }, insan_mesafesi: {}, saat: {}, eklem_siniri: {} };
const dosya = (...l) => ({ kurallar: (l.length ? l : T.map(t => [t])).map(([tur, e], i) => ({ id: "k" + i, ad: "a" + i, tur, etkin: true, ...D[tur], ...e })) }), ids = Object.keys(S.M.markalar);
const SIRA = Object.keys(S.SINIF), al = (id, ...k) => S.bak(id, dosya(k))[0];

test("marka listesi çeviricininkiyle aynı, her marka açıklama listesinde", () => {
  const u = new URL("../../cevirici/robot_cevirici/markalar.json", import.meta.url); if (existsSync(u)) { const c = JSON.parse(readFileSync(u, "utf8")); assert.deepEqual(Object.keys(c.markalar), ids, "derle.mjs çalıştır"); for (const i of ids) for (const t of T) assert.equal(c.markalar[i][t], S.M.markalar[i][t], i + " " + t); }
  assert.deepEqual(ids.filter(i => !S.EK[i]), []); assert.equal(S.gruplar().flatMap(g => g[1]).length, ids.length);
});
test("hiçbir durum kaynaktakinden iyi gösterilmez; yok, elle, bilinmiyor aynen kalır", () => {
  for (const i of ids) for (const r of S.bak(i, dosya()).slice(0, 6)) { const h = S.M.markalar[i][r.tur], t = S.TABAN[h]; assert.ok(t, h); if (["yok", "elle", "bilinmiyor", "uygulanmaz"].includes(h)) assert.equal(r.s, t, i + r.tur); else assert.ok(SIRA.indexOf(r.s) <= SIRA.indexOf(t), i + r.tur); if (r.s === "zayif") assert.ok(r.neden, i + r.tur); }
});
test("çeviricilerin sonucu: saat ve kol hiçbirine gitmez, altı hedefin zayıfladığı yerler zayıf", () => {
  for (const i of ids) for (const r of S.bak(i, dosya())) if (r.tur === "saat" || r.tur === "eklem_siniri") assert.ok(!["alir", "zayif"].includes(r.s));
  for (const [i, t] of [["nav2", "yasak_alan"], ["nav2", "izinli_alan"], ["nav2", "insan_mesafesi"], ["rmf", "yasak_alan"], ["rmf", "hiz_siniri"], ["valetudo", "yasak_alan"], ["spot", "yasak_alan"], ["spot", "hiz_siniri"], ["temi", "yasak_alan"], ["temi", "hiz_siniri"]]) assert.equal(al(i, t).s, "zayif", i + t);
  assert.equal(al("nav2", "hiz_siniri").s, "alir"); assert.match(al("vda5050", "yasak_alan").neden, /destekliyorsa/);
});
test("telefon kuralı aranmadı: her robotta bilinmiyor", () => { for (const i of ["", ...ids]) assert.equal(S.bak(i, dosya(["sorumlu_baglantisi", { en_cok_sessizlik: 2 }]))[0].s, "bilinmiyor"); });
test("tanınmayan robotta her şey bilinmiyor", () => { for (const i of ["", null, undefined, "yokboyle", "__proto__", "constructor"]) assert.ok(S.bak(i, dosya()).every(r => r.s === "bilinmiyor"), String(i)); });
test("sığmayan değerler", () => {
  for (const [i, v, s] of [["agibot_x2", .5, "sigmaz"], ["agibot_x2", .8, "zayif"], ["temi", .2, "sigmaz"], ["temi", .3, "zayif"], ["bear", .1, "sigmaz"], ["bear", .5, "alir"], ["nav2", 0, "sigmaz"], ["unitree_g1", 0, "yok"]]) assert.equal(al(i, "hiz_siniri", { azami_hiz: v }).s, s, i + v);
  assert.equal(S.bak("temi", dosya(["izinli_alan"], ["izinli_alan"]))[0].s, "sigmaz"); assert.equal(S.bak("temi", dosya(["izinli_alan"], ["izinli_alan", { etkin: false }]))[0].s, "zayif");
});
test("hiçbir kural düşmez, kapalı olan sayılmaz, mekân kenarı hep var", () => { for (const i of ["", ...ids]) { const l = S.bak(i, dosya(["saat"], ["saat", { etkin: false }], ["yasak_alan"])); assert.deepEqual(l.map(r => r.id), ["k0", "k2", "_mekan"]); } });
test("sözler hiçbir kuralı çalışıyor diye göstermez", () => { const m = JSON.stringify([S.SINIF, S.EK]); assert.doesNotMatch(m, /çalışıyor|uygulanıyor|korunuyor|güvende|etkin\b/i); });
