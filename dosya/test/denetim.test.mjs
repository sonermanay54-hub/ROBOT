// node --test test/denetim.test.mjs
import test from "node:test"; import assert from "node:assert/strict"; import { createRequire } from "node:module"; import { readFileSync as oku } from "node:fs";
const r = createRequire(import.meta.url), D = r("../kaynak/denetim.js"), B = r("../kaynak/belge.js"), S = r("../kaynak/sorular.js"), R = r("../../uygulama/kaynak/karar.js");
const al = a => JSON.parse(oku(new URL("../ornek/" + a, import.meta.url), "utf8")), kopya = structuredClone;
const kural = (kurallar, g = 8, d = 6) => { const o = { surum: "0.1", mekan: { ad: "Deneme", genislik: g, derinlik: d }, kurallar: kurallar.map((k, i) => ({ id: "k" + i, ad: "K" + i, etkin: true, ...k })) }; assert.deepEqual(R.dogrula(o), []); return o; };
const kutu = (a, b, c, d) => [[a, b], [c, b], [c, d], [a, d]], izin = (...a) => ({ tur: "izinli_alan", cokgen: kutu(...a) }), yasak = (...a) => ({ tur: "yasak_alan", cokgen: kutu(...a) });
const cev = (cevaplar = {}, plan = {}) => { const c = { surum: "0.1", cevaplar, plan }; assert.deepEqual(S.cevapDogrula(c), []); return c; };
const kodlar = (k, c) => D.denetle(k, c).bulgular.map(b => b.kod), var_ = (k, c, ...l) => { const v = kodlar(k, c); for (const x of l) assert.ok(v.includes(x), x + " yok: " + v); }, yok = (k, c, ...l) => { const v = kodlar(k, c); for (const x of l) assert.ok(!v.includes(x), x + " olmamalı"); };
const cikis = (x, y, en = 1.6) => [{ x, y, en }];

test("sınır yok", () => var_(kural([]), cev(), "kural_yok", "cikis_yok"));
test("bütün sınırlar kapalı", () => { const k = kural([{ ...izin(1, 1, 3, 3), etkin: false }]); var_(k, cev(), "kural_yok", "kapali"); assert.match(B.belge(k, cev()).html, /Açık olan sınır yok/); });
test("izinli alan yoksa bütün stant robotun", () => var_(kural([{ tur: "hiz_siniri", azami_hiz: .5 }]), cev({}, { cikis: cikis(0, 3) }), "izinli_yok", "cikis_kapali"));
test("yasak, izinliyi yutuyor", () => { const k = kural([izin(1, 1, 3, 3), yasak(0, 0, 8, 6)]); var_(k, cev({ koridor: ["alt"] }), "robot_alani_bos"); yok(k, cev(), "cakisma"); });
test("yasak ile izinli kısmen çakışıyor", () => { var_(kural([izin(1, 1, 5, 5), yasak(4, 4, 8, 6)]), cev(), "cakisma"); yok(kural([izin(1, 1, 3, 3), yasak(4, 4, 8, 6)]), cev(), "cakisma"); });
test("çıkış robotun alanında", () => { var_(kural([izin(0, 1, 5, 5)]), cev({}, { cikis: cikis(0, 3) }), "cikis_kapali"); yok(kural([izin(2, 1, 5, 5)]), cev({}, { cikis: cikis(0, 3) }), "cikis_kapali"); });
test("seyirci robotun arkasında kalıyor", () => { const k = kural([izin(3, 0, 5, 6)]); // robot standı ikiye bölüyor
  var_(k, cev({}, { cikis: cikis(0, 3), seyirci: [[7, 3]] }), "yol_yok"); yok(k, cev({}, { cikis: cikis(0, 3), seyirci: [[1, 3]] }), "yol_yok"); var_(k, cev({}, { cikis: cikis(0, 3) }), "cep"); });
test("en dar geçiş ölçüsü", () => { const k = kural([izin(3, 1.2, 5, 6)]), y = D.denetle(k, cev({ koridor: ["sol", "sag"] }, { cikis: cikis(0, 3), seyirci: [[7, 3]] })).olcu.yollar[0]; assert.ok(Math.abs(y.en - 1.2) <= .21, "ölçülen " + y.en); });
test("bariyer: kapalı, açık, içeride, yakın", () => {
  const k = kural([izin(3, 3, 7, 5.5)]), c = b => cev({ koridor: ["alt", "sol"], bariyer_tur: "sabit", kol: .68, bacak: .85 }, { bariyer: b, cikis: cikis(0, 1) });
  yok(k, c([[[2, 6], [2, 2], [8, 2]]]), "bariyer_acik", "bariyer_icinde", "bariyer_yakin");
  var_(k, c([[[2, 5.6], [2, 2], [8, 2]]]), "bariyer_acik"); // üstte 40 cm boşluk
  var_(k, c([[[2, 2], [8, 2]]]), "bariyer_acik"); var_(k, c([[[2, 6], [2, 4], [8, 4]]]), "bariyer_icinde");
  var_(k, c([[[2.8, 6], [2.8, 2], [8, 2]]]), "bariyer_yakin");
  assert.ok(Math.abs(D.denetle(k, c([[[2.8, 6], [2.8, 2], [8, 2]]])).olcu.bariyerUzak - .2) < .01); });
