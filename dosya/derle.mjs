// kaynak/ içindekileri tek dosyalık guvenlik-dosyasi.html yapar:  node derle.mjs
import { readFileSync as oku, writeFileSync as yaz, existsSync } from "node:fs"; import { pathToFileURL } from "node:url";
const k = new URL("./kaynak/", import.meta.url), u = new URL("../uygulama/kaynak/", import.meta.url), al = (a, b = k) => oku(new URL(a, b), "utf8");
const ARALIK = { "latin": "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD", "latin-ext": "U+0100-0130,U+0132-0151,U+0154-02BA,U+02BD-02C5,U+02C7-02CC,U+1E00-1E9F,U+1EF2-1EFF,U+20A0-20AB" };
const yazi = () => Object.keys(ARALIK).flatMap(a => [500, 700].map(w => `@font-face{font-family:Barlow${a === "latin" ? "" : "Ext"};font-weight:${w};font-display:swap;src:url(data:font/woff2;base64,${oku(new URL(`yazi/barlow-${a}-${w}-normal.woff2`, u)).toString("base64")}) format("woff2");unicode-range:${ARALIK[a]}}`)).join("\n");
export const stil = () => al("belge.css").replace("/*YAZI*/", yazi);
export function derle() {
  const js = al("karar.js", u) + al("sorular.js") + al("denetim.js") + al("belge.js");
  const ornek = existsSync(new URL("./ornek/kurallar.json", import.meta.url)) ? { kural: JSON.parse(oku(new URL("./ornek/kurallar.json", import.meta.url), "utf8")), cevap: JSON.parse(oku(new URL("./ornek/cevaplar.json", import.meta.url), "utf8")) } : null;
  const guvenli = s => s.replace(/<\/(script)/gi, "<\\/$1");
  return al("form.html").replace("/*STIL*/", () => yazi() + al("form.css")).replace("/*MOTOR*/", () => guvenli(js))
    .replace("/*VERI*/", () => guvenli(`const BELGE_STIL=${JSON.stringify(al("belge.css").replace("/*YAZI*/", ""))},ORNEK=${JSON.stringify(ornek)};`)).replace("/*FORM*/", () => guvenli(al("form.js")));
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) { const h = derle(); yaz(new URL("./guvenlik-dosyasi.html", import.meta.url), h); console.log("guvenlik-dosyasi.html", Math.round(h.length / 1024), "KB"); }
