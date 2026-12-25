// Komut satırı:  node uret.mjs kurallar.json cevaplar.json cikti.html
import { readFileSync as oku, writeFileSync as yaz } from "node:fs"; import { createRequire } from "node:module";
import { stil } from "./derle.mjs";
const r = createRequire(import.meta.url), B = r("./kaynak/belge.js"), S = r("./kaynak/sorular.js"), R = r("../uygulama/kaynak/karar.js");
const [, , k, c, o] = process.argv;
if (!o) { console.error("Kullanım: node uret.mjs kurallar.json cevaplar.json cikti.html"); process.exit(2); }
const ham = oku(k, "utf8"), { dosya, hatalar } = R.coz(ham);
if (hatalar.length) { console.error("Kural dosyası kabul edilmedi:\n- " + hatalar.join("\n- ")); process.exit(2); }
let cev; try { cev = JSON.parse(oku(c, "utf8")); } catch { console.error("Cevap dosyası okunamadı."); process.exit(2); }
const h = S.cevapDogrula(cev); if (h.length) { console.error("Cevap dosyası kabul edilmedi:\n- " + h.join("\n- ")); process.exit(2); }
const { html, sonuc } = B.belge(dosya, cev, { stil: stil(), ozet: await R.sha256(ham) });
yaz(o, html); console.log(`${o}: ${sonuc.bulgular.filter(b => b.derece === "once").length} sorun, ${sonuc.bulgular.filter(b => b.derece === "bak").length} kontrol, ${sonuc.bos.length} boş bilgi`);