test("eğik bariyer sızdırmıyor", () => yok(kural([izin(5, 4, 7.5, 5.8)]), cev({ koridor: ["alt", "sol"], bariyer_tur: "sabit" }, { bariyer: [[[2.03, 6], [8, 1.37]]] }), "bariyer_acik"));
test("bariyer çelişkileri", () => { const k = kural([izin(3, 3, 7, 5)]); var_(k, cev({ bariyer_tur: "yok" }, { bariyer: [[[1, 1], [2, 2]]] }), "bariyer_celiski", "bariyer_yok"); var_(k, cev({ bariyer_tur: "sabit" }), "bariyer_cizilmemis"); var_(k, cev({ bariyer_tur: "serit" }), "serit"); });
test("koridora taşma", () => { const k = kural([izin(1, .2, 5, 5)]); var_(k, cev({ koridor: ["alt"], bacak: .85 }), "koridora_tasma"); yok(k, cev({ koridor: ["ust"], bacak: .85 }), "koridora_tasma"); var_(kural([izin(1, 0, 5, 5)]), cev({ koridor: ["alt"] }), "koridora_bitisik"); });
test("durma mesafesi koldan kısa", () => { const m = d => kural([izin(1, 1, 5, 5), { tur: "insan_mesafesi", yavasla: 2, dur: d }]); var_(m(.3), cev({ bacak: .85 }), "dur_kisa"); yok(m(.5), cev({ bacak: .85 }), "dur_kisa"); });
test("saatler", () => { const k = kural([izin(1, 1, 5, 5), { tur: "saat", baslangic: "22:00", bitis: "08:00" }]); var_(k, cev({ gosteri_bas: "10:00", gosteri_bit: "23:00" }), "saat_cakisma"); yok(k, cev({ gosteri_bas: "10:00", gosteri_bit: "22:00" }), "saat_cakisma"); var_(k, cev({ gosteri_bas: "18:00", gosteri_bit: "10:00" }), "saat_ters"); });
test("çocuk, dans, temas, görevli, durdurma", () => { const k = kural([izin(1, 1, 5, 5), { tur: "insan_mesafesi", yavasla: 2, dur: 1 }]);
  var_(k, cev({ cocuk: "evet", bariyer_tur: "serit", hareket: ["dans"], temas: "evet", gorevli_sayi: 0, gorevli_egitim: "yok", durdur_var: "yok", kontrol: "uzak", ce: "yok" }), "cocuk", "dans", "temas", "gorevli_yok", "egitim_yok", "durdurma_yok", "uzaktan", "ce_yok");
  yok(k, cev({ cocuk: "hayir" }), "cocuk"); });
test("inceleyenin bulduğu boşluklar", () => { // b örneği: AVM'de dans, çocuk, şerit
  const k = kural([izin(.5, 0, 4, 3.5), izin(3.5, 2, 5, 4), yasak(3, 3, 5, 4)], 5, 4), c = cev({ boy: 1.3, bacak: .85, hareket: ["dans", "kol"], kontrol: "uzak", durdur_var: "kumanda", gorevli_sayi: 1, cocuk: "evet", temas: "evet", koridor: ["alt", "sol"], bariyer_tur: "serit", ce: "yok" }, { cikis: cikis(2, 0, 1.2), seyirci: [[4.6, .6]], gorevli: [[.2, 3.8]] });
  var_(k, c, "devrilme_koridor", "kisi_yakin", "alan_dar", "yasaga_uzanma", "durunca_belirsiz", "yol_kenardan", "uzaktan"); yok(k, c, "yol_yok"); assert.match(D.denetle(k, c).bulgular.find(b => b.kod === "uzaktan").metin, /Stanttaki kimse robotu durduramıyor/);
  assert.doesNotMatch(B.belge(k, c).html, /Saat sınırı robotu|İnsan algılayıcı kısa/); });
test("SME mesafesi, yazılımsız durum, tek durdurma, şarj yeri", () => { const k = al("kurallar.json"), c = al("cevaplar.json"); var_(k, c, "bariyer_yakin", "sme_mesafe", "yazilimsiz", "tek_durdurma", "sarj_halkta", "dur_az", "devrilme_panel"); c.plan.bariyer = [[[2.8, 6], [2.8, 2.2], [8, 2.2]]]; yok(k, c, "bariyer_yakin"); var_(k, c, "sme_mesafe"); });
test("açık kenar yolu genişletmiyor, çıkıştan geniş yazılmıyor", () => { for (const y of D.denetle(al("kurallar.json"), al("cevaplar.json")).olcu.yollar) assert.ok(y.en <= 1.6 && y.en > 1.2, String(y.en)); });
test("bölünmüş izinli alanlar: dar geçit", () => { var_(kural([izin(0, 0, 4, 6), izin(3.5, 0, 8, 6)]), cev(), "cok_alan"); yok(kural([izin(0, 0, 5, 6), izin(3.5, 0, 8, 6)]), cev(), "cok_alan"); });
test("bozuk cevaplar reddedilir", () => { const h = (c, p) => S.cevapDogrula({ surum: "0.1", cevaplar: c ?? {}, plan: p ?? {} }).length; assert.ok(h({ boy: "1,2" }) && h({ boy: 99 }) && h({ ce: "belki" }) && h({ ce: "constructor" }) && h({ yeni: 1 }) && h({ hareket: ["uc"] }) && h({ gosteri_bas: "25:00" }) && h({}, { cikis: [{ x: 1, y: 1 }] }) && h({}, { bariyer: [[[1, 1]]] }) && h({}, { x: [] })); assert.ok(S.cevapDogrula(null).length && S.cevapDogrula([]).length); });

