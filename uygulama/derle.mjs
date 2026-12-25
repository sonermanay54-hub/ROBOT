// kaynak/ içindeki parçaları tek dosyalık robot-siniri.html yapar:  node derle.mjs
import { readFileSync as oku, writeFileSync as yaz, existsSync } from "node:fs";
// Marka listesinin sahibi cevirici/. Orada varsa durumları tazele, yoksa eldeki kopyayla derle. Bağlantılar sayfaya alınmaz.
const MJ = new URL("../cevirici/robot_cevirici/markalar.json", import.meta.url), MK = new URL("./kaynak/markalar.json", import.meta.url);
if (existsSync(MJ)) {
  const { okuma_tarihi, markalar } = JSON.parse(oku(MJ, "utf8")), T = ["yasak_alan", "izinli_alan", "hiz_siniri", "insan_mesafesi", "saat", "eklem_siniri"];
  yaz(MK, JSON.stringify({ okuma_tarihi, markalar: Object.fromEntries(Object.entries(markalar).map(([id, m]) => [id, Object.fromEntries(["ad", ...T].map(a => [a, m[a]]))])) }, null, 1) + "\n");
}
const k = new URL("./kaynak/", import.meta.url), al = a => oku(new URL(a, k), "utf8");
const ARALIK = { "latin": "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD", "latin-ext": "U+0100-0130,U+0132-0151,U+0154-02BA,U+02BD-02C5,U+02C7-02CC,U+1E00-1E9F,U+1EF2-1EFF,U+20A0-20AB" };
const yazi = Object.keys(ARALIK).flatMap(a => [500, 700].map(w => `@font-face{font-family:Barlow;font-weight:${w};font-display:swap;src:url(data:font/woff2;base64,${oku(new URL(`yazi/barlow-${a}-${w}-normal.woff2`, k)).toString("base64")}) format("woff2");unicode-range:${ARALIK[a]}}`)).join("\n");
const html = al("sayfa.html").replace("/*STIL*/", () => al("stil.css").replace("/*YAZI*/", () => yazi))
  .replace("/*KARAR*/", () => al("karar.js") + al("benzetim.js") + al("robotlar.js").replace("/*MARKALAR*/null/*SON*/", () => al("markalar.json").trim().replace(/</g, "\\u003c"))).replace("/*UYGULAMA*/", () => al("uygulama.js"));
yaz(new URL("./robot-siniri.html", import.meta.url), html);
console.log("robot-siniri.html", Math.round(html.length / 1024), "KB");
