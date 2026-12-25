/* Robot Sınırı - karar motoru, tarayıcı sürümü. cekirdek/robot_siniri/{geometri,kurallar,motor,kayit}.py
   dosyalarının birebir karşılığıdır (çekirdek 0.3.0, SPEC karar hesabı v0.3). İkisi test/karsilastir.py ile aynı vakalarda ölçülür.
   Ekrana dokunmaz; tarayıcıda ve Node'da çalışır. Prototip: sertifikalı güvenlik ürünü değildir. */
(function (kok) {
  "use strict";
  const INSAN_YARICAPI = 0.25, INSAN_HIZI_BILINMIYOR = 1.6, VERI_OMRU = 0.5, KOMUT_OMRU = 0.3, GELECEK_PAYI = 0.05;
  const SAAT_SICRAMASI = 5, EN_KUCUK_HIZ = 0.02, EKLEM_PAYI = 3, EKLEM_ESKIME = 0.5, EPS = 1e-9;
  const PROFIL = Object.freeze({ yaricap: 0.40, erisim: 0, azami_hiz: 1.0, azami_donus: 1.0, fren: 0.8, donus_freni: 2.0, gecikme: 0.15, dongu: 0.05, en_uzun_dongu: 0.10, pay: 0.10, eklemler: [], azami_eklem_hizi: 90 });
  const ALANLAR = { yasak_alan: ["cokgen"], izinli_alan: ["cokgen"], hiz_siniri: ["azami_hiz"], insan_mesafesi: ["yavasla", "dur"], saat: ["baslangic", "bitis"], eklem_siniri: ["eklem", "en_az", "en_cok"], sorumlu_baglantisi: ["en_cok_sessizlik"] };

  const sayi = x => typeof x === "number" && Number.isFinite(x);
  const sonlu = (...d) => d.every(v => sayi(v) && Math.abs(v) < 1e6);
  const zaman = v => typeof v === "number" && Math.abs(v) < 1e12;
  const nesne = x => x !== null && typeof x === "object" && !Array.isArray(x);
  const tr = (x, n = 1) => x.toFixed(n).replace(".", ",");
  const tekil = l => [...new Set(l)], kalan = (a, b) => ((a % b) + b) % b;

  /* ---- geometri ---- */
  function noktaDogru(p, a, b) {
    const x = b[0] - a[0], y = b[1] - a[1], u = x * x + y * y;
    if (u <= 0) return Math.hypot(p[0] - a[0], p[1] - a[1]);
    const t = Math.min(1, Math.max(0, ((p[0] - a[0]) * x + (p[1] - a[1]) * y) / u));
    return Math.hypot(p[0] - a[0] - t * x, p[1] - a[1] - t * y);
  }
  const yon = (a, b, c) => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  const ucUzakligi = (a, b, c, d) => Math.min(noktaDogru(a, c, d), noktaDogru(b, c, d), noktaDogru(c, a, b), noktaDogru(d, a, b));
  function kesisir(a, b, c, d) {
    const d1 = yon(c, d, a), d2 = yon(c, d, b), d3 = yon(a, b, c), d4 = yon(a, b, d);
    if (((d1 > 0 && d2 < 0) || (d1 < 0 && d2 > 0)) && ((d3 > 0 && d4 < 0) || (d3 < 0 && d4 > 0))) return true;
    return ucUzakligi(a, b, c, d) <= EPS;
  }
  const parcaUzakligi = (a, b, c, d) => kesisir(a, b, c, d) ? 0 : ucUzakligi(a, b, c, d);
  const kenarlar = c => c.map((p, i) => [p, c[(i + 1) % c.length]]);
  function icinde(p, c) {
    const [x, y] = p; let ic = false;
    for (const [[x1, y1], [x2, y2]] of kenarlar(c)) if ((y1 > y) !== (y2 > y) && x < ((x2 - x1) * (y - y1)) / (y2 - y1) + x1) ic = !ic;
    return ic;
  }
  const alan = c => Math.abs(kenarlar(c).reduce((t, [a, b]) => t + a[0] * b[1] - b[0] * a[1], 0)) / 2;
  function basitMi(c) { // kendini kesmiyor, art arda aynı köşe yok
    const k = kenarlar(c), n = k.length;
    for (const [a, b] of k) if (Math.hypot(b[0] - a[0], b[1] - a[1]) < 1e-6) return false;
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) {
      if (j === i + 1 || (i === 0 && j === n - 1)) {
        const [o, u, v] = j === i + 1 ? [k[i][1], k[i][0], k[j][1]] : [k[i][0], k[i][1], k[j][0]];
        if (Math.abs(yon(o, u, v)) < 1e-9 && (u[0] - o[0]) * (v[0] - o[0]) + (u[1] - o[1]) * (v[1] - o[1]) > 0) return false;
      } else if (kesisir(...k[i], ...k[j])) return false;
    }
    return true;
  }
  function disbukeyOrtu(nok) {
    const ps = nok.slice().sort((a, b) => a[0] - b[0] || a[1] - b[1]).filter((p, i, l) => !i || p[0] !== l[i - 1][0] || p[1] !== l[i - 1][1]);
    if (ps.length <= 2) return ps;
    const yari = l => { const h = []; for (const p of l) { while (h.length > 1 && yon(h[h.length - 2], h[h.length - 1], p) <= 0) h.pop(); h.push(p); } h.pop(); return h; };
    const alt = yari(ps);
    return alt.concat(yari(ps.reverse()));
  }
  const bolgeKenarlari = b => b.length === 1 ? [[b[0], b[0]]] : b.length === 2 ? [[b[0], b[1]]] : kenarlar(b);
  function bolgeNokta(b, p) {
    if (b.length >= 3 && icinde(p, b)) return 0;
    return Math.min(...bolgeKenarlari(b).map(([u, v]) => noktaDogru(p, u, v)));
  }
  function bolgeSinir(b, c) {
    if (b.length >= 3 && c.some(k => icinde(k, b))) return 0;
    let e = Infinity;
    for (const [u, v] of bolgeKenarlari(b)) for (const [q, r] of kenarlar(c)) e = Math.min(e, parcaUzakligi(u, v, q, r));
    return e;
  }

  function kutu(nok) { const x = nok.map(p => p[0]), y = nok.map(p => p[1]); return [Math.min(...x), Math.min(...y), Math.max(...x), Math.max(...y)]; }
  const kutuUzakligi = (a, b) => Math.hypot(Math.max(0, a[0] - b[2], b[0] - a[2]), Math.max(0, a[1] - b[3], b[1] - a[3]));

  /* ---- kural dosyası denetimi: Türkçe hata listesi döner, boşsa dosya geçerli ---- */
  function saatDk(s) { const m = typeof s === "string" && /^([01]\d|2[0-3]):([0-5]\d)$/.exec(s); return m ? +m[1] * 60 + +m[2] : null; }
  const arada = (v, a, b) => sayi(v) && v >= a && v <= b;
  const metin = (v, n = 100) => typeof v === "string" && v.trim() !== "" && [...v].length <= n;
  function fazlaEksik(o, beklenen, ad) {
    const h = [];
    for (const a of beklenen) if (!Object.hasOwn(o, a)) h.push(`${ad}: "${a}" bilgisi eksik.`);
    for (const a of Object.keys(o)) if (!beklenen.includes(a)) h.push(`${ad}: "${a.slice(0, 40)}" diye bir bilgi tanımıyorum.`);
    return h;
  }
  function dogrula(d) {
    if (!nesne(d)) return ["Bu bir kural dosyası değil."];
    const h = fazlaEksik(d, ["surum", "mekan", "kurallar"], "Dosya");
    if (h.length) return h;
    if (d.surum !== "0.1") h.push("Dosyanın sürümü desteklenmiyor, 0.1 olmalı.");
    if (!nesne(d.mekan)) h.push("Mekân bilgisi yok.");
    else {
      h.push(...fazlaEksik(d.mekan, ["ad", "genislik", "derinlik"], "Mekân"));
      if (!metin(d.mekan.ad)) h.push("Mekânın adı yok.");
      if (!arada(d.mekan.genislik, .5, 1000) || !arada(d.mekan.derinlik, .5, 1000)) h.push("Mekânın eni ya da boyu hatalı.");
    }
    if (!Array.isArray(d.kurallar) || d.kurallar.length > 200) return h.concat("Kural listesi yok ya da 200 kuraldan uzun.");
    const idler = new Set();
    d.kurallar.forEach((k, i) => {
      const ad = nesne(k) && metin(k.ad) ? `"${k.ad.slice(0, 40)}"` : `${i + 1}. kural`, ekle = m => h.push(`${ad}: ${m}`);
      if (!nesne(k)) return ekle("okunamadı.");
      if (typeof k.tur !== "string" || !Object.hasOwn(ALANLAR, k.tur)) return ekle("bu kural türünü tanımıyorum.");
      const f = fazlaEksik(k, ["id", "tur", "ad", "etkin", ...ALANLAR[k.tur]], ad);
      if (f.length) return h.push(...f);
      if (!metin(k.id, 60) || k.id.startsWith("_")) ekle("kimliği (id) hatalı.");
      else if (idler.has(k.id)) ekle("aynı kimlik (id) iki kuralda var.");
      idler.add(k.id);
      if (!metin(k.ad)) ekle("adı yok ya da çok uzun.");
      if (typeof k.etkin !== "boolean") ekle("açık mı kapalı mı belli değil.");
      if (k.cokgen !== undefined) {
        const c = k.cokgen;
        if (!Array.isArray(c) || c.length < 3 || c.length > 200 || !c.every(p => Array.isArray(p) && p.length === 2 && p.every(v => arada(v, -1e4, 1e4)))) ekle("alanın köşeleri hatalı.");
        else if (!basitMi(c)) ekle("alanın çizgileri birbirini kesiyor.");
        else if (alan(c) < 1e-4) ekle("alan çok küçük.");
      } else if (k.tur === "hiz_siniri") { if (!arada(k.azami_hiz, 0, 20)) ekle("hız değeri hatalı."); }
      else if (k.tur === "insan_mesafesi") { if (!arada(k.dur, 0, 100) || !arada(k.yavasla, 0, 100) || !(k.dur > 0 && k.dur < k.yavasla)) ekle("yavaşlama mesafesi durma mesafesinden büyük olmalı."); }
      else if (k.tur === "saat") {
        const a = saatDk(k.baslangic), b = saatDk(k.bitis);
        if (a === null || b === null) ekle("saatler 22:00 gibi yazılmalı."); else if (a === b) ekle("başlangıç ve bitiş aynı saat olamaz.");
      } else if (k.tur === "sorumlu_baglantisi") { if (!arada(k.en_cok_sessizlik, .5, 10)) ekle("sessizlik süresi 0,5 ile 10 saniye arasında olmalı."); }
      else if (!metin(k.eklem) || !arada(k.en_az, -360, 360) || !arada(k.en_cok, -360, 360) || k.en_az >= k.en_cok) ekle("eklem açıları hatalı.");
    });
    if (d.kurallar.reduce((n, k) => n + (nesne(k) && Array.isArray(k.cokgen) ? k.cokgen.length : 0), 0) > 1000) h.push("Alanların toplam köşesi 1000'den çok olamaz.");
    return h;
  }
  /* Metinden okur. Aynı bilgi iki kez yazılmışsa JSON.parse sonuncuyu sessizce alır; burada reddedilir. */
  function coz(m) {
    if (new TextEncoder().encode(m).length > 1e6) return { hatalar: ["Dosya çok büyük, bu bir kural dosyası değil."] };
    let d; try { d = JSON.parse(m.replace(/^\uFEFF/, "")); } catch { return { hatalar: ["Metin okunamadı. Dosyanın tamamını aldığından emin ol."] }; }
    const yigin = []; let son = null;
    for (const [p] of m.matchAll(/"(?:[^"\\]|\\.)*"|[{}[\]:]/g)) {
      if (p === "{") yigin.push(new Set()); else if (p === "[") yigin.push(null); else if (p === "}" || p === "]") yigin.pop();
      else if (p === ":") { const s = yigin[yigin.length - 1], a = JSON.parse(son); if (s.has(a)) return { hatalar: [`"${a.slice(0, 40)}" bilgisi iki kez yazılmış.`] }; s.add(a); }
      son = p;
    }
    const hatalar = dogrula(d);
    return hatalar.length ? { hatalar } : { dosya: d, hatalar };
  }

  /* ---- motor ---- */
  class Dur { constructor(neden, kural = ["_sistem"]) { this.neden = neden; this.kural = kural; } }

  class Motor {
    /* dosya: kurallar.json nesnesi. Geçersizse motor her komuta "dur" der. */
    constructor(dosya, profil) {
      this.profil = Object.assign({}, PROFIL, profil);
      this.sonSimdi = this.sonDurum = this.sonInsanT = this.sonSira = this.sonKomutT = this.saatFarki = this.sicramaSonu = this.sonEklemAn = this.sorumluSon = null;
      this.saatKilidi = this.sorumluKilidi = false; this.sonEklem = {};
      this.izinler = []; // [an, vx, vy, wz]: robota verilenler
      this.izler = [];   // [an, x, y, sürat]: konum ile hız uyuşuyor mu
      this.kurallariDegistir(dosya);
    }
    kurallariDegistir(dosya) {
      this.sinirlar = {}; this.sorumlu = [];
      const h = dogrula(dosya);
      if (h.length) { this.hata = h[0]; return false; }
      const e = t => dosya.kurallar.filter(k => k.etkin && k.tur === t);
      for (const k of e("eklem_siniri")) {
        if (!this.profil.eklemler.includes(k.eklem)) { this.hata = `robotta '${k.eklem}' eklemi yok`; return false; }
        let [alt, ust, id] = this.sinirlar[k.eklem] || [-1e9, 1e9, []];
        alt = Math.max(alt, k.en_az + EKLEM_PAYI); ust = Math.min(ust, k.en_cok - EKLEM_PAYI);
        if (alt > ust) { this.hata = `'${k.eklem}' sınırları birbiriyle çelişiyor veya çok dar`; return false; }
        this.sinirlar[k.eklem] = [alt, ust, id.concat(k.id)];
      }
      const { genislik: W, derinlik: D } = dosya.mekan;
      this.mekan = [[0, 0], [W, 0], [W, D], [0, D]];
      this.yasak = e("yasak_alan"); this.izinli = e("izinli_alan"); this.hiz = e("hiz_siniri"); this.insan = e("insan_mesafesi"); this.saat = e("saat");
      this.sorumlu = e("sorumlu_baglantisi").sort((a, b) => a.en_cok_sessizlik - b.en_cok_sessizlik);
      this.hata = null;
      for (const [ad, [alt, ust]] of Object.entries(this.sinirlar)) if (Object.hasOwn(this.sonEklem, ad) && !(alt <= this.sonEklem[ad] && this.sonEklem[ad] <= ust)) delete this.sonEklem[ad]; // eski hedef yeni sınırı aşmasın
      return true;
    }
    saatiOnayla() { this.saatKilidi = false; this.saatFarki = null; }

    /* ---- sorumlunun telefonu ---- */
    sorumluSustu(an) {
      if (this.hata !== null || !this.sorumlu.length || !this.sorumluSon) return false;
      const gecen = an - this.sorumluSon[0];
      return gecen >= this.sorumlu[0].en_cok_sessizlik || gecen < -GELECEK_PAYI;
    }
    /* Telefondan "buradayım". Geçersiz sinyal sayılmaz ve sessizliği bozmaz. */
    sorumluSinyali(simdi, t, sira) {
      if (!zaman(simdi) || !zaman(t) || t > simdi + GELECEK_PAYI || !Number.isInteger(sira)) return false;
      if (this.sorumluSon) {
        if (t < this.sorumluSon[0] || sira <= this.sorumluSon[1]) return false;
        if (this.sorumluSustu(t)) this.sorumluKilidi = true; // arada sustu, o sırada karar istenmemiş olabilir
      }
      this.sorumluSon = [t, sira];
      return true;
    }
    /* Bir insan durumu gördü ve devam dedi. Telefon şu an bağlı değilse geçmez. */
    sorumluyuOnayla(simdi) {
      if (!zaman(simdi) || !this.sorumluSon || this.sorumluSustu(simdi)) return false;
      this.sorumluKilidi = false;
      return true;
    }
    /* Motora sormadan "dur" gönderildiğinde bildirilir */
    durduruldu(simdi) { if (zaman(simdi)) this.izinYaz(simdi, 0, 0, 0); }

    /* durum: {t,x,y,yon,vx,vy,wz,insanlar:[{x,y,hiz,pay}]|null,insan_t,saat,eklemler,eklem_t}; saat = yerel saat, saniye
       komut: {vx,vy,wz,t,sira,eklemler}. Asla hata fırlatmaz, en kötü "dur" der. */
    kararVer(simdi, durum, komut) {
      let alarm = null, k;
      try { alarm = this.uyum(simdi, durum); k = this.karar(simdi, durum, komut); }
      catch (d) { k = d instanceof Dur ? this.durdur(d.neden, d.kural) : this.durdur("İç hata"); }
      if (alarm) k.alarm = alarm;
      if (zaman(simdi)) this.izinYaz(simdi, k.vx, k.vy, k.wz);
      return k;
    }
    durdur(neden, kural = ["_sistem"]) { return { karar: "dur", vx: 0, vy: 0, wz: 0, kural: tekil(kural), neden, eklemler: { ...this.sonEklem }, alarm: null, tam_dur: true }; }

    karar(simdi, d, k) {
      if (this.hata !== null) throw new Dur(`Kural dosyası geçersiz: ${this.hata}`);
      if (!zaman(simdi)) throw new Dur("Sistem saati okunamıyor");
      if (this.sonSimdi !== null && simdi < this.sonSimdi) throw new Dur("Sistem saati geriye gitti");
      this.sonSimdi = simdi;
      if (this.saat.length && nesne(d) && sayi(d.saat)) {
        const f = d.saat - simdi;
        if (this.saatFarki === null) this.saatFarki = f; else if (Math.abs(f - this.saatFarki) > SAAT_SICRAMASI) this.saatKilidi = true;
      }
      if (this.sorumluSustu(simdi)) this.sorumluKilidi = true; // başka bir neden önce durdursa da kilit işlesin
      const yas = this.durumDenetimi(simdi, d);
      this.komutDenetimi(simdi, k);

      let [s, kural, neden] = this.olcek(simdi, d, k, yas);
      const v = Math.hypot(k.vx, k.vy), w = Math.abs(k.wz), tamDur = s === null;
      let eklemler = {}, ek = [], en = "", karar;
      if (tamDur) { eklemler = { ...this.sonEklem }; s = 0; }
      else if (k.eklemler && Object.keys(k.eklemler).length) [eklemler, ek, en] = this.eklem(simdi, d, k);
      if (v === 0 && w === 0 && !tamDur) { s = 1; karar = "gecir"; kural = []; neden = "Sınır yok"; }
      else if (s * v < EN_KUCUK_HIZ && s * w < EN_KUCUK_HIZ && s < 1) { s = 0; karar = "dur"; }
      else karar = s >= 1 ? "gecir" : "yavaslat";
      if (ek.length) { kural = tekil(kural.concat(ek)); neden = karar === "gecir" ? en : `${neden}. ${en}`; if (karar === "gecir") karar = "yavaslat"; }
      return { karar, vx: k.vx * s, vy: k.vy * s, wz: k.wz * s, kural, neden, eklemler, alarm: null, tam_dur: tamDur };
    }
    durumDenetimi(simdi, d) {
      if (!nesne(d) || !zaman(d.t) || !sonlu(d.x, d.y, d.yon)) throw new Dur("Konum verisi eksik veya bozuk");
      if (!sonlu(d.vx, d.vy, d.wz)) throw new Dur("Robotun ölçülen hızı bilinmiyor");
      const yas = simdi - d.t, o = this.sonDurum;
      if (yas > VERI_OMRU) throw new Dur(`Konum verisi ${tr(yas)} s eski`);
      if (yas < -GELECEK_PAYI) throw new Dur("Konum verisinin zamanı ileride görünüyor");
      if (o !== null) {
        if (d.t < o.t) throw new Dur("Eski konum verisi yeniden geldi");
        const p = this.profil, f = d.yon - o.yon, donus = Math.abs(f - 2 * Math.PI * Math.round(f / (2 * Math.PI)));
        if (Math.hypot(d.x - o.x, d.y - o.y) > 2 * p.azami_hiz * (d.t - o.t) + 0.3 || donus > 2 * p.azami_donus * (d.t - o.t) + 0.5) { this.izler = []; this.sicramaSonu = simdi + 1; }
      }
      this.sonDurum = { t: d.t, x: d.x, y: d.y, yon: d.yon };
      if (this.sicramaSonu !== null) {
        if (simdi < this.sicramaSonu) throw new Dur("Konum aniden değişti, 1 s tutarlı veri bekleniyor");
        this.sicramaSonu = null;
      }
      this.konumHizUyumu(d);
      return Math.max(0, yas);
    }
    /* Konum, bildirilen hızın açıklayamayacağı kadar kayıyorsa veriye güvenilmez */
    konumHizUyumu(d) {
      const iz = this.izler;
      if (!iz.length || d.t > iz[iz.length - 1][0]) iz.push([d.t, d.x, d.y, Math.hypot(d.vx, d.vy)]);
      while (iz.length > 2 && iz[1][0] <= d.t - 0.4) iz.shift();
      const a = iz[0], b = iz[iz.length - 1], sure = b[0] - a[0];
      if (sure >= 0.3 && sure <= 1 && Math.hypot(b[1] - a[1], b[2] - a[2]) > (Math.max(...iz.map(i => i[3])) + 0.3) * sure + 0.1) throw new Dur("Konum ile ölçülen hız birbirini tutmuyor");
    }
    komutDenetimi(simdi, k) {
      if (!nesne(k) || !sonlu(k.vx, k.vy, k.wz)) throw new Dur("Komut sayı değil");
      if (k.eklemler !== undefined && (!nesne(k.eklemler) || !Object.values(k.eklemler).every(h => sonlu(h)))) throw new Dur("Eklem komutu bozuk");
      if (!zaman(k.t)) throw new Dur("Komutun zamanı yok");
      if (simdi - k.t > KOMUT_OMRU) throw new Dur(`Komut ${tr(simdi - k.t)} s gecikmiş`);
      if (simdi - k.t < -GELECEK_PAYI) throw new Dur("Komutun zamanı ileride görünüyor");
      if (!Number.isInteger(k.sira) || Math.abs(k.sira) >= 2 ** 62) throw new Dur("Komutun sıra numarası yok");
      if (this.sonSira !== null && (k.sira <= this.sonSira || k.t < this.sonKomutT)) throw new Dur("Eski komut yeniden geldi");
      this.sonSira = k.sira; this.sonKomutT = k.t;
    }
    /* robot verilen komuta uyuyor mu? */
    izinYaz(simdi, vx, vy, wz) {
      const iz = this.izinler, p = this.profil, s = iz[iz.length - 1];
      if (s && s[1] === vx && s[2] === vy && s[3] === wz) return;
      iz.push([simdi, vx, vy, wz]);
      const omur = VERI_OMRU + p.gecikme + p.azami_hiz / p.fren + 1;
      while (iz.length > 1 && iz[1][0] < simdi - omur) iz.shift();
    }
    /* an'da veya sonra robotta etkili olabilecek izinler */
    etkinIzinler(an) { const iz = this.izinler, g = this.profil.gecikme; return iz.filter((q, n) => n + 1 === iz.length || iz[n + 1][0] + g > an); }
    uyum(simdi, d) {
      const p = this.profil, iz = this.izinler;
      if (!iz.length || !nesne(d) || !zaman(d.t) || !sonlu(d.vx, d.vy, d.wz)) return null;
      if (d.t < iz[0][0] + p.gecikme + p.azami_hiz / p.fren) return null; // daha önce ne verildiğini bilmiyoruz
      const bolge = [[0, 0]], don = [0];
      for (let n = 0; n < iz.length; n++) {
        const [t, vx, vy, wz] = iz[n];
        if (t > d.t + p.dongu) break;
        const gecen = n + 1 < iz.length ? Math.max(0, d.t - iz[n + 1][0] - p.gecikme - p.dongu) : 0, v = Math.hypot(vx, vy), k = v ? Math.max(0, 1 - (p.fren * gecen) / v) : 0;
        bolge.push([k * vx, k * vy]); don.push(Math.sign(wz) * Math.max(0, Math.abs(wz) - p.donus_freni * gecen));
      }
      const fark = bolgeNokta(disbukeyOrtu(bolge), [d.vx, d.vy]);
      if (fark > 0.2) return `Robot verilen komuta uymuyor: hız farkı ${tr(fark, 2)} m/s`;
      return Math.min(...don) - 0.4 <= d.wz && d.wz <= Math.max(...don) + 0.4 ? null : "Robot verilen komuta uymuyor: beklenmeyen dönüş";
    }
    /* E(s): robot merkezinin duruncaya kadar bulunabileceği bölge. Ölçülen hız, yolda olan izinler ve yeni komut birlikte sayılır. */
    zarf(d, k, s, yas, etkin) {
      const p = this.profil, yeni = [s * k.vx, s * k.vy, s * k.wz], olculen = Math.hypot(d.vx, d.vy) > 0.03 ? [d.vx, d.vy] : [0, 0];
      const kaynak = [[...olculen, Math.abs(d.wz) > 0.03 ? d.wz : 0], yeni, ...etkin.map(q => q.slice(1))];
      const V = Math.max(...kaynak.map(q => Math.hypot(q[0], q[1]))), T = p.gecikme + p.en_uzun_dongu + yas;
      if (V === 0) return [[[d.x, d.y]], T];
      const L = T + V / (2 * p.fren), w1 = Math.max(0, ...kaynak.map(q => q[2])), w0 = Math.min(0, ...kaynak.map(q => q[2]));
      let a1 = w1 * T + (w1 * w1) / (2 * p.donus_freni), a0 = w0 * T - (w0 * w0) / (2 * p.donus_freni);
      if (a1 - a0 > 2 * Math.PI) { a0 = 0; a1 = 2 * Math.PI; }
      const n = Math.max(1, Math.ceil((a1 - a0) / 0.3)), adim = (a1 - a0) / n, disa = 1 / Math.cos(adim / 2), nok = [[d.x, d.y]];
      const uclar = kaynak.filter(q => q[0] || q[1]).map(q => [q[0] * L, q[1] * L]), ongoru = p.gecikme + p.en_uzun_dongu + p.dongu;
      uclar.push([yeni[0] * (L + ongoru), yeni[1] * (L + ongoru)]); // yeni komut biraz uzun sayılır: sonraki döngüde ani "dur" gerekmesin
      for (let i = 0; i <= n; i++) {
        const a = d.yon + a0 + i * adim, c = Math.cos(a) * disa, sn = Math.sin(a) * disa;
        for (const [x, y] of uclar) nok.push([d.x + c * x - sn * y, d.y + sn * x + c * y]);
      }
      return [disbukeyOrtu(nok), T + V / p.fren];
    }
    enBuyuk(uygun) {
      if (uygun(1)) return 1;
      if (!uygun(0)) return null;
      let alt = 0, ust = 1;
      for (let i = 0; i < 14; i++) { const o = (alt + ust) / 2; if (uygun(o)) alt = o; else ust = o; }
      return alt;
    }
    /* [s, kural id'leri, neden]. s null ise her şey durur. */
    olcek(simdi, d, k, yas) {
      const p = this.profil, gov = Math.max(p.yaricap, p.erisim), gerek = gov + p.pay, etkin = this.etkinIzinler(d.t), v = Math.hypot(k.vx, k.vy), w = Math.abs(k.wz), merkez = [d.x, d.y];
      const bellek = new Map(), zarf = s => { if (!bellek.has(s)) bellek.set(s, this.zarf(d, k, s, yas, etkin)); return bellek.get(s); };
      const sonuc = [], ekle = (s, id, neden) => { if (s === null) sonuc.push([0, id, neden]); else if (s < 1) sonuc.push([s, id, neden]); };

      if (this.saat.length) {
        const id = this.saat.map(r => r.id);
        if (!sayi(d.saat)) throw new Dur("Saat bilinmiyor", id);
        if (this.saatKilidi) throw new Dur("Saat değiştirilmiş görünüyor, onay bekleniyor", id);
        const sn = kalan(d.saat, 86400), once = p.gecikme + p.en_uzun_dongu + Math.max(v, Math.hypot(d.vx, d.vy), ...etkin.map(q => Math.hypot(q[1], q[2]))) / p.fren;
        for (const r of this.saat) {
          const b = saatDk(r.baslangic) * 60, uzun = kalan(saatDk(r.bitis) * 60 - b, 86400);
          if (kalan(sn - b, 86400) < uzun || kalan(sn + once - b, 86400) < uzun) throw new Dur(`${r.ad}: bu saatte hareket yasak`, [r.id]);
        }
      }
      if (this.sorumlu.length) {
        const r = this.sorumlu[0];
        if (!this.sorumluSon) throw new Dur(`${r.ad}: sorumlunun telefonu hiç bağlanmadı`, [r.id]);
        if (this.sorumluKilidi) throw new Dur(`${r.ad}: sorumlunun telefonu sustu, onay bekleniyor`, [r.id]);
      }
      const vref = Math.min(p.azami_hiz, ...this.hiz.map(r => r.azami_hiz));
      if (this.insan.length) {
        const id = this.insan.map(r => r.id);
        if (!Array.isArray(d.insanlar) || !zaman(d.insan_t)) throw new Dur(d.insan_neden ? [...String(d.insan_neden)].slice(0, 80).join("") : "İnsan algılama verisi yok", id);
        let iyas = simdi - d.insan_t;
        if (iyas > VERI_OMRU) throw new Dur(`İnsan verisi ${tr(iyas)} s eski`, id);
        if (iyas < -GELECEK_PAYI) throw new Dur("İnsan verisinin zamanı ileride görünüyor", id);
        if (this.sonInsanT !== null && d.insan_t < this.sonInsanT) throw new Dur("Eski insan verisi yeniden geldi", id);
        this.sonInsanT = d.insan_t; iyas = Math.max(0, iyas);
        for (const i of d.insanlar) {
          const bilinmez = i && (i.hiz === null || i.hiz === undefined), kpay = i && i.pay !== undefined ? i.pay : 0;
          if (!nesne(i) || !sonlu(i.x, i.y, kpay) || kpay < 0 || (!bilinmez && !(sonlu(i.hiz) && i.hiz >= 0))) throw new Dur("İnsan verisi bozuk", id);
          const govde = gov + INSAN_YARICAPI + kpay, ih = bilinmez ? INSAN_HIZI_BILINMIYOR : Math.max(0.3, i.hiz + 0.2), simdiki = Math.hypot(i.x - d.x, i.y - d.y), aralik = simdiki - govde;
          for (const r of this.insan) {
            const uzak = `İnsan ${tr(Math.max(0, aralik))} m yakında`;
            if (aralik < r.dur) return [null, [r.id], uzak];
            ekle(this.enBuyuk(s => { const [e, sure] = zarf(s), u = bolgeNokta(e, [i.x, i.y]); return u >= simdiki - 1e-9 || u - govde >= r.dur + ih * (sure - yas + iyas); }), r.id, uzak);
            if (aralik < r.yavasla && v > 0) ekle((vref * (aralik - r.dur)) / (r.yavasla - r.dur) / v, r.id, uzak);
          }
        }
      }
      if (v > p.azami_hiz) ekle(p.azami_hiz / v, "_robot", `Robotun üst hızı ${tr(p.azami_hiz)} m/s`);
      if (w > p.azami_donus) ekle(p.azami_donus / w, "_robot", `Robotun üst dönüş hızı ${tr(p.azami_donus)} rad/s`);
      for (const r of this.hiz) if (v > r.azami_hiz) ekle(r.azami_hiz / v, r.id, `${r.ad}: en çok ${tr(r.azami_hiz, 2)} m/s`);

      for (const r of this.yasak) {
        const c = r.cokgen;
        if (kutuUzakligi(kutu(zarf(1)[0]), kutu(c)) > gerek) continue; // yakınında bile değil
        const u0 = icinde(merkez, c) ? 0 : bolgeSinir([merkez], c);
        if (u0 < gov) throw new Dur(`Robot yasak alanda: ${r.ad}. Elle kurtarın`, [r.id]);
        const enAz = Math.min(gerek, u0) - 1e-9;
        ekle(this.enBuyuk(s => bolgeSinir(zarf(s)[0], c) >= enAz), r.id, `Yasak alana yaklaşıyor: ${r.ad}`);
      }
      const icOlcek = c => {
        if (!icinde(merkez, c)) return [false, null];
        const u0 = bolgeSinir([merkez], c);
        if (u0 < gov) return [false, null];
        const enAz = Math.min(gerek, u0) - 1e-9;
        return [true, this.enBuyuk(s => bolgeSinir(zarf(s)[0], c) >= enAz)];
      };
      const [ic, ms] = icOlcek(this.mekan);
      if (!ic) throw new Dur("Robot mekanın dışında. Elle kurtarın", ["_mekan"]);
      ekle(ms, "_mekan", "Mekanın kenarına yaklaşıyor");
      if (this.izinli.length) {
        let enIyi = 0, secilen = null;
        for (const r of this.izinli) { const [i, s] = icOlcek(r.cokgen); if (i && (!secilen || (s || 0) > enIyi)) { enIyi = s || 0; secilen = r; } }
        if (!secilen) throw new Dur("Robot izinli alanın dışında. Elle kurtarın", this.izinli.map(r => r.id));
        ekle(enIyi, secilen.id, `İzinli alanın kenarına yaklaşıyor: ${secilen.ad}`);
      }
      if (!sonuc.length) return [1, [], "Sınır yok"];
      sonuc.sort((a, b) => a[0] - b[0]);
      return [sonuc[0][0], tekil(sonuc.map(r => r[1])), sonuc[0][2]];
    }
    eklem(simdi, d, k) {
      const cikan = {}, kural = [], neden = [], p = this.profil;
      const olcum = nesne(d.eklemler) && zaman(d.eklem_t) && simdi - d.eklem_t >= -GELECEK_PAYI && simdi - d.eklem_t <= EKLEM_ESKIME ? d.eklemler : {};
      const gecen = this.sonEklemAn === null ? p.dongu : Math.min(2 * p.dongu, Math.max(0, simdi - this.sonEklemAn)), adim = p.azami_eklem_hizi * gecen;
      this.sonEklemAn = simdi;
      for (const [ad, hedef] of Object.entries(k.eklemler)) {
        if (!p.eklemler.includes(ad)) throw new Dur(`Bilinmeyen eklem: ${ad.slice(0, 40)}`);
        const simdiki = olcum[ad], onceki = this.sonEklem[ad], [alt, ust, id] = this.sinirlar[ad] || [-1e9, 1e9, []];
        if (!sonlu(simdiki)) { kural.push("_sistem"); neden.push(`${ad} açısı bilinmiyor, yerinde kalıyor`); if (onceki !== undefined) cikan[ad] = onceki; continue; }
        const bas = onceki !== undefined && Math.abs(onceki - simdiki) <= 15 ? onceki : simdiki, sik = Math.min(Math.max(hedef, alt), ust);
        if (sik !== hedef) { kural.push(...id); neden.push(`${ad} sınırda`); }
        const yeni = bas < alt ? (hedef > bas ? Math.min(hedef, ust) : bas) : bas > ust ? (hedef < bas ? Math.max(hedef, alt) : bas) : sik;
        let son = Math.min(Math.max(yeni, bas - adim), bas + adim);
        if (alt <= simdiki && simdiki <= ust) son = Math.min(Math.max(son, alt), ust);
        cikan[ad] = son;
      }
      Object.assign(this.sonEklem, cikan);
      return [cikan, tekil(kural), neden.join("; ")];
    }
  }

  /* ---- SHA-256 (tarayıcının şifreleme arayüzü her yerde açık olmadığı için burada) ---- */
  const K = [], H0 = [];
  for (let n = 2; K.length < 64; n++) {
    let asal = true;
    for (let i = 2; i * i <= n; i++) if (n % i === 0) { asal = false; break; }
    if (!asal) continue;
    const kes = x => ((x - Math.floor(x)) * 4294967296) | 0;
    if (H0.length < 8) H0.push(kes(Math.sqrt(n)));
    K.push(kes(Math.cbrt(n)));
  }
  function sha256(metin) {
    const b = new TextEncoder().encode(metin), n = b.length;
    const u = new Uint8Array(((n + 72) >> 6) << 6);
    u.set(b); u[n] = 0x80;
    const g = new DataView(u.buffer);
    g.setUint32(u.length - 8, Math.floor(n / 0x20000000)); g.setUint32(u.length - 4, (n << 3) >>> 0);
    const h = H0.slice(), w = new Int32Array(64), dn = (x, k) => (x >>> k) | (x << (32 - k));
    for (let o = 0; o < u.length; o += 64) {
      for (let i = 0; i < 16; i++) w[i] = g.getInt32(o + i * 4);
      for (let i = 16; i < 64; i++) {
        const p = w[i - 15], q = w[i - 2];
        w[i] = (w[i - 16] + (dn(p, 7) ^ dn(p, 18) ^ (p >>> 3)) + w[i - 7] + (dn(q, 17) ^ dn(q, 19) ^ (q >>> 10))) | 0;
      }
      let [A, B, C, D, E, F, G, I] = h;
      for (let i = 0; i < 64; i++) {
        const t1 = (I + (dn(E, 6) ^ dn(E, 11) ^ dn(E, 25)) + ((E & F) ^ (~E & G)) + K[i] + w[i]) | 0;
        const t2 = ((dn(A, 2) ^ dn(A, 13) ^ dn(A, 22)) + ((A & B) ^ (A & C) ^ (B & C))) | 0;
        I = G; G = F; F = E; E = (D + t1) | 0; D = C; C = B; B = A; A = (t1 + t2) | 0;
      }
      [A, B, C, D, E, F, G, I].forEach((z, i) => { h[i] = (h[i] + z) | 0; });
    }
    return h.map(z => (z >>> 0).toString(16).padStart(8, "0")).join("");
  }

  /* ---- olay kaydı: her satır bir öncekinin özetini taşır (biçim kayit.py ile aynı) ---- */
  const BAS = "0".repeat(64);
  function sade(v) {
    if (typeof v === "number") return Number.isFinite(v) ? Math.round(v * 1e4) / 1e4 + 0 : Number.isNaN(v) ? "nan" : v > 0 ? "inf" : "-inf";
    if (Array.isArray(v)) return v.map(sade);
    if (nesne(v)) return Object.fromEntries(Object.entries(v).map(([a, b]) => [a, sade(b)]));
    return v === undefined ? null : v;
  }
  function kanonik(o) {
    if (Array.isArray(o)) return "[" + o.map(kanonik).join(",") + "]";
    if (nesne(o)) return "{" + Object.keys(o).sort().map(a => JSON.stringify(a) + ":" + kanonik(o[a])).join(",") + "}";
    return JSON.stringify(o);
  }
  const ozetle = s => { const { ozet, ...gerisi } = s; return sha256(kanonik(gerisi)); };
  function satirYap(onceki, t, istenen, k, konum, tekrar, ek) {
    const s = sade({ t, karar: k.karar, kural: k.kural, neden: k.neden, istenen: { vx: istenen.vx, vy: istenen.vy, wz: istenen.wz }, uygulanan: { vx: k.vx, vy: k.vy, wz: k.wz }, konum, ...ek });
    if (tekrar) s.tekrar = tekrar;
    if (k.alarm) s.alarm = k.alarm;
    s.onceki_ozet = onceki ? onceki.ozet : BAS;
    s.ozet = ozetle(s);
    return s;
  }
  /* Sağlamsa -1, değilse ilk bozuk satırın sırası. Sondan silineni tek başına yakalayamaz. */
  function zincirBak(satirlar) {
    let o = BAS;
    for (let i = 0; i < satirlar.length; i++) {
      if (satirlar[i].onceki_ozet !== o || ozetle(satirlar[i]) !== satirlar[i].ozet) return i;
      o = satirlar[i].ozet;
    }
    return -1;
  }

  const disari = { PROFIL, INSAN_YARICAPI, Motor, dogrula, coz, sha256, satirYap, zincirBak, icinde, bolgeSinir, alan, basitMi, disbukeyOrtu };
  if (typeof module !== "undefined" && module.exports) module.exports = disari;
  else kok.RobotSiniri = disari;
})(typeof globalThis !== "undefined" ? globalThis : this);