test("hiçbir şey uydurulmuyor: boş dosyada her soru görünür boşluk", () => {
  const { html, sonuc } = B.belge(kural([]), cev()); assert.equal(sonuc.bos.length, S.SORULAR.length + 2);
  for (const s of S.SORULAR) assert.ok(sonuc.bos.includes(s.ad), s.ad); assert.ok((html.match(/class="bos"/g) ?? []).length > 45);
  assert.match(html, /İlgili soru cevaplanmadı, geçerli sayıldı/); assert.doesNotMatch(html, /undefined|NaN|\[object|null/); });
test("puan, karar ve imza yerleri her zaman boş", () => { for (const [k, c] of [[kural([]), cev()], [al("kurallar.json"), al("cevaplar.json")]]) { const { html } = B.belge(k, c);
  for (const t of html.match(/<table class="uzman.*?<\/table>/gs)) for (const h of t.match(/<td>.*?<\/td>/g)) assert.equal(h, "<td></td>");
  assert.match(html, /TASLAK/); assert.match(html, /Bu haliyle gönderilmeye hazır değil/); } });
test("dolu dosya bile güvenli demiyor", () => { const c = al("cevaplar.json"); for (const s of S.SORULAR) if (S.cevap(c, s.k) === null) c.cevaplar[s.k] = s.tur === "yazi" ? "x" : s.tur === "sayi" ? 1 : s.tur === "sec" ? Object.keys(s.ek)[0] : c.cevaplar[s.k]; c.plan.bariyer = [[[2.6, 6], [2.6, 2.4], [8, 2.4]]]; c.cevaplar.cocuk = "hayir";
  const { html, sonuc } = B.belge(al("kurallar.json"), c); assert.equal(sonuc.bos.length, 0); assert.deepEqual(sonuc.bulgular.filter(b => b.derece === "once"), []); assert.match(html, /güvenli demek değildir/); assert.match(html, /Yapılmadı/); });
test("robotta çalışmayan sınır önlem gibi yazılmıyor", () => { const c = al("cevaplar.json"); c.cevaplar.sinir = "plan"; assert.match(B.belge(al("kurallar.json"), c).html, /robotta çalışmıyor. Önlem değildir, yok sayın/); delete c.cevaplar.sinir; assert.match(B.belge(al("kurallar.json"), c).html, /çalışmadığı yazılmadı. Yok sayın/); });
test("kötü niyetli yazı belgeye kod olarak girmiyor", () => { const x = '<script>alert(1)</script>"\'&<img src=x onerror=1>', c = cev({ firma: x, model: x, pil: x, zemin: x }), k = kural([{ ...izin(1, 1, 5, 5), ad: x.slice(0, 90) }]); k.mekan.ad = x; const { html } = B.belge(k, c); assert.doesNotMatch(html, /<script|<img/); });
test("plan ölçeği: çizilen mm = gerçek ölçü / ölçek, sayfaya sığıyor", () => { for (const [g, d] of [[.5, .5], [3, 2], [8, 6], [30, 4], [4, 30], [100, 80], [1000, 1000]]) { const p = B.plan(kural([], g, d), cev()); assert.ok(p.tw <= 182 && p.th <= 176, `${g}x${d}: ${p.tw}x${p.th}`); assert.ok(Math.abs(p.h - d * 1000 / p.olcek) < 1e-9); assert.match(p.svg, new RegExp(`1:${p.olcek}<`)); } });
test("büyük mekânda hızlı bitiyor", () => { const t = Date.now(); B.belge(kural([izin(100, 100, 900, 900), yasak(400, 400, 500, 500)], 1000, 1000), cev({ koridor: ["alt"] }, { cikis: cikis(0, 50, 5), seyirci: [[950, 950]], bariyer: [[[50, 50], [950, 50], [950, 950], [50, 950], [50, 50]]] })); assert.ok(Date.now() - t < 5000, `${Date.now() - t} ms`); });
test("sorumlunun telefonu kuralı belgede anlatılır, eksik parçası yazılır", () => { const h = B.belge(kural([izin(1, 1, 5, 5), { tur: "sorumlu_baglantisi", ad: "Telefon", en_cok_sessizlik: 2 }]), cev()).html; assert.match(h, /telefonundan 2(,0)? saniye ses gelmezse durmalı/); assert.match(h, /henüz yapılmadı/); assert.doesNotMatch(h, /anlatımı araçta yok/); });
