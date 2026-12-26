// Telefon uygulamasını gerçek tarayıcıda açar, hazır planı seçer, "Kuralları indir" ile dosyayı alır.
//   node uygulamadan_al.mjs CIKTI_KLASORU     (playwright ve Chromium gerekir: KROM=/yol/chromium PW=/yol/node_modules/)
import { createRequire } from "node:module"; import { readFileSync } from "node:fs";
const { chromium } = createRequire(process.env.PW || "/opt/node-tools/node_modules/")("playwright"); const b = await chromium.launch({ executablePath: process.env.KROM || "/tmp/chromium", args: ["--no-sandbox"] });
for (const plan of ["Fuar standı", "Otel lobisi", "Ev"]) {
  const p = await b.newPage({ viewport: { width: 1280, height: 800 } }); await p.goto(new URL("../uygulama/robot-siniri.html", import.meta.url).href); await p.waitForTimeout(300);
  await p.click("#t-kural"); await p.click(`button:text-is("${plan}")`).catch(async () => { for (const t of ["alan", "dene", "robot", "kayit"]) { await p.click("#t-" + t); const q = p.locator(`button:text-is("${plan}")`); if (await q.isVisible().catch(() => false)) { await q.click(); break; } } });
  await p.waitForTimeout(200); await p.click("#t-kayit"); if (!await p.isVisible("#indir")) for (const t of ["alan", "kural", "dene", "robot"]) { await p.click("#t-" + t); if (await p.isVisible("#indir")) break; }
  const [d] = await Promise.all([p.waitForEvent("download"), p.click("#indir")]); const y = `${process.argv[2]}/${plan.toLocaleLowerCase("tr").replaceAll(" ", "-").replaceAll("ı", "i")}.json`; await d.saveAs(y); console.log(plan, d.suggestedFilename(), readFileSync(y, "utf8").replace(/\s+/g, "")); await p.close();
}
await b.close();
