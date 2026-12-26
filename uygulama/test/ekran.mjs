// Gerçek tarayıcıda dokunarak deneme:  node ekran.mjs   (playwright ve Chromium gerekir: KROM=/yol/chromium)
import { createRequire } from "node:module"; import { readFileSync, writeFileSync } from "node:fs"; import assert from "node:assert/strict";
const { chromium } = createRequire(process.env.PW || "/opt/node-tools/node_modules/")("playwright"), GORUNTU = process.env.GORUNTU;
const HTML = new URL("../robot-siniri.html", import.meta.url).href, b = await chromium.launch({ executablePath: process.env.KROM || "/tmp/chromium", args: ["--no-sandbox"] });
let kalan = 0;
async function deneme(ad, [w, h], f, ek = {}) {
  const c = await b.newContext({ viewport: { width: w, height: h }, hasTouch: w < 900, isMobile: w < 900, deviceScaleFactor: 2, ...ek }), p = await c.newPage(), hata = [];
  p.on("pageerror", e => hata.push(e.message)); p.on("request", r => { if (!/^(file|data|blob):/.test(r.url())) hata.push("dışarı istek " + r.url()); });
  const dosya = () => p.evaluate(() => JSON.parse(localStorage.getItem("rs-dosya"))), say = async t => (await dosya()).kurallar.filter(k => k.tur === t).length;
  const cdp = await c.newCDPSession(p), T = (type, l) => cdp.send("Input.dispatchTouchEvent", { type, touchPoints: l.map(([x, y]) => ({ x, y })) });
  const cek = async l => { if (w >= 900) { await p.mouse.move(...l[0]); await p.mouse.down(); for (const q of l.slice(1)) await p.mouse.move(...q, { steps: 4 }); await p.mouse.up(); } else { await T("touchStart", [l[0]]); for (let i = 1; i < l.length; i++) for (let j = 1; j <= 4; j++) await T("touchMove", [[l[i - 1][0] + (l[i][0] - l[i - 1][0]) * j / 4, l[i - 1][1] + (l[i][1] - l[i - 1][1]) * j / 4]]); await T("touchEnd", []); } await p.waitForTimeout(60); };
  const m = (x, y) => p.evaluate(([x, y]) => { const r = document.querySelector(".zemin").getBoundingClientRect(), d = JSON.parse(localStorage.getItem("rs-dosya")).mekan; return [r.left + x / d.genislik * r.width, r.bottom - y / d.derinlik * r.height]; }, [x, y]);
  try { await p.goto(HTML); await p.waitForTimeout(250); await f({ p, cek, m, dosya, say, c }); assert.deepEqual(hata, []); assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "yana taşıyor"); console.log("tamam  ", ad); }
  catch (e) { kalan++; console.log("OLMADI ", ad, "\n   ", String(e.message).slice(0, 600)); if (GORUNTU) await p.screenshot({ path: `${GORUNTU}/hata${kalan}.png` }); }
  if (GORUNTU) await p.screenshot({ path: `${GORUNTU}/${ad.replace(/\W+/g, "-")}.png` });
  await c.close();
}
const TEL = [390, 760], KUCUK = [360, 600], MASA = [1280, 800], cizim = async ({ p, cek, m, dosya, say }) => {
  await p.click("#c-yasak"); await cek([await m(3.5, 3), await m(5.5, 5)]); assert.equal(await say("yasak_alan"), 3);
  let a = (await dosya()).kurallar.at(-1); assert.ok(Math.abs(a.cokgen[0][0] - 3.5) < .15 && Math.abs(a.cokgen[2][1] - 5) < .15, JSON.stringify(a.cokgen));
  await p.click("#adlar >> text=Kasa"); assert.equal((await dosya()).kurallar.at(-1).ad, "Kasa");
  await cek([await m(4.5, 4), await m(5.5, 4)]); assert.ok(Math.abs((await dosya()).kurallar.at(-1).cokgen[0][0] - 4.5) < .15, "taşındı");
  a = (await dosya()).kurallar.at(-1).cokgen; await cek([await m(...a[2]), await m(a[2][0] + .5, a[2][1] + .5)]); assert.ok((await dosya()).kurallar.at(-1).cokgen[2][0] > a[2][0] + .3, "köşe büyüdü");
  await p.click("#sil"); assert.equal(await say("yasak_alan"), 2); for (let i = 0; i < 5; i++) await p.click("#geri"); assert.equal(await say("yasak_alan"), 2); assert.ok(await p.isDisabled("#geri"));
  for (let i = 0; i < 4; i++) await p.click("#ileri"); assert.equal(await say("yasak_alan"), 3);
};
await Promise.all([
  deneme("çiz taşı büyüt sil geri al, telefon", TEL, cizim), deneme("çiz taşı büyüt sil geri al, küçük telefon", KUCUK, cizim), deneme("çiz taşı büyüt sil geri al, bilgisayar", MASA, cizim),
  deneme("serbest çizim, düğümlü çizgi de geçerli", TEL, async ({ p, cek, m, dosya, say }) => {
    await p.click("#c-yasak"); await p.click("text=Serbest"); const l = []; for (let i = 0; i <= 12; i++) l.push(await m(5 + 1.2 * Math.cos(i / 2), 4 + 1.1 * Math.sin(i / 2))); await cek(l); assert.equal(await say("yasak_alan"), 3);
    await p.click("#c-yasak"); await cek([await m(3, 1), await m(5, 3), await m(5, 1), await m(3, 3)]); assert.equal(await say("yasak_alan"), 4);
    await p.click("#c-izinli"); await cek([await m(3, 1), await m(3.1, 1.1)]); assert.equal(await say("izinli_alan"), 1, "minik alan eklenmez"); assert.ok((await dosya()).kurallar.at(-1).cokgen.length <= 14); }),
  deneme("kötü komutların hepsi durdurulur", TEL, async ({ p, m }) => {
    await p.click("#t-dene"); await p.uncheck("#yuru"); 
    const bek = { "Yasak alana gir": /Yasak alana çok yakın: Depo/, "Mekândan dışarı çık": /kenarına çok yakın/, "Kapalı saatte yürü": /Bu saatte hareket etmesi yasak/, "Bozuk komut gönder": /anlamsız/ };
    for (const [k, r] of Object.entries(bek)) { await p.click("#basa"); await p.click(`#komutlar >> text=${k}`); await p.waitForFunction(() => document.querySelector("#skarar").textContent === "Durduruldu", null, { timeout: 25000 }); assert.match(await p.textContent("#sneden"), r); if (k.startsWith("Yasak")) assert.match(await p.textContent("#ipucu"), /girerdi/); }
    await p.click("#basa"); await p.click("[id='kisi+']"); await p.click("#komutlar >> text=Kameranın"); await p.waitForFunction(() => /nerede olduğu/.test(document.querySelector("#sneden").textContent), null, { timeout: 8000 }); }),
  deneme("insanın üstüne yürümez, ulaşılan hedefte durur, dur düğmesi", TEL, async ({ p, m }) => {
    await p.click("#t-dene"); await p.uncheck("#yuru"); await p.touchscreen.tap(...await m(4.5, 2)); await p.waitForFunction(() => document.querySelector("#skarar").textContent === "Vardı", null, { timeout: 15000 });
    await p.click("#komutlar >> text=İnsanın"); await p.waitForFunction(() => document.querySelector("#skarar").textContent === "Durduruldu", null, { timeout: 15000 }); assert.match(await p.textContent("#sneden"), /İnsan (0,[89]|1,[0-3]) m yakında/); assert.match(await p.textContent("#ipucu"), /çarpardı/);
    await p.click("#dur"); await p.click("#komutlar >> text=Son hızla"); assert.match(await p.textContent("#sneden"), /Sen durdurdun/); await p.click("#dur"); await p.click("#komutlar >> text=Son hızla"); await p.waitForTimeout(300); assert.doesNotMatch(await p.textContent("#sneden"), /Sen durdurdun/); }),
  deneme("kurallar, hatalı dosya, içe aktarma, kalıcılık", TEL, async ({ p, dosya }) => {
    await p.click("#t-kural"); await p.locator("[id^=h-]").fill("0.3"); assert.equal((await dosya()).kurallar.find(k => k.tur === "hiz_siniri").azami_hiz, .3);
    await p.locator("[id^=d-]").fill("2.5"); const i = (await dosya()).kurallar.find(k => k.tur === "insan_mesafesi"); assert.ok(i.dur === 2.5 && i.yavasla === 2.7);
    await p.click("summary"); const once = JSON.stringify(await dosya()); await p.fill("#yapistir", '{"surum":"0.1"}'); await p.click("#yukle"); assert.match(await p.textContent("#hatalar"), /yüklenmedi/); assert.equal(JSON.stringify(await dosya()), once);
    const spec = readFileSync(new URL("../../SPEC.md", import.meta.url), "utf8").match(/\{\n  "surum"[\s\S]*?\n\}/)[0]; await p.fill("#yapistir", spec); await p.click("#yukle"); assert.deepEqual(await dosya(), JSON.parse(spec));
    await p.click("#t-kural"); assert.match(await p.textContent("#kurallar"), /right_shoulder/); await p.reload(); await p.waitForTimeout(200); assert.deepEqual(await dosya(), JSON.parse(spec));
    await p.click("#t-dene"); await p.click("#komutlar >> text=Son hızla"); await p.waitForTimeout(400); assert.doesNotMatch(await p.textContent("#sneden"), /geçersiz/); }),
  deneme("mekân küçültme, hazır mekânlar, kötü ad", TEL, async ({ p, dosya, say }) => {
    for (let i = 0; i < 7; i++) await p.click("[data-o=genislik][data-d='-1']"); assert.equal((await dosya()).mekan.genislik, 7, "alan dışarıda kalacaksa küçülmez"); assert.equal(await say("yasak_alan"), 2); assert.match(await p.textContent("#bildirim"), /Çocuk köşesi/); for (const s of ["Otel lobisi", "Ev", "Fuar standı"]) await p.click(`#sablon >> text="${s}"`); assert.equal(await say("yasak_alan"), 2);
    await p.click("#alanlar li:nth-child(2) button"); await p.fill("#ad", "<img src=x onerror=alert(1)>"); await p.press("#ad", "Enter"); assert.equal(await p.locator("#uyg img").count(), 0); }),
  deneme("kayıt, rapor, indirme", MASA, async ({ p }) => {
    await p.click("#t-dene"); await p.click("#komutlar >> text=Son hızla"); await p.waitForTimeout(2500); await p.click("#dur"); await p.waitForTimeout(200); await p.click("#dur"); await p.click("#t-kural"); await p.locator("[id^=h-]").fill("0.3"); await p.click("#t-dene"); await p.click("#komutlar >> text=Son hızla"); await p.waitForTimeout(900); await p.click("#t-kayit"); await p.waitForTimeout(1200); assert.match(await p.textContent("#ozet"), /Satırlar birbirini tutuyor.*Sondan silinen/); await p.click("#raporla"); assert.match(await p.inputValue("#rapor"), /tek kaynaktan[\s\S]*prototip/); assert.doesNotMatch(await p.inputValue("#rapor"), /Seçilen robot/); await p.click("#t-robot"); await p.selectOption("#robotsec", "bear"); await p.click("#t-kayit"); await p.click("#raporla"); await p.click("#raporla"); assert.match(await p.inputValue("#rapor"), /Seçilen robot: Bear.*denenmedi/);
    for (const [d, f] of [["#indir", "kurallar.json"], ["#olayindir", "olaylar.jsonl"]]) { await p.click(d === "#indir" ? "#t-kural" : "#t-kayit"); const [i] = await Promise.all([p.waitForEvent("download"), p.click(d)]); assert.equal(i.suggestedFilename(), f); if (process.env.CIKTI) await i.saveAs(`${process.env.CIKTI}/${f}`); }
    await p.reload(); await p.waitForTimeout(300); assert.match(await p.textContent("#ozet"), /Satırlar birbirini tutuyor.*Sondan silinen/); }),
  deneme("dur parmak değince çalışır, kilit yenilemede kalır", TEL, async ({ p, c }) => {
    await p.click("#t-dene"); await p.click("#komutlar >> text=Son hızla"); await p.waitForTimeout(900); const k = await p.locator("#dur").boundingBox(), cdp = await c.newCDPSession(p);
    await cdp.send("Input.dispatchTouchEvent", { type: "touchStart", touchPoints: [{ x: k.x + 30, y: k.y + 30 }] }); await p.waitForTimeout(80); assert.match(await p.textContent("#sneden"), /Sen durdurdun/); await cdp.send("Input.dispatchTouchEvent", { type: "touchMove", touchPoints: [{ x: 20, y: 700 }] }); await cdp.send("Input.dispatchTouchEvent", { type: "touchEnd", touchPoints: [] });
    await p.waitForTimeout(900); const y = () => p.getAttribute("#canli [data-robot]", "transform"), a = await y(); await p.waitForTimeout(400); assert.equal(await y(), a, "robot durdu"); await p.reload(); await p.waitForTimeout(200); assert.match(await p.textContent("#dur"), /Kilidi aç/); await p.click("#dur"); assert.match(await p.textContent("#dur"), /DUR/);
    await p.focus("#dur"); await p.keyboard.press("Enter"); assert.match(await p.textContent("#dur"), /Kilidi aç/); }),
  deneme("ad doğru alana yazılır, geri al doğru işi geri alır", TEL, async ({ p, m, dosya }) => {
    const ad = async i => (await dosya()).kurallar.find(q => q.id === i); await p.touchscreen.tap(...await m(1.2, 7.2)); await p.fill("#ad", "Kiler"); await p.touchscreen.tap(...await m(8.8, 6.4)); assert.equal((await ad("k2")).ad, "Kiler"); assert.equal((await ad("k3")).ad, "Çocuk köşesi");
    await p.fill("#ad", "Oyun"); await p.locator("#alanlar li:nth-child(1) input").click(); assert.equal((await ad("k3")).ad, "Oyun"); assert.equal((await ad("k1")).etkin, false);
    await p.click("#sil"); await p.locator("#alanlar li:nth-child(1) input").click(); assert.ok(!await p.evaluate(() => document.querySelector("#bildirim").className)); }),
  deneme("saat elle yazılır, reddedilen değer ekranda kalmaz", MASA, async ({ p, dosya }) => {
    await p.click("#t-kural"); const s = async () => (await dosya()).kurallar.find(q => q.tur === "saat"), k = p.locator("[id^=b-]"); await k.click({ position: { x: 20, y: 20 } }); await p.keyboard.type("0915PM"); await p.waitForTimeout(50); assert.equal((await s()).baslangic, "21:15"); await k.fill("09:00"); await p.click("h1"); await p.waitForTimeout(80); assert.equal(await p.locator("[id^=b-]").inputValue(), (await s()).baslangic); }),
  deneme("telefon kuralı: susunca durur, onaysız başlamaz, gerçek tarafın olmadığı yazar", TEL, async ({ p, dosya }) => {
    const d = () => p.textContent("#skarar"), n = () => p.textContent("#sneden"); await p.click("#t-dene"); await p.click("#komutlar >> text=Telefonun"); assert.match(await p.textContent("#bildirim"), /Önce Kurallar/);
    await p.click("#t-kural"); await p.click("text=Sorumlunun telefonu kuralı ekle"); assert.equal((await dosya()).kurallar.at(-1).en_cok_sessizlik, 2); assert.match(await p.textContent("#kurallar .uyari"), /henüz yapmadık/); await p.locator("#p-kural [id^=t-]").fill("1");
    await p.click("#t-dene"); await p.click("#komutlar >> text=Telefonun"); await p.waitForFunction(() => /telefonu sustu/.test(document.querySelector("#sneden").textContent), null, { timeout: 9000 }); assert.equal(await d(), "Durduruldu");
    await p.click("#komutlar >> text=Yasak alana gir"); await p.waitForTimeout(500); assert.match(await n(), /telefonu sustu/, "yeni komut kilidi açmaz"); await p.click("#telonay"); assert.ok(await p.isHidden("#telonay"));
    await p.click("#komutlar >> text=Yasak alana gir"); await p.waitForTimeout(500); assert.doesNotMatch(await n(), /telefon/i); await p.click("#t-robot"); await p.selectOption("#robotsec", "nav2"); assert.match(await p.textContent(".g-bilinmiyor"), /Telefon 1,0 saniye.*aramadık/); }),
  deneme("konum donunca fark eder, onaysız başlamaz, dur sonrası boş yere kilitlenmez", TEL, async ({ p, c }) => {
    const n = () => p.textContent("#sneden"), gizli = () => p.isHidden("#konumonay"), kilit = () => p.waitForFunction(() => /Yerine bak ve onayla/.test(document.querySelector("#sneden").textContent), null, { timeout: 12000 });
    await p.click("#t-dene"); await p.uncheck("#yuru"); await p.click("#komutlar >> text=Son hızla"); await p.waitForTimeout(1200); await p.click("#dur"); await p.waitForTimeout(3500); await p.click("#dur"); await p.click("#komutlar >> text=Son hızla"); await p.waitForTimeout(700); assert.doesNotMatch(await n(), /onayla/); assert.ok(await gizli());
    await p.click("#basa"); await p.click("#komutlar >> text=konumunu dondur"); await kilit(); assert.equal(await p.textContent("#skarar"), "Durduruldu"); assert.match(await p.textContent("#ipucu"), /fark edip durdurdu/); await p.waitForTimeout(1500); await p.click("#p-dene summary"); assert.match(await p.innerText("#p-dene details"), /baktığı yön yanlışsa ya da donmuşsa[\s\S]*tek kaynak var/); if (GORUNTU) { await p.locator("#p-dene details").scrollIntoViewIfNeeded(); await p.evaluate(() => { document.querySelector("main").scrollTop = 1e4; }); await p.screenshot({ path: `${GORUNTU}/sinirlar.png` }); }
    const [r, z] = await p.evaluate(() => { const g = document.querySelector("#canli [data-robot]").getAttribute("transform").match(/[\d.]+/g), q = document.querySelector("#canli .sanilan"), h = document.querySelector(".zemin").getBoundingClientRect(), d = JSON.parse(localStorage.getItem("rs-dosya")).mekan; return [Math.hypot(g[0] - q.getAttribute("cx"), g[1] - q.getAttribute("cy")) / (h.width / d.genislik), 1]; }); console.log("    donmuş konumla gidilen yol", r.toFixed(2), "m"); assert.ok(r > .3 && r < 1.4, "yol " + r);
    if (GORUNTU) await p.screenshot({ path: `${GORUNTU}/donmus.png` });
    await p.click("#komutlar >> text=Son hızla"); await p.waitForTimeout(400); assert.match(await n(), /onayla/, "yeni komut kilidi açmaz"); await p.click("#konumonay"); assert.ok(await gizli()); assert.equal(await p.locator("#canli .sanilan").count(), 0);
    await p.click("#komutlar >> text=Son hızla"); await p.waitForTimeout(1800); assert.doesNotMatch(await n(), /onayla|aniden/); await p.click("#t-kayit"); await p.waitForTimeout(1200); assert.match(await p.textContent("#olaylar"), /Robotun yerine baktın/); assert.match(await p.textContent("#ozet"), /Satırlar birbirini tutuyor/);
    if (process.env.CIKTI) writeFileSync(`${process.env.CIKTI}/konum.jsonl`, (await p.evaluate(() => JSON.parse(localStorage.getItem("rs-olay")).olaylar)).map(o => JSON.stringify(o)).join("\n") + "\n"); }),
  deneme("robotum: bilinmeyenle başlar, seçim kalır, kural değişince yenilenir", KUCUK, async ({ p }) => {
    await p.click("#t-robot"); const grup = () => p.$$eval("#robotsonuc .grup", l => Object.fromEntries(l.map(g => [g.className.split("g-")[1], g.querySelectorAll("li").length])));
    assert.deepEqual(await grup(), { bilinmiyor: 7 }); assert.match(await p.textContent(".uyari"), /göndermez.*denenmedi/); assert.equal(await p.locator("#robotsec option").count(), 23);
    await p.selectOption("#robotsec", "unitree_g1"); assert.deepEqual(await grup(), { yok: 7 }); assert.match(await p.textContent("#robotsonuc"), /kanıtlamaz/);
    await p.selectOption("#robotsec", "temi"); assert.deepEqual(await grup(), { yok: 2, zayif: 5 }); await p.click("#t-kural"); await p.locator("[id^=h-]").fill("0.2"); await p.click("#t-robot"); assert.deepEqual(await grup(), { yok: 2, sigmaz: 1, zayif: 4 });
    await p.reload(); await p.waitForTimeout(200); assert.equal(await p.inputValue("#robotsec"), "temi"); await p.click("#t-alan"); await p.locator("#alanlar li:nth-child(2) input").click(); await p.click("#t-robot"); assert.deepEqual(await grup(), { yok: 2, sigmaz: 1, zayif: 3 }); assert.match(await p.textContent("#robotsonuc"), /Kapattığın 1 kural/);
    await p.evaluate(() => localStorage.setItem("rs-robot", '"<img>"')); await p.reload(); await p.waitForTimeout(200); assert.equal(await p.inputValue("#robotsec"), ""); }),
  deneme("koyu tema, yatay telefon", [740, 360], async ({ p }) => { await p.click("#t-dene"); await p.waitForTimeout(100); }, { colorScheme: "dark" }),
  deneme("koyu tema, telefon", TEL, async ({ p }) => { await p.click("#c-izinli"); }, { colorScheme: "dark" })
]);
await b.close(); console.log(kalan ? `${kalan} deneme olmadı` : "hepsi tamam"); process.exit(kalan ? 1 : 0);
