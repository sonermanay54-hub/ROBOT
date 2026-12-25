// python3 vaka_uret.py /tmp/v.json && node karsilastir.mjs /tmp/v.json [js-olaylar-ciktisi]
import { readFileSync } from "node:fs"; import { createRequire } from "node:module";
const R = createRequire(import.meta.url)("../kaynak/karar.js"), V = JSON.parse(readFileSync(process.argv[2], "utf8"));
let adim = 0, fark = 0, neden = 0; const say = {};
const yakin = (a, b) => Math.abs(a - b) < 1e-6;
for (const [n, z] of V.diziler.entries()) {
  const m = new R.Motor(z.dosya, { eklemler: ["right_shoulder_pitch_joint", "right_elbow_joint"] });
  for (const [t, d, k, b] of z.adimlar) {
    const c = m.kararVer(t, d, k); adim++; say[b.karar] = (say[b.karar] || 0) + 1;
    const ek = Object.keys({ ...b.eklemler, ...c.eklemler }).every(a => yakin(b.eklemler[a], c.eklemler[a]));
    if (c.karar !== b.karar || !yakin(c.vx, b.vx) || !yakin(c.vy, b.vy) || !yakin(c.wz, b.wz) || c.kural.join() !== b.kural.join() || !ek || !c.alarm !== !b.alarm) { if (fark++ < 5) console.log("FARK dizi", n, JSON.stringify({ d, k, cekirdek: b, uygulama: c })); }
    else if (c.neden !== b.neden && !/geçersiz/.test(b.neden)) { if (neden++ < 5) console.log("yazı farkı:", b.neden, "|", c.neden); }
  }
}
let df = 0; for (const [m, ok] of V.dosyalar) if (!R.coz(m).hatalar.length !== ok) { if (df++ < 8) console.log("DOSYA FARKI çekirdek:", ok, R.coz(m).hatalar, m.slice(0, 400)); }
const satirlar = V.kayit.trim().split("\n").map(s => JSON.parse(s)), z = R.zincirBak(satirlar);
console.log({ adim, karar_farki: fark, yazi_farki: neden, kararlar: say, dosya: V.dosyalar.length, gecerli_dosya: V.dosyalar.filter(x => x[1]).length, dosya_farki: df, cekirdek_kaydi_satir: satirlar.length, cekirdek_kaydi_saglam: z === -1 });
process.exit(fark || df || z !== -1 ? 1 : 0);
