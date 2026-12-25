// Raporu Chromium'da açar, PDF ve ekran görüntüsü üretir:  node goruntule.mjs rapor.html cikti-on-eki
import { createRequire } from "node:module"; import { pathToFileURL } from "node:url";
const { chromium } = createRequire(process.env.PW || "/opt/node-tools/node_modules/")("playwright");
const [, , g, c] = process.argv, b = await chromium.launch({ executablePath: process.env.KROM || "/tmp/chromium", args: ["--no-sandbox"] });
for (const [ad, w] of [["masa", 900], ["tel", 390]]) {
  const p = await b.newPage({ viewport: { width: w, height: 900 }, deviceScaleFactor: 1.3 }), dis = [];
  p.on("request", r => { if (!r.url().startsWith("file:")) dis.push(r.url()); }); p.on("dialog", d => { dis.push("KUTU"); d.dismiss(); });
  await p.goto(pathToFileURL(g).href);
  const t = await p.evaluate(() => [document.documentElement.scrollWidth, innerWidth, document.scripts.length]);
  console.log(ad, "genişlik", t[0], "/", t[1], "betik", t[2], "dış istek", dis);
  await p.screenshot({ path: `${c}-${ad}.png`, fullPage: true });
  if (ad === "masa") await p.pdf({ path: `${c}.pdf`, preferCSSPageSize: true, printBackground: true });
}
await b.close();
