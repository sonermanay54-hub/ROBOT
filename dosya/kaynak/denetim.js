/* Plan denetimi: çizimdeki ölçülerden bulgu çıkarır. Yalnız geometriyi ve cevapların birbiriyle çelişmesini bilir;
   "güvenli" demez, risk puanı vermez. */
(function (kok) {
  "use strict";
  const node = typeof module !== "undefined" && module.exports;
  const S = node ? require("./sorular.js") : kok.DosyaSorular, R = node ? require("../../uygulama/kaynak/karar.js") : kok.RobotSiniri;
  const GOVDE = R.PROFIL.yaricap, PAY = R.PROFIL.pay; // çekirdeğin varsayımı: gövde yarıçapı ve kenar payı
  const tr = (x, n = 1) => x.toFixed(n).replace(".", ",").replace(/,0+$/, "");
  const dk = s => +s.slice(0, 2) * 60 + +s.slice(3);
  const KENAR = { alt: "alt", sag: "sağ", ust: "üst", sol: "sol" };

  const yon = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  const keser = (a, b, c, d) => { // değmek de kesmek sayılır: bariyer çizgisi sızdırmasın
    const p = yon(c, d, a), q = yon(c, d, b), r = yon(a, b, c), s = yon(a, b, d);
    if (Math.max(a[0], b[0]) < Math.min(c[0], d[0]) || Math.max(c[0], d[0]) < Math.min(a[0], b[0]) || Math.max(a[1], b[1]) < Math.min(c[1], d[1]) || Math.max(c[1], d[1]) < Math.min(a[1], b[1])) return false;
    return p * q <= 0 && r * s <= 0;
  };
  const kenarUzak = (k, p, m) => k === "alt" ? p[1] : k === "ust" ? m.derinlik - p[1] : k === "sol" ? p[0] : m.genislik - p[0];
  const parcalar = l => l.flatMap(c => c.slice(1).map((p, i) => [c[i], p]));

  /* Planı küçük karelere böler: robotun girebildiği yer, bariyer ve insanın yürüyebildiği yer. */
  function izgara(kural, cev) {
    const m = kural.mekan, et = kural.kurallar.filter(k => k.etkin), izinli = et.filter(k => k.tur === "izinli_alan"), yasak = et.filter(k => k.tur === "yasak_alan");
    const h = Math.max(0.1, m.genislik / 250, m.derinlik / 250), nx = Math.max(1, Math.round(m.genislik / h)), ny = Math.max(1, Math.round(m.derinlik / h));
    const hx = m.genislik / nx, hy = m.derinlik / ny, N = nx * ny, orta = i => [(i % nx + .5) * hx, (Math.floor(i / nx) + .5) * hy];
    const robot = new Uint8Array(N);
    for (let i = 0; i < N; i++) { const p = orta(i); robot[i] = (izinli.length ? izinli.some(k => R.icinde(p, k.cokgen)) : true) && !yasak.some(k => R.icinde(p, k.cokgen)) ? 1 : 0; }
    // Bariyerin kestiği komşuluklar: yalnız yakındaki parçalara bakılır.
    const bar = parcalar(cev.plan?.bariyer ?? []), kesik = new Set(), duvar = new Uint8Array(N);
    for (const [a, b] of bar) {
      const x0 = Math.max(0, Math.floor(Math.min(a[0], b[0]) / hx) - 1), x1 = Math.min(nx - 1, Math.ceil(Math.max(a[0], b[0]) / hx) + 1);
      const y0 = Math.max(0, Math.floor(Math.min(a[1], b[1]) / hy) - 1), y1 = Math.min(ny - 1, Math.ceil(Math.max(a[1], b[1]) / hy) + 1);
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
        const i = y * nx + x, p = orta(i);
        if (x + 1 < nx && keser(p, orta(i + 1), a, b)) { kesik.add(i * 2); duvar[i] = duvar[i + 1] = 1; }
        if (y + 1 < ny && keser(p, orta(i + nx), a, b)) { kesik.add(i * 2 + 1); duvar[i] = duvar[i + nx] = 1; }
      }
    }
    const komsu = i => { const x = i % nx, l = [];
      if (x + 1 < nx && !kesik.has(i * 2)) l.push(i + 1); if (x && !kesik.has((i - 1) * 2)) l.push(i - 1);
      if (i + nx < N && !kesik.has(i * 2 + 1)) l.push(i + nx); if (i >= nx && !kesik.has((i - nx) * 2 + 1)) l.push(i - nx); return l; };
    const hucre = ([x, y]) => Math.min(ny - 1, Math.max(0, Math.floor(y / hy))) * nx + Math.min(nx - 1, Math.max(0, Math.floor(x / hx)));
    const yay = (bas, izin) => { const g = new Uint8Array(N), q = []; for (const i of bas) if (izin(i) && !g[i]) { g[i] = 1; q.push(i); }
      for (let j = 0; j < q.length; j++) for (const n of komsu(q[j])) if (!g[n] && izin(n)) { g[n] = 1; q.push(n); } return g; };
    const kenarHucre = k => { const l = []; if (k === "alt" || k === "ust") for (let x = 0; x < nx; x++) l.push((k === "alt" ? 0 : ny - 1) * nx + x); else for (let y = 0; y < ny; y++) l.push(y * nx + (k === "sol" ? 0 : nx - 1)); return l; };
    return { m, et, izinli, yasak, robot, duvar, bar, nx, ny, hx, hy, N, orta, hucre, yay, komsu, kenarHucre, hucreAlan: hx * hy };
  }

  /* İnsan yolunun en dar yeri: robotun alanına, bariyere ve standın kenarlarına uzaklıkla ölçülür. Kenarda yalnız çıkış açıklığı serbesttir. */
  function enDar(g, bas, hedefler) {
    const uz = new Float64Array(g.N).fill(1e9), { nx, ny, hx, hy } = g, cap = Math.hypot(hx, hy);
    for (let i = 0; i < g.N; i++) {
      if (g.robot[i] || g.duvar[i]) { uz[i] = 0; continue; }
    }
    for (const k of ["alt", "sag", "ust", "sol"]) for (const i of g.kenarHucre(k)) if (!hedefler.includes(i)) uz[i] = Math.min(uz[i], Math.min(hx, hy) / 2);
    for (const [d, bs] of [[1, 0], [-1, g.N - 1]]) for (let i = bs; i >= 0 && i < g.N; i += d) { // iki geçişli uzaklık dönüşümü
      const x = i % nx, y = Math.floor(i / nx), al = (xx, yy, c) => { if (xx >= 0 && xx < nx && yy >= 0 && yy < ny) uz[i] = Math.min(uz[i], uz[yy * nx + xx] + c); };
      al(x - d, y, hx); al(x, y - d, hy); al(x - d, y - d, cap); al(x + d, y - d, cap);
    }
    let en = null; const hed = new Set(hedefler), yakin = p => Math.hypot(p[0] - g.orta(bas)[0], p[1] - g.orta(bas)[1]) < .5;
    for (let w = 0.1; w <= 5.05; w += 0.1) {
      const git = g.yay([bas], i => !g.robot[i] && (uz[i] >= w / 2 || i === bas || hed.has(i) || yakin(g.orta(i))));
      if (hedefler.some(i => git[i])) en = w; else break;
    }
    return en;
  }

  function denetle(kural, cev) {
    const b = [], c = k => S.cevap(cev, k), plan = cev.plan ?? {}, isaret = k => plan[k] ?? [];
    const coz = (kod, metin) => b.push({ derece: "once", kod, metin }), dik = (kod, metin) => b.push({ derece: "bak", kod, metin });
    const g = izgara(kural, cev), m = g.m, et = g.et, tur = t => et.filter(k => k.tur === t), acik = c("koridor") ?? [];
    const hareket = c("hareket") ?? [], uzuvlar = [c("kol"), c("bacak")].filter(x => x !== null), uzanma = uzuvlar.length ? Math.max(...uzuvlar) : null;
    const tasma = uzanma === null ? null : Math.max(0, uzanma - GOVDE - PAY), robotVar = g.robot.some(Boolean);
    const olcu = { uzanma, tasma, eksikUzuv: c("kol") === null || c("bacak") === null, bariyerUzak: null, yollar: [], robotM2: g.robot.reduce((t, x) => t + x, 0) * g.hucreAlan, standM2: m.genislik * m.derinlik };

    /* --- sınırlar --- */
    if (!et.length) coz("kural_yok", "Planda açık olan hiçbir sınır yok. Robotun nereye gidebileceği çizilmemiş.");
    else if (!g.izinli.length) coz("izinli_yok", "Robotun dolaşacağı alan çizilmemiş. Bu durumda bütün stant robotun alanı sayılır, seyirciye ayrılmış yer kalmaz.");
    if (!robotVar) coz("robot_alani_bos", "Yasak alanlar robotun alanını tamamen kapatıyor. Robotun durabileceği yer kalmamış.");
    const kapali = kural.kurallar.filter(k => !k.etkin);
    if (kapali.length) dik("kapali", `Kural dosyasında kapatılmış, hesaba katılmadı: ${kapali.map(k => `"${k.ad}"`).join(", ")}.`);
    for (const y of g.yasak) { const ort = g.izinli.filter(z => { for (let i = 0; i < g.N; i++) { const p = g.orta(i); if (R.icinde(p, y.cokgen) && R.icinde(p, z.cokgen)) return true; } return false; });
      if (ort.length && robotVar) dik("cakisma", `"${y.ad}" yasak alanı ile ${ort.map(z => `"${z.ad}"`).join(", ")} izinli alanı üst üste biniyor. Ortak yerde yasak geçerlidir; planda da böyle istendiğini kontrol edin.`); }
    for (const k of [...g.izinli, ...g.yasak]) if (k.cokgen.some(p => p[0] < -1e-6 || p[1] < -1e-6 || p[0] > m.genislik + 1e-6 || p[1] > m.derinlik + 1e-6)) dik("disari", `"${k.ad}" alanı standın dışına taşıyor. Dışarıda kalan parça sayılmadı.`);
    // Robotun merkezi alan kenarından gövde + pay kadar içeride kalır: dar alana hiç giremez, dar ortak yerden geçemez.
    const icPay = GOVDE + PAY, girer = g.izinli.map(z => { const l = new Set(); for (let i = 0; i < g.N; i++) if (g.robot[i]) { const p = g.orta(i); if (R.icinde(p, z.cokgen) && R.bolgeSinir([p], z.cokgen) >= icPay - 1e-6 && g.yasak.every(y => R.bolgeSinir([p], y.cokgen) >= icPay - 1e-6) && ["alt", "sag", "ust", "sol"].every(k => kenarUzak(k, p, m) >= icPay - 1e-6)) l.add(i); } return l; });
    if (robotVar) g.izinli.forEach((z, i) => { if (!girer[i].size) coz("alan_dar", `"${z.ad}" alanı robot için çok dar. Robot alanın kenarına ${tr(icPay, 1)} m pay bıraktığı için oraya hiç giremez.`); });
    if (girer.filter(x => x.size).length > 1 && !girer.every((x, i) => !x.size || girer.some((y, j) => i !== j && [...x].some(h => y.has(h))))) dik("cok_alan", "Birden çok izinli alan var ve aralarındaki ortak yer robotun geçmesine yetmiyor. Robot birinden ötekine yürüyemez, taşınması gerekir.");
    if (et.length && !tur("hiz_siniri").length) dik("hiz_yok", "Hız sınırı yok. Robot kendi en yüksek hızıyla yürüyebilir.");
    if (et.length && !tur("insan_mesafesi").length) dik("mesafe_yok", "İnsana yaklaşınca yavaşlama ve durma sınırı yok.");
    if (uzanma !== null) for (const k of tur("insan_mesafesi")) if (k.dur + GOVDE < uzanma) coz("dur_kisa", `"${k.ad}": robot ${tr(k.dur, 2)} m kala duruyor ama kolu veya bacağı gövdesinden ${tr(uzanma - GOVDE, 2)} m dışarı uzanıyor. Durmuş robot bile insana değebilir.`);
      else if (uzanma > GOVDE && k.dur < 1.3) dik("dur_az", `"${k.ad}": durma mesafesi ${tr(k.dur, 2)} m. Kaba hesabımıza göre kolunu veya bacağını oynatan insansı robotta 1,1 ile 1,3 m gerekiyor. Belgelendirme hesabı değildir, uzman belirler.`);
    if (c("gosteri_bas") !== null && c("gosteri_bit") !== null) {
      const a = dk(c("gosteri_bas")), z = dk(c("gosteri_bit"));
      if (z <= a) coz("saat_ters", "Gösterinin bitiş saati başlangıcından önce.");
      else for (const k of tur("saat")) { const s = dk(k.baslangic), e = dk(k.bitis), ic = t => s < e ? t >= s && t < e : t >= s || t < e; let n = 0; for (let t = a; t < z; t++) if (ic(t)) n++;
        if (n) dik("saat_cakisma", `"${k.ad}" sınırı gösteri saatlerinin ${n} dakikasında robotu durduruyor.`); }
    }

    /* --- yerleşim --- */
    if (!acik.length) dik("koridor_yok", "Standın hangi kenarının koridora açık olduğu yazılmamış. Seyircinin nereden geleceği denetlenemedi.");
    if (robotVar && g.izinli.length) for (const k of acik) {
      let en = Infinity; for (let i = 0; i < g.N; i++) if (g.robot[i]) en = Math.min(en, kenarUzak(k, g.orta(i), m));
      en = Math.max(0, en - (k === "alt" || k === "ust" ? g.hy : g.hx) / 2);
      if (tasma === null) { if (en < 1e-6) coz("koridora_bitisik", `Robotun alanı ${KENAR[k]} kenardaki koridora bitişik. Arada seyirci için boşluk yok.`); }
      else if (en < tasma) coz("koridora_tasma", `Robot ${KENAR[k]} kenara yanaştığında kolu veya bacağı koridora en az yaklaşık ${tr(tasma - en, 2)} m uzanabilir.`);
      else if (en < 1e-6) coz("koridora_bitisik", `Robotun alanı ${KENAR[k]} kenardaki koridora bitişik. Arada seyirci için boşluk yok.`);
    }
    const bt = c("bariyer_tur");
    if (bt === "yok") coz("bariyer_yok", "Robotla seyirci arasında bariyer yok. Okuduğumuz yurt dışı fuar kurallarının çoğu sabit bariyer istiyor.");
    if (bt === "serit") coz("serit", "İp, şerit veya zincir bariyer yerine geçmez. MWC Doha, Automate ve SME fuarları ip veya zinciri açıkça kabul etmiyor; şerit de itilince açıldığı için aynı nedenle yetersizdir (son bölüm bizim yorumumuz).");
    if (bt === "sabit" && !g.bar.length) coz("bariyer_cizilmemis", "Sabit bariyer var denmiş ama planda çizilmemiş.");
    if (bt === "yok" && g.bar.length) coz("bariyer_celiski", "Planda bariyer çizili ama cevapta \"hiçbir şey yok\" denmiş.");
    if (bt === null && g.bar.length) dik("bariyer_turu", "Planda bariyer çizili ama ne olduğu (panel, ip) yazılmamış.");
    const by = c("bariyer_boy");
    if (bt === "sabit" && by !== null && by < 0.9) coz("bariyer_alcak", `Bariyer ${tr(by, 2)} m. Automate ve SME fuarları en az 0,9 m istiyor; Türkiye için bir sayı bulunamadı.`);
    else if (bt === "sabit" && by !== null && by < 1.5) dik("bariyer_boyu", `Bariyer ${tr(by, 2)} m yüksek. Automate fuarı kendi kendine çalışan veya 0,25 m/s'den hızlı giden robotta üst kenarı en az 1,5 m, alt kenarı en çok 0,3 m bariyer veya içeri gireni algılayıp durduran koruma istiyor. Yeterli yüksekliği uzman ve organizatör belirler.`);
    if (g.bar.length && robotVar) {
      let en = Infinity, icte = false;
      for (const [p, q] of g.bar) { const n = Math.max(1, Math.ceil(Math.hypot(q[0] - p[0], q[1] - p[1]) / (g.hx / 2)));
        for (let j = 0; j <= n; j++) { const t = [p[0] + (q[0] - p[0]) * j / n, p[1] + (q[1] - p[1]) * j / n];
          const alanlar = g.izinli.length ? g.izinli.map(k => k.cokgen) : [[[0, 0], [m.genislik, 0], [m.genislik, m.derinlik], [0, m.derinlik]]];
          for (const a of alanlar) { const u = R.bolgeSinir([t], a); if (R.icinde(t, a) && u > g.hx / 2 && !g.yasak.some(y => R.icinde(t, y.cokgen))) icte = true; en = Math.min(en, u); } } }
      if (icte) coz("bariyer_icinde", "Bariyer robotun izinli alanının içinden geçiyor. Alanı bariyerin içinde kalacak şekilde küçültün.");
      else { olcu.bariyerUzak = en; if (tasma !== null && en < tasma - 1e-6) coz("bariyer_yakin", `Bariyer robotun alanına en yakın yerde ${tr(en, 2)} m. Kol veya bacak ise alanın en az yaklaşık ${tr(tasma, 2)} m dışına uzanabilir.`);
        if (tasma !== null && en < tasma + 0.6 - 1e-6) dik("sme_mesafe", `SME fuarları bariyeri robotun erişiminin 0,6 m dışında istiyor. Bu planda karşılığı ${tr(tasma + 0.6, 2)} m, planda ise ${tr(en, 2)} m var. Türkiye için bir sayı bulunamadı; uzman belirler.`); }
      if (acik.length && !icte) {
        const gir = g.yay(acik.flatMap(g.kenarHucre), () => true); let kacak = false; for (let i = 0; i < g.N; i++) if (gir[i] && g.robot[i]) { kacak = true; break; }
        if (kacak) coz("bariyer_acik", "Bariyer robotu çevirmiyor: koridordan bariyeri aşmadan robotun alanına yürünebiliyor.");
      }
    }

    const boy = c("boy"), devrilme = boy === null ? null : Math.max(0, boy - GOVDE - PAY); olcu.devrilme = devrilme;
    if (devrilme && robotVar && olcu.bariyerUzak !== null && olcu.bariyerUzak < devrilme) dik("devrilme", `Robot, izinli alanının kenarında devrilirse en az yaklaşık ${tr(devrilme, 2)} m dışarı erişebilir, bariyer ise ${tr(olcu.bariyerUzak, 2)} m uzakta. Bariyer bu darbeye dayanmalı veya daha uzağa konmalı.`);
    if (olcu.bariyerUzak !== null) dik("yazilimsiz", `Bu uzaklıklar sınır yazılımının çalıştığını varsayar. Çalışmazsa robot bariyere dayanır; ${uzanma ? `kolu veya bacağı bariyerin en az yaklaşık ${tr(Math.max(0, uzanma - GOVDE), 2)} m ötesine uzanabilir` : "kolunun ve bacağının nereye uzanacağı yazılmadı"}${boy ? `, boyu (${tr(boy, 2)} m) yettiği ölçüde üstünden devrilebilir` : ""}. Bariyeri bu duruma göre seçin.`);
    if (devrilme && robotVar && g.izinli.length && !(bt === "sabit" && g.bar.length)) for (const k of acik) { let en = Infinity; for (let i = 0; i < g.N; i++) if (g.robot[i]) en = Math.min(en, kenarUzak(k, g.orta(i), m)); en = Math.max(0, en - (k === "alt" || k === "ust" ? g.hy : g.hx) / 2);
      if (en < devrilme) coz("devrilme_koridor", `Robot ${KENAR[k]} kenara yakınken devrilirse koridora en az yaklaşık ${tr(devrilme - en, 2)} m düşebilir ve arada sabit bariyer yok.`); }
    if (devrilme && robotVar && g.izinli.length && acik.length) { const l = ["alt", "sag", "ust", "sol"].filter(k => { if (acik.includes(k)) return false; for (let i = 0; i < g.N; i++) if (g.robot[i] && kenarUzak(k, g.orta(i), m) < devrilme) return true; return false; });
      if (l.length) dik("devrilme_panel", `Robot devrilirse ${l.map(k => KENAR[k]).join(", ")} kenardaki stant paneline çarpabilir. Panel bu yüke dayanıyor mu, arkasında komşu stant var mı, yazılmalı.`); }
    if (tasma && robotVar && g.izinli.length) { const l = g.yasak.filter(y => { for (let i = 0; i < g.N; i++) if (g.robot[i] && R.bolgeSinir([g.orta(i)], y.cokgen) < Math.min(tasma, .3)) return true; return false; });
      if (l.length) dik("yasaga_uzanma", `${l.map(y => `"${y.ad}"`).join(", ")} robotun alanına bitişik. Gövde girmese de kol veya bacak en az yaklaşık ${tr(tasma, 2)} m içeri uzanabilir; orada insan duracaksa araya bariyer gerekir.`); }

    /* --- çıkış --- */
    const cik = isaret("cikis"), kisiGec = i => !g.robot[i];
    if (!cik.length) coz("cikis_yok", "Planda çıkış işaretlenmemiş. Acil durumda insanların nereden çıkacağı belli değil.");
    const cikHucre = [];
    cik.forEach((q, i) => {
      const kk = ["alt", "sag", "ust", "sol"].map(k => [Math.abs(kenarUzak(k, [q.x, q.y], m)), k]).sort((a, z) => a[0] - z[0])[0], ad = cik.length > 1 ? `${i + 1}. çıkış` : "Çıkış";
      if (kk[0] > 0.3) { dik("cikis_icte", `${ad} standın kenarında değil.`); }
      const yatay = kk[1] === "alt" || kk[1] === "ust", l = g.kenarHucre(kk[1]).filter(j => Math.abs((yatay ? g.orta(j)[0] - q.x : g.orta(j)[1] - q.y)) <= q.en / 2);
      const kapaliH = l.filter(j => g.robot[j]).length;
      if (kapaliH) coz("cikis_kapali", kapaliH >= l.length ? `${ad} tamamen robotun alanında kalıyor.` : `${ad} açıklığının bir bölümü robotun alanında kalıyor.`);
      cikHucre.push(...l.filter(j => !g.robot[j]));
    });
    for (const k of ["seyirci", "gorevli"]) for (const p of isaret(k)) {
      const i = g.hucre(p), ad = k === "seyirci" ? "Seyircinin yeri" : "Görevlinin yeri";
      if (p[0] < 0 || p[1] < 0 || p[0] > m.genislik || p[1] > m.derinlik) { dik("isaret_disari", `${ad} standın dışında işaretlenmiş.`); continue; }
      if (g.robot[i]) { (k === "seyirci" ? coz : dik)("isaret_robotta", k === "seyirci" ? "Seyircinin yeri robotun alanının içinde işaretlenmiş." : "Görevli robotun alanının içinde duruyor."); continue; }
      if (!cik.length) continue;
      const git = g.yay([i], kisiGec);
      if (!cikHucre.some(j => git[j]) && acik.some(a => g.kenarHucre(a).some(j => git[j]))) dik("yol_kenardan", `${ad} ile işaretli çıkış arasında, robotun alanına girmeden geçilen yol yok; yalnız koridora açık kenardan çıkılabiliyor. O kenarda tezgâh, ip veya basamak var mı, yazılmalı.`);
      else if (!cikHucre.some(j => git[j])) coz("yol_yok", `${ad} ile çıkış arasında robotun alanına girmeden veya bariyeri aşmadan geçilen yol yok.`);
      else { const en = enDar(g, i, cikHucre); olcu.yollar.push({ ad, en: en === null ? null : Math.min(en, Math.max(...cik.map(q => q.en))) }); } // ızgara yuvarlaması çıkıştan geniş göstermesin
    }
    if (cik.length && robotVar) { // kimsenin işaretlenmediği ama çıkışa ulaşamayan cepler (bariyerle robot arası şerit hariç)
      const gor = g.yay([...cikHucre, ...acik.flatMap(g.kenarHucre)], kisiGec); let cep = 0;
      for (let i = 0; i < g.N; i++) if (!gor[i] && !g.robot[i]) { const parca = g.yay([i], kisiGec); let n = 0, bar = false; for (let j = 0; j < g.N; j++) if (parca[j]) { n++; gor[j] = 1; if (g.duvar[j]) bar = true; } if (!bar && n * g.hucreAlan > .5) cep += n * g.hucreAlan; }
      if (cep) coz("cep", `Standın yaklaşık ${tr(cep, 1)} m² bölümünden çıkışa robotun alanından geçmeden ulaşılamıyor.`);
    }
    const tehlikeM = Math.max(tasma ?? 0, devrilme ?? 0);
    if (robotVar && g.izinli.length && tehlikeM) for (const [k, ad] of [["seyirci", "Seyircinin yeri"], ["gorevli", "Görevlinin yeri"]]) { let en = Infinity; for (const p of isaret(k)) for (let i = 0; i < g.N; i++) if (g.robot[i]) { const q = g.orta(i); en = Math.min(en, Math.hypot(p[0] - q[0], p[1] - q[1])); }
      en = Math.max(0, en - g.hx / 2); if (en > 0 && en < tehlikeM) (bt === "sabit" || k === "gorevli" ? dik : coz)("kisi_yakin", `${ad} robotun alanına ${tr(en, 1)} m. Robot devrilirse veya uzanırsa en az yaklaşık ${tr(tehlikeM, 2)} m dışarı erişebilir.`); }
    if (g.bar.length && acik.length && c("sarj") === "stant") { const hlk = g.yay(acik.flatMap(g.kenarHucre), kisiGec); if (isaret("sarj").some(p => hlk[g.hucre(p)])) dik("sarj_halkta", "Şarj yeri bariyerin seyirci tarafında. Robotun oraya nasıl götürüleceği ve pilin ziyaretçiden nasıl korunacağı yazılmalı."); }
    if (!isaret("seyirci").length) dik("seyirci_yeri", "Seyircinin nerede duracağı planda işaretlenmemiş.");
    if (!isaret("yangin").length) dik("yangin_yeri", "Yangın tüpünün yeri planda yok. Örneğin ANFAŞ Hotel Equipment 2027 ve MAKTEK 2026 (Tüyap) stantta tüp istiyor.");
    if (c("sarj") === "stant" && !isaret("sarj").length) dik("sarj_yeri", "Stantta şarj yapılacak ama yeri planda yok.");
    if (["dugme", "ikisi"].includes(c("durdur_var")) && !isaret("durdurma").length) dik("dugme_yeri", "Acil durdurma düğmesinin yeri planda yok. Düğme robotun üstündeyse buraya not edin; ona basmak için robota yaklaşmak gerekir.");

    /* --- robot, görevli, seyirci --- */
    if (c("durdur_var") === "yok") coz("durdurma_yok", "Robotun acil durdurması yok.");
    if (c("durdur_etki") === "coker" || c("durdur_etki") === "guc") dik("durunca_duser", "Acil durdurma robotu yere düşürebilir. Bu yüzden insanlar gösteri boyunca düşme mesafesinin dışında tutulmalı; tehlike anında durdurmak için beklenmez.");
    if (c("durdur_etki") === null && c("durdur_var") !== "yok") dik("durunca_belirsiz", "Durdurunca robotun ne yaptığı yazılmadı. Öğrenilene kadar yere düşebilir sayın.");
    if (c("kontrol") === "uzak") coz("uzaktan", c("durdur_var") === "kumanda" ? "Robot başka yerden yönetiliyor ve tek durdurma kumandada. Stanttaki kimse robotu durduramıyor." : "Robot başka yerden yönetiliyor. Stantta onu gören ve durdurabilen eğitimli biri olmalı.");
    else if (c("durdur_var") === "kumanda") dik("tek_durdurma", "Tek durdurma yolu kumanda. Bağlantı koparsa veya kumanda bozulursa robotun nasıl durdurulacağı yazılmalı.");
    const n = c("gorevli_sayi");
    if (n !== null && n < 1) coz("gorevli_yok", "Robotun başında görevli yok.");
    if (n !== null && n >= 1 && n < 2) dik("tek_gorevli", "Tek görevli var. Mola verdiğinde veya kalabalık yönetirken robota kim bakacak, yazılmalı.");
    if (n !== null && n >= 1 && isaret("gorevli").length && isaret("gorevli").length < n) dik("gorevli_isaret", `${tr(n)} görevli yazılmış, planda ${isaret("gorevli").length} tanesinin yeri var. Kimin robota, kimin seyirciye bakacağı yazılmalı.`);
    if (c("gorevli_egitim") === "yok") coz("egitim_yok", "Görevliler bu robot için eğitim almamış.");
    if (c("gorevli_egitim") === "kayitsiz") dik("egitim_kaydi", "Eğitimin yazılı kaydı yok; organizatör sorarsa gösterilemez.");
    if (c("cocuk") === "evet" && bt !== "sabit") coz("cocuk", "Çocuk gelebilir ama sabit bariyer yok. Çocuk robotun davranışını öngöremez ve boyu görevlinin görüş alanının altında kalabilir.");
    if (c("temas") === "evet") coz("temas", tur("insan_mesafesi").length ? "Ziyaretçinin robota dokunması isteniyor ama uzaklık sınırı robotu o mesafede durduruyor. Temas ayrı ve daha sıkı bir değerlendirme ister." : "Ziyaretçinin robota dokunması isteniyor. Temas ayrı ve daha sıkı bir değerlendirme ister.");
    if (hareket.includes("dans") && bt !== "sabit") coz("dans", "Dans, zıplama veya tekme var ama sabit bariyer yok.");
    if (c("ce") === "yok") coz("ce_yok", `Üreticinin uygunluk beyanı yok.${c("temas") !== "hayir" ? " Ziyaretçi bu robota dokunmamalı." : ""} Fuar ve sergide yalnız göstermek için ayrı bir kural var: uygun olmadığını yazan görünür işaret ve insanları koruyan tedbir (Makina Emniyeti Yönetmeliği md. 6/3). Bu kuralın size uyup uymadığını ve 20 Ocak 2027'de yürürlüğe giren yeni yönetmeliği uzman kontrol etmeli.`);
    if (c("sigorta") === "yok") dik("sigorta_yok", "Ziyaretçiye verilecek zarar için sigorta yok.");

    /* --- boş kalanlar --- */
    const bos = S.SORULAR.filter(s => c(s.k) === null).map(s => s.ad);
    if (!g.bar.length && bt !== "yok" && bt !== "sabit") bos.push("Planda bariyerin yeri");
    if (!isaret("gorevli").length) bos.push("Planda görevlinin yeri");
    return { bulgular: b, bos, olcu, izgara: g, planSorunu: b.some(x => x.derece === "once" && !["gorevli_yok", "egitim_yok", "durdurma_yok", "uzaktan", "ce_yok", "temas", "saat_ters"].includes(x.kod)) };
  }
  const disari = { denetle, izgara, enDar, GOVDE, PAY, tr };
  if (node) module.exports = disari; else kok.DosyaDenetim = disari;
})(typeof globalThis !== "undefined" ? globalThis : this);
