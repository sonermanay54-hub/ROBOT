// python3 vaka_uret.py /tmp/v.json && node karsilastir.mjs /tmp/v.json [js-olaylar-ciktisi]
import { readFileSync } from "node:fs"; import { createRequire } from "node:module";
const R = createRequire(import.meta.url)("../kaynak/karar.js"), V = JSON.parse(readFileSync(process.argv[2], "utf8"));
let onay = 0, alarm = 0, adim = 0, fark = 0, neden = 0; const say = {}, kilit = {};
const yakin = (a, b) => Math.abs(a - b) < 1e-6;
for (const [n, z] of V.diziler.entries()) {
  const m = new R.Motor(z.dosya, { ...z.profil, eklemler: ["right_shoulder_pitch_joint", "right_elbow_joint"] });
  for (const a of z.adimlar) {
    if (a[0] === "sinyal") { m.sorumluSinyali(a[1], a[2], a[3]); continue; }
    if (a[0] === "durduruldu") { m.durduruldu(a[1]); continue; }
    if (a[0] === "konum") { m.konumuOnayla(); continue; }
    if (a[0] === "onay") { if (m.sorumluyuOnayla(a[1]) !== a[2]) { fark++; console.log("FARK onay dizi", n); } onay++; continue; }
    const [t, d, k, b] = a;
    const c = m.kararVer(t, d, k); adim++; say[b.karar] = (say[b.karar] || 0) + 1; if (b.alarm) alarm++;
    if (/Yerine bak|kinci konum/.test(b.neden)) { const s = b.neden.split(/[:.]/)[0]; kilit[s] = (kilit[s] || 0) + 1; }
    const ek = Object.keys({ ...b.eklemler, ...c.eklemler }).every(a => yakin(b.eklemler[a], c.eklemler[a]));
    if (c.karar !== b.karar || !yakin(c.vx, b.vx) || !yakin(c.vy, b.vy) || !yakin(c.wz, b.wz) || c.kural.join() !== b.kural.join() || !ek || c.alarm !== b.alarm || c.tam_dur !== b.tam_dur) { if (fark++ < 5) console.log("FARK dizi", n, JSON.stringify({ d, k, cekirdek: b, uygulama: c })); }
    else if (c.neden !== b.neden && !/geçersiz/.test(b.neden)) { if (neden++ < 5) console.log("yazı farkı:", b.neden, "|", c.neden); }
  }
}
// çekirdeğin elle seçtiği ortak vakalar
const O = JSON.parse(readFileSync(new URL("../../cekirdek/ortak_vakalar.json", import.meta.url), "utf8")).vakalar; let ortak = 0, ortakFark = 0;
for (const [ad, v] of Object.entries(O)) {
  const m = new R.Motor(v.kurallar, v.profil);
  for (const a of v.adimlar) {
    const d = { ...a.durum, saat: Date.parse(a.durum.saat + "Z") / 1000 }, b = a.beklenen;
    if (a.sorumlu_sinyali) m.sorumluSinyali(d.t, d.t, a.sorumlu_sinyali);
    const c = m.kararVer(d.t, d, a.komut); ortak++;
    if (c.karar !== b.karar || c.kural.join() !== b.kural.join() || (b.neden !== undefined && c.neden !== b.neden) || ![..."vx vy wz".split(" ")].every(e => yakin(c[e], b[e])) || !Object.keys({ ...b.eklemler, ...c.eklemler }).every(e => yakin(b.eklemler[e], c.eklemler[e]))) { if (ortakFark++ < 5) console.log("ORTAK FARK", ad, d.t, JSON.stringify(b), JSON.stringify(c)); }
  }
}
let df = 0; for (const [m, ok] of V.dosyalar) if (!R.coz(m).hatalar.length !== ok) { if (df++ < 8) console.log("DOSYA FARKI çekirdek:", ok, R.coz(m).hatalar, m.slice(0, 400)); }
const satirlar = V.kayit.trim().split("\n").map(s => JSON.parse(s)), z = R.zincirBak(satirlar);
console.log({ ortak_vaka: Object.keys(O).length, ortak_adim: ortak, ortak_fark: ortakFark, onay, alarm, adim, karar_farki: fark, yazi_farki: neden, kararlar: say, konum_kilidi: kilit, dosya: V.dosyalar.length, gecerli_dosya: V.dosyalar.filter(x => x[1]).length, dosya_farki: df, cekirdek_kaydi_satir: satirlar.length, cekirdek_kaydi_saglam: z === -1 });
process.exit(fark || ortakFark || df || z !== -1 ? 1 : 0);
