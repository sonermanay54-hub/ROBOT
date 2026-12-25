/* Taslak belgeyi kurar: kural dosyası + cevaplar -> tek parça, yazdırılabilir HTML.
   İlke: bilinmeyen her şey görünür boşluk olarak kalır; puan, karar, beyan ve imza asla doldurulmaz. */
(function (kok) {
  "use strict";
  const node = typeof module !== "undefined" && module.exports;
  const S = node ? require("./sorular.js") : kok.DosyaSorular, R = node ? require("../../uygulama/kaynak/karar.js") : kok.RobotSiniri, D = node ? require("./denetim.js") : kok.DosyaDenetim, tr = D.tr;
  const e = s => String(s).replace(/[&<>"']/g, x => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[x]);
  const BOS = (n = "") => `<span class="bos">${n || "Yazılmadı"}</span>`, CIZGI = '<span class="cizgi"></span>';

  function yaz(cev, k) { // cevabın belgedeki hali; yoksa görünür boşluk
    const v = S.cevap(cev, k), s = S.TABLO[k];
    if (v === null) return BOS();
    return e(s.tur === "sayi" ? `${tr(v, 2)} ${s.ek[2]}` : s.tur === "sec" ? s.ek[v] : s.tur === "cok" ? v.map(x => s.ek[x]).join(", ") : v);
  }
  const tablo = l => `<table class="bilgi">${l.map(([a, b]) => `<tr><th scope="row">${e(a)}</th><td>${b}</td></tr>`).join("")}</table>`;
  const cevapTablo = (cev, l) => tablo(l.map(k => [S.TABLO[k].ad, yaz(cev, k)]));

  /* ---- ölçekli plan ---- */
  const OLCEKLER = [10, 20, 25, 50, 75, 100, 125, 150, 200, 250, 500, 1000, 2000, 5000, 10000];
  const PLAN_STIL = `.zemin{fill:#fff}.izg{stroke:#e2e1dc;stroke-width:.2;fill:none}.duvar{stroke:#17181a;stroke-width:.9}.acik{stroke:#17181a;stroke-width:.5;stroke-dasharray:1 1.2}.izinli{fill:#1553c7;fill-opacity:.08;stroke:#1553c7;stroke-width:.6;stroke-dasharray:2.4 1.2}.yasakz{fill:#fff;fill-opacity:.75}.yasak{stroke:#b3131d;stroke-width:.6}.bariyerd{fill:none;stroke:#fff;stroke-width:2}.bariyer{fill:none;stroke:#17181a;stroke-width:1.5}.bariyeri{fill:none;stroke:#fff;stroke-width:.5}.cikis{stroke:#0b7a3b;stroke-width:2.2}text{font-family:Barlow,BarlowExt,system-ui,sans-serif;font-weight:700;font-size:3.1px;text-anchor:middle;fill:#17181a}.kor{font-weight:500;fill:#44464a}.cy{fill:#0b7a3b}.hat{stroke:#fff;stroke-width:1;stroke-linejoin:round}.cy[text-anchor=start]{text-anchor:start}.cy[text-anchor=end]{text-anchor:end}.et circle{fill:#fff;stroke:#17181a;stroke-width:.35}.im rect{fill:#17181a;stroke:#fff;stroke-width:.4}.im text{fill:#fff;font-size:3.5px}.cubuk path{stroke:#17181a;stroke-width:.5;fill:none}.ol{text-anchor:end}`; // SVG'nin içinde durur: PDF araçları dış stili SVG'ye uygulamıyor
  const SIMGE = { gorevli: "G", seyirci: "S", durdurma: "D", yangin: "Y", sarj: "Ş" };
  function plan(kural, cev, sonuc) {
    const m = kural.mekan, W = 166, H = 150, olcek = OLCEKLER.find(o => m.genislik * 1000 / o <= W && m.derinlik * 1000 / o <= H) ?? 10000, k = 1000 / olcek;
    const w = m.genislik * k, h = m.derinlik * k, X = x => +(x * k).toFixed(2), Y = y => +(h - y * k).toFixed(2), P = c => c.map(p => `${X(p[0])},${Y(p[1])}`).join(" ");
    const et = kural.kurallar.filter(r => r.etkin && r.cokgen), acik = S.cevap(cev, "koridor") ?? [], pl = cev.plan ?? {}, s = [];
    const adim = [0.5, 1, 2, 5, 10, 20, 50, 100].find(a => a * k >= 7) ?? 100;
    for (let x = adim; x < m.genislik - 1e-9; x += adim) s.push(`<path class="izg" d="M${X(x)} 0V${h}"/>`);
    for (let y = adim; y < m.derinlik - 1e-9; y += adim) s.push(`<path class="izg" d="M0 ${Y(y)}H${w}"/>`);
    const etiket = [], ort = (c, ic) => { // alanın içinde kalan bir yazı yeri
      const xs = c.map(p => p[0]), ys = c.map(p => p[1]), iy = Math.min(...xs), ay = Math.min(...ys), ax = Math.max(...xs), by = Math.max(...ys), ad = [];
      for (let i = 1; i < 12; i++) for (let j = 11; j > 0; j--) { const q = [iy + (ax - iy) * i / 12, ay + (by - ay) * j / 12]; if (ic(q, c)) ad.push([q, Math.abs(i - 6) + (11 - j) * .6]); }
      return (ad.sort((a, b) => a[1] - b[1])[0] ?? [[(iy + ax) / 2, (ay + by) / 2]])[0]; };
    const alanlar = [...et.filter(r => r.tur === "izinli_alan"), ...et.filter(r => r.tur === "yasak_alan")];
    alanlar.forEach((r, i) => { const y = r.tur === "yasak_alan", c = r.cokgen; s.push(y ? `<polygon class="yasakz" points="${P(c)}"/><polygon fill="url(#tarama)" class="yasak" points="${P(c)}"/>` : `<polygon class="izinli" points="${P(c)}"/>`); const q = ort(c, (t, z) => R.icinde(t, z) && (y || !et.some(u => u.tur === "yasak_alan" && R.icinde(t, u.cokgen)))); etiket.push(`<g class="et"><circle cx="${X(q[0])}" cy="${Y(q[1])}" r="2.6"/><text x="${X(q[0])}" y="${Y(q[1]) + 1.1}">${i + 1}</text></g>`); });
    const kn = { alt: [0, h, w, h], ust: [0, 0, w, 0], sol: [0, 0, 0, h], sag: [w, 0, w, h] };
    for (const [a, q] of Object.entries(kn)) s.push(`<line class="${acik.includes(a) ? "acik" : "duvar"}" x1="${q[0]}" y1="${q[1]}" x2="${q[2]}" y2="${q[3]}"/>`);
    const ky = { alt: [w / 2, h + 5, 0], ust: [w / 2, -3, 0], sol: [-3, h / 2, -90], sag: [w + 5, h / 2, -90] };
    for (const a of acik) s.push(`<text class="kor" transform="translate(${ky[a][0]} ${ky[a][1]}) rotate(${ky[a][2]})">koridor</text>`);
    for (const c of pl.bariyer ?? []) s.push(`<polyline class="bariyerd" points="${P(c)}"/><polyline class="bariyer" points="${P(c)}"/><polyline class="bariyeri" points="${P(c)}"/>`);
    (pl.cikis ?? []).forEach((q, i) => { const d = [["alt", q.y], ["sag", m.genislik - q.x], ["ust", m.derinlik - q.y], ["sol", q.x]].sort((a, b) => Math.abs(a[1]) - Math.abs(b[1]))[0][0], yatay = d === "alt" || d === "ust", y2 = q.en / 2;
      const a = yatay ? [Math.max(0, q.x - y2), q.y, Math.min(m.genislik, q.x + y2), q.y] : [q.x, Math.max(0, q.y - y2), q.x, Math.min(m.derinlik, q.y + y2)];
      s.push(`<line class="cikis" x1="${X(a[0])}" y1="${Y(a[1])}" x2="${X(a[2])}" y2="${Y(a[3])}"/>`);
      const t = { alt: [0, -2.4], ust: [0, 4.6], sol: [2, 1], sag: [-2, 1] }[d]; const yz = snf => `<text class="${snf}" text-anchor="${d === "sol" ? "start" : d === "sag" ? "end" : "middle"}" x="${X(q.x) + t[0]}" y="${Y(q.y) + t[1]}">ÇIKIŞ${(pl.cikis.length > 1) ? " " + (i + 1) : ""}</text>`; etiket.push(yz("cy hat") + yz("cy")); });
    for (const [a, sim] of Object.entries(SIMGE)) for (const p of pl[a] ?? []) etiket.push(`<g class="im ${a}"><rect x="${X(p[0]) - 2.7}" y="${Y(p[1]) - 2.7}" width="5.4" height="5.4" rx="1"/><text x="${X(p[0])}" y="${Y(p[1]) + 1.25}">${sim}</text></g>`);
    const cb = [1, 2, 5, 10, 20, 50, 100, 200].filter(b => b * k <= 50).pop() ?? 0.5, sl = 8, us = 6, tw = w + sl * 2, th = h + us + 20;
    const svg = `<svg class="plan" style="width:${tw.toFixed(1)}mm;height:${th.toFixed(1)}mm" viewBox="${-sl} ${-us} ${tw} ${th}" role="img" aria-label="Standın ölçekli planı"><style>${PLAN_STIL}</style><defs><pattern id="tarama" width="2.4" height="2.4" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width=".8" height="2.4" fill="#b3131d"/></pattern></defs><rect width="${w}" height="${h}" class="zemin"/>${s.join("")}${etiket.join("")}
<g class="cubuk"><path d="M0 ${h + 11}h${cb * k}m0 -1.2v2.4M0 ${h + 9.8}v2.4"/><text x="0" y="${h + 9}">0</text><text x="${cb * k}" y="${h + 9}">${tr(cb)} m</text></g><text class="ol" x="${w}" y="${h + 9.2}">1:${olcek}</text><text class="ol" x="${w}" y="${h + 12.8}">en ${tr(m.genislik, 2)} m, boy ${tr(m.derinlik, 2)} m</text></svg>`;
    const lej = [...alanlar.map((r, i) => [`<b class="no">${i + 1}</b>`, `${e(r.ad)} <small>(${r.tur === "yasak_alan" ? "robota yasak alan, taralı" : "robotun izinli alanı, kesik çizgi"})</small>`]),
      ...((pl.bariyer ?? []).length ? [['<i class="lb"></i>', "Bariyer"]] : []), ...((pl.cikis ?? []).length ? [['<i class="lc"></i>', `Çıkış <small>(${pl.cikis.map(q => tr(q.en, 2) + " m").join(", ")})</small>`]] : []),
      ...Object.entries(SIMGE).filter(([a]) => (pl[a] ?? []).length).map(([a, x]) => [`<b class="kare">${x}</b>`, S.ISARETLER[a]])];
    return { svg, olcek, k, sl, us, tw, th, h, lejant: `<ul class="lejant">${lej.map(([a, b]) => `<li>${a}<span>${b}</span></li>`).join("")}</ul>`, izgaraM: adim };
  }

  /* ---- sınırların anlatımı ---- hep istek olarak yazılır, olmuş gibi değil */
  function kuralYazi(k) {
    switch (k.tur) {
      case "yasak_alan": return "Robot bu alana girmemeli.";
      case "izinli_alan": return "Robot yalnız bu alanda gezmeli.";
      case "hiz_siniri": return `Hızı en çok ${tr(k.azami_hiz, 2)} m/s olmalı.`;
      case "insan_mesafesi": return `İnsana ${tr(k.yavasla, 2)} m kala yavaşlamalı, ${tr(k.dur, 2)} m kala durmalı.`;
      case "saat": return `${k.baslangic} ile ${k.bitis} arasında hareket etmemeli.`;
      case "eklem_siniri": return `${e(k.eklem)} eklemi ${tr(k.en_az)}° ile ${tr(k.en_cok)}° arasında kalmalı.`;
      case "sorumlu_baglantisi": return `Sorumlunun telefonundan ${tr(k.en_cok_sessizlik, 1)} saniye ses gelmezse durmalı, sorumlu onaylamadan yeniden başlamamalı.`;
      default: return "Bu sınırın anlatımı araçta yok; kural dosyasına bakın.";
    }
  }
  const GEREK = { yasak_alan: "Robotun konumu sürekli ölçülmeli", izinli_alan: "Robotun konumu sürekli ölçülmeli", hiz_siniri: "Komutlar bu katmandan geçmeli", insan_mesafesi: "İnsanları gören algılayıcı gerekir", saat: "Komutlar bu katmandan geçmeli", eklem_siniri: "Eklem açısı ölçülmeli", sorumlu_baglantisi: "Sürekli “buradayım” diyen telefon uygulaması gerekir; henüz yapılmadı" };

  /* ---- tehlikeler ----  g: "evet" | "bilinmiyor" (cevap yok, geçerli sayılır) | false (cevaba göre yok) */
  function tehlikeler(kural, cev, sonuc) {
    const c = k => S.cevap(cev, k), har = c("hareket"), var_ = x => har === null ? "bilinmiyor" : har.includes(x) ? "evet" : false, et = kural.kurallar.filter(k => k.etkin);
    const birles = (...l) => l.includes("evet") ? "evet" : l.includes("bilinmiyor") ? "bilinmiyor" : false, sec = (k, v) => c(k) === null ? "bilinmiyor" : v.includes(c(k)) ? "evet" : false;
    const des = (...t) => et.filter(k => t.includes(k.tur)).map(k => `${e(k.ad)}: ${kuralYazi(k)}`), o = sonuc.olcu, say = k => (cev.plan?.[k] ?? []).length;
    const sec2 = k => c(k) === null ? null : S.TABLO[k].ek[c(k)], sinirVar = et.some(k => k.cokgen), mesafeVar = et.some(k => k.tur === "insan_mesafesi");
    const duser = c("durdur_etki") !== "donar";
    return [
      { ad: "Yürüyen robotun insana çarpması veya ezmesi", g: birles(var_("yuru"), var_("dans"), var_("tasi")), kim: "Ziyaretçi, görevli, komşu stant", bil: [], kont: ["Robot bariyere dayandığında bariyer yerinde kalıyor mu? Görevli içeri nereden giriyor?", "Durma mesafesi: en yüksek hızda acil durdurmadan sonra kaç metre gidiyor? Boş alanda ölçülüp yazılmalı."], des: des("izinli_alan", "yasak_alan", "hiz_siniri", "insan_mesafesi"), kalan: sinirVar ? "Yazılım veya konum ölçümü bozulursa robot alanından çıkabilir. Onu durduracak olan bariyer ve görevlidir." : null },
      { ad: "Kol veya bacakla vurma", g: birles(var_("kol"), var_("dans"), var_("yuru")), kim: "Robota yaklaşan ziyaretçi, görevli", bil: [["Yazılan en uzak uzanma", o.uzanma === null ? null : `${tr(o.uzanma, 2)} m${o.eksikUzuv ? " (kol veya bacaktan biri yazılmadı, gerçek değer daha büyük olabilir)" : ""}`], ["Kaynağı", sec2("uzanma_kaynak")]], kont: ["Her hareket gerçek robotta yavaşça denenip en uzak noktası ölçüldü mü?", "Hareket başlamadan önce çevrenin boş olduğuna kim bakıyor?"], des: des("eklem_siniri", "insan_mesafesi"), kalan: sinirVar ? "Çizilen alan sınırları robotun gövdesini tutar, kolunu ve bacağını tutmaz." : null },
      { ad: "Robotun devrilmesi", g: "evet", kim: "Yanındaki herkes, özellikle çocuk", bil: [["Durdurunca", sec2("durdur_etki")], ["Zemin", c("zemin") === null ? null : e(c("zemin"))], ["Boyundan hesaplanan düşme erişimi", o.devrilme === null ? null : `Robot izinli alanının kenarındayken alanın en az yaklaşık ${tr(o.devrilme, 2)} m dışı (kollar ve sendeleme hariç)`]], kont: ["Zemin düz, sert ve kaymaz mı? Halı kenarı, kablo ve basamak var mı?", ...(duser ? ["Durdurma robotu düşürebilir. İnsanlar gösteri boyunca düşme mesafesinin dışında nasıl tutulacak?"] : [])], des: [], kalan: "Ani güç kesilmesi iki ayaklı robotu devirebilir." },
      { ad: "Eklemlere parmak, saç veya giysi sıkışması", g: "evet", kim: "Robota dokunan ziyaretçi, robotu kuran görevli", bil: [["Ziyaretçi teması", c("temas") === null ? null : c("temas") === "evet" ? "Var" : "Yok"]], kont: ["Sıkışma noktaları kılavuzdan bulunup işaretlendi mi?"], des: [], kalan: null },
      { ad: "Çocuğun robota koşması veya bariyeri aşması", g: sec("cocuk", ["evet"]), kim: "Çocuk ziyaretçi", bil: [], kont: ["Bariyerin altından ve arasından çocuk geçebilir mi, üstüne tırmanabilir mi?", "Çocuk yaklaştığında gösteriyi kim durduruyor?", "Kılavuzda çocuk ve yaş uyarısı var mı?"], des: des("insan_mesafesi"), kalan: mesafeVar ? "İnsan algılayıcı kısa boylu, çömelmiş veya kalabalıkta kalan çocuğu kaçırabilir." : null },
      { ad: "Tokalaşma, sarılma veya fotoğraf sırasında yaralanma", g: sec("temas", ["evet"]), kim: "Dokunan ziyaretçi, özellikle çocuk", bil: [], kont: ["Üretici insanla temasa izin veriyor mu? Kılavuzdaki sayfa yazılmalı.", "Robotun uyguladığı kuvvet ölçüldü mü?", "Robot o anda devrilirse ziyaretçi altında kalır mı?", "Yaş sınırı, tek tek alma ve durdurmayı elinde tutan kişi belli mi?"], des: [], kalan: null },
      { ad: "Taşınan eşyanın düşmesi", g: var_("tasi"), kim: "Ziyaretçi, görevli", bil: [], kont: ["Taşınan şeyin ağırlığı üreticinin sınırının altında mı?", "Sıcak, kırılacak veya sivri şey taşınıyor mu?"], des: [], kalan: null },
      { ad: "Bağlantı kopması, yanlış komut veya yazılımın kilitlenmesi", g: "evet", kim: "Robotun yakınındaki herkes", bil: [["Yönetim", sec2("kontrol")], ["Kumandadan bağımsız ikinci durdurma yolu", null]], kont: ["Kumandanın veya ağın bağlantısı koparsa robot ne yapıyor? Açılıştan önce denenmeli.", "Salonun kablosuz ağ kuralı robotun bağlantısına izin veriyor mu?"], des: et.length ? ["Eski veya eksik veri gelirse sınır katmanı dur komutu vermeli."] : [], kalan: "Robotun kendi içinde verdiği kararları dışarıdaki bir katman göremez ve durduramayabilir." },
      { ad: "Robotu yetkisiz birinin çalıştırması", g: "evet", kim: "Ziyaretçi, gece çalışanları", bil: [], kont: ["Mola ve gece boyunca robot kapalı ve kilitli, kumanda görevlide mi?"], des: des("saat"), kalan: et.some(k => k.tur === "saat") ? "Saat sınırı robotu kapatmaz ve kilitlemez." : null },
      { ad: "Pilin ısınması, dumanı veya yangını", g: "evet", kim: "Salondaki herkes", bil: [["Pil", c("pil") === null ? null : e(c("pil"))], ["Şarj", sec2("sarj")], ["Yangın tüpü", say("yangin") ? "Planda işaretli" : null]], kont: ["Pil türüne uygun söndürme yöntemi uzmana veya itfaiyeye soruldu mu?", "Pil kaç dakika yetiyor, gün içinde kaç kez ve nerede değişecek?", "Şarj sırasında başında biri var mı? Gece şarj edilecek mi? Hasarlı pil nereye konacak?"], des: [], kalan: null },
      { ad: "Kalabalığın yığılması ve koridorun tıkanması", g: "evet", kim: "Ziyaretçi, komşu stant", bil: [["Seyircinin yeri", say("seyirci") ? "Planda işaretli" : null], ["Seyirci alanı ve en çok kişi", null]], kont: ["Seyirci standın içinde mi duruyor, koridorda mı?", "Kalabalık artınca gösteriyi kim, nasıl bitiriyor?"], des: [], kalan: null },
      { ad: "Çıkış yolunun kapanması", g: "evet", kim: "Stanttaki ve komşu stanttaki herkes", bil: [["Planda çıkış", say("cikis") ? `${say("cikis")} çıkış işaretli` : null], ...o.yollar.map(y => [`${y.ad} ile çıkış arası`, y.en === null ? "En dar yeri 0,1 m'den az" : `En dar yeri yaklaşık ${tr(y.en)} m${y.en >= 5 ? " veya fazla" : ""} (plandan ölçüldü, seyirci yokken)`])], kont: ["Çıkış genişliği salonun yangın kurallarına uyuyor mu? Organizatöre sorulmalı.", "Seyirci yerindeyken ve robot devrilmişken yol açık kalıyor mu?"], des: [], kalan: et.length ? "Dur komutu robotu olduğu yerde bırakır; robot çıkışın önünde de kalabilir." : null },
      { ad: "Kablo, bariyer ayağı veya platforma takılıp düşme", g: "evet", kim: "Ziyaretçi, görevli", bil: [], kont: ["Kablolar kapatıldı mı, platform kenarı belli mi?"], des: [], kalan: null },
      { ad: "Taşıma, kurulum ve söküm sırasında yaralanma", g: "evet", kim: "Görevli, kurulum ekibi", bil: [["Ağırlık", c("kilo") === null ? null : `${tr(c("kilo"))} kg`]], kont: ["Robot kaç kişiyle, hangi araçla kaldırılıyor?", "Kurulumda robot kapalı mı, kılavuz pil için ne diyor?"], des: [], kalan: null }];
  }

  const KONTROL = ["Bariyer plandaki yerinde, sağlam, arasından ve altından geçilmiyor", "Robotun alanı, çıkışlar ve yangın tüpünün önü boş", "Robot kapalıyken gövde, eklem ve kablolarda gözle görülür hasar yok", "Pil sağlam: şişme, ısınma, koku yok", "Acil durdurma ve ikinci durdurma yolu çevre boşken denendi", "Bağlantı kesilince robotun ne yaptığı denendi", "Sınırlar bu robotta denendi (yalnız gerçekten bağlıysa)", "Görevliler yerinde: durduran ve insanları yönlendiren belli", "Mola sırası ve yedek görevli belli, kumanda görevlide", "Kılavuz, acil durum sayfası ve telefonlar stantta"];

  function belge(kural, cev, ek = {}) {
    const sonuc = D.denetle(kural, cev), c = k => S.cevap(cev, k), o = sonuc.olcu, once = sonuc.bulgular.filter(b => b.derece === "once"), bak = sonuc.bulgular.filter(b => b.derece === "bak");
    const p = plan(kural, cev, sonuc), et = kural.kurallar.filter(k => k.etkin), teh = tehlikeler(kural, cev, sonuc), gecerli = teh.filter(t => t.g), yok = teh.filter(t => !t.g);
    const sinirDurum = c("sinir"), ornek = cev.ornek === true;
    const sinirNot = sinirDurum === "robotta" ? "Bu robotta denendiği yazıldı. Deneme kaydı uzmana gösterilmeli." : sinirDurum === "benzetim" ? "Yalnız bilgisayarda denendi; bu robotta çalıştığı gösterilmedi. Yok sayın." : sinirDurum === "plan" ? "Yalnız planda var, robotta çalışmıyor. Önlem değildir, yok sayın." : "Bu robotta çalışıp çalışmadığı yazılmadı. Yok sayın.";
    const TASLAK = `<b>TASLAK.</b> Yetkili ekip tamamlayıp imzalamadan bu dosyayla robot çalıştırılamaz.${ornek ? " <b>ÖRNEK, firma ve fuar hayalidir.</b>" : ""}`;
    const maddeler = l => `<ol class="bulgu">${l.map(b => `<li>${e(b.metin)}</li>`).join("")}</ol>`;

    const satir = (a, b) => `<tr><th scope="row">${a}</th><td>${b}</td></tr>`;
    const teHtml = gecerli.map((t, i) => `<section class="teh"><h3><span>T${i + 1}</span> ${e(t.ad)}</h3>
<table class="bilgi dar">${satir("Kim zarar görebilir", e(t.kim) + (t.g === "bilinmiyor" ? '<br><span class="bos">İlgili soru cevaplanmadı, geçerli sayıldı</span>' : ""))}${t.bil.length ? satir("Yazılanlar", t.bil.map(([a, b]) => `${e(a)}: ${b === null ? BOS() : b}`).join("<br>")) : ""}
${satir("Kontrol edilecek", `<ul>${t.kont.map(x => `<li>${e(x)}</li>`).join("")}</ul>`)}${t.des.length ? satir("Yazılım desteği", `<b>${e(sinirNot)}</b><br>${t.des.join("<br>")}`) : ""}${t.kalan ? satir("Açıkta kalan", e(t.kalan)) : ""}</table>
<table class="uzman"><tr><th>Olasılık</th><th>Şiddet</th><th>Risk</th><th class="gen">Alınacak önlem</th><th>Sorumlu, tarih</th><th>Önlemden sonraki risk</th></tr><tr><td></td><td></td><td></td><td></td><td></td><td></td></tr></table></section>`).join("");

    const SOR = '<span class="bos">Sorulmalı</span>';
    const belgeler = [
      ["Organizatörün veya mekânın yazılı ön onayı", "Organizatörden", SOR],
      ["Etkinliğin ve robotun tanımı", "Bölüm 1 ve 3", sonuc.bos.length ? "Eksikleri var" : "Yazıldı"],
      ["Robotun yerini gösteren plan", "Bölüm 2", sonuc.planSorunu ? "Planda çözülecek sorun var" : "Çizildi"],
      ["CE uygunluk beyanı veya güvenlik gerekçesi", "Üreticiden", c("ce") === "var" ? "Var denmiş, eklenmedi" : c("ce") === "yok" ? "Yok" : BOS()],
      ["Acil durdurma ve sensör belgesi", "Üreticiden", c("kilavuz") === "var" ? "Kılavuz var denmiş; içinde bu bilgi var mı, bakılmalı" : BOS()],
      ["Risk değerlendirmesi", "Bölüm 5'i yetkili ekip tamamlar", "Yapılmadı"],
      ["Görevlilerin eğitim kaydı", "Firmadan", c("gorevli_egitim") === "kayitli" ? "Var denmiş, eklenmedi" : c("gorevli_egitim") === null ? BOS() : "Yok"],
      ["Üçüncü kişi sorumluluk sigortası", "Sigortacıdan", c("sigorta") === "var" ? "Var denmiş, eklenmedi" : c("sigorta") === "yok" ? "Yok" : BOS()]];

    const enAz = v => v === null || v === undefined ? BOS("Hesaplanamadı") : `En az yaklaşık ${tr(v, 2)} m`, hedef = o.uzanma === null ? null : Math.max(0, o.uzanma - D.GOVDE), boyD = c("boy") === null ? null : Math.max(0, c("boy") - D.GOVDE);
    const sabit = c("bariyer_tur") === "sabit", bariyersiz = '<span class="bos">Sabit bariyer yok, durduran bir şey yok</span>';
    const B = [];
    B.push(`<h1>Robot gösterisi güvenlik dosyası</h1><p class="alt">${c("etk_ad") !== null ? e(c("etk_ad")) : BOS("Etkinlik yazılmadı")}, ${c("firma") !== null ? e(c("firma")) : BOS("firma yazılmadı")}, ${c("model") !== null ? e(c("model")) : BOS("robot yazılmadı")}</p>
<div class="durum"><p><b>${once.length ? `Bu haliyle gönderilmeye hazır değil: ${once.length} sorun çözülmeli${sonuc.bos.length ? `, ${sonuc.bos.length} bilgi eksik` : ""}.` : sonuc.bos.length ? `Bu haliyle gönderilmeye hazır değil: ${sonuc.bos.length} bilgi eksik.` : "Bilgiler dolu ve araç planda ölçü sorunu bulmadı. Bu, güvenli demek değildir."}</b> Bu dosya tamamlanmış bir risk değerlendirmesi değildir. Risk puanları, uygunluk beyanı ve imzalar bilerek boştur.</p></div>
${once.length ? `<h2 class="kucuk">Önce çözülecekler</h2>${maddeler(once)}` : ""}${bak.length ? `<h2 class="kucuk">Kontrol edilecekler</h2>${maddeler(bak)}` : ""}
${sonuc.bos.length ? `<h2 class="kucuk">Eksik bilgiler</h2><p class="eksik">${sonuc.bos.map(x => `<span>${e(x)}</span>`).join("")}</p>` : ""}
<h2 class="kucuk">Bu dosya nasıl hazırlandı?</h2><p>Plan ve sınırlar kural dosyasından, diğer bilgiler sergileyenin cevaplarından alındı; araç bunların doğruluğunu bilemez. Önce bariyer, uzaklık ve görevli gelir. "Yazılım desteği" sertifikasız bir prototipin sınırlarıdır ve bunların yerine geçmez.${ek.ozet ? ` <small class="iz">Kural dosyasının özeti (sha256): ${e(ek.ozet)}</small>` : ""}</p>`);
    B.push(`<div class="tut"><h2>1. Etkinlik ve sorumlular</h2>${cevapTablo(cev, ["etk_ad", "etk_yer", "stand_no", "tarih", "gosteri_bas", "gosteri_bit", "org_irtibat", "salon_acil", "firma", "sorumlu", "sorumlu_tel", "sigorta"])}</div>`);
    B.push(`<h2>2. Yerleşim planı</h2><div class="planp">${p.svg}</div>${p.lejant}<p><small>Ölçek yalnız %100 boyutta yazdırılırsa doğrudur; ölçek çubuğunu cetvelle kontrol edin. Izgara aralığı ${tr(p.izgaraM)} m. Koridorun, komşu stantların ve salonun yangın çıkışlarının yeri bu planda yok; organizatörün salon planına bakın.</small></p>
${tablo([["Mekân", `${e(kural.mekan.ad)}, ${tr(kural.mekan.genislik, 2)} × ${tr(kural.mekan.derinlik, 2)} m`], ["Robotun gezebildiği yer", `${tr(o.robotM2)} m², standın %${Math.round(o.robotM2 / o.standM2 * 100)}'i`.replace(/%(\d+)'i$/, "yüzde $1 kadarı")], ["Koridora açık kenarlar", yaz(cev, "koridor")], ["Bariyer", yaz(cev, "bariyer_tur") + (c("bariyer_tur") === "sabit" ? `, yükseklik: ${yaz(cev, "bariyer_boy")}` : "")], ["Bariyerin robot alanına uzaklığı", o.bariyerUzak === null ? BOS("Ölçülemedi") : `En yakın yerde ${tr(o.bariyerUzak, 2)} m`], ["Zemin", yaz(cev, "zemin")]])}
<div class="tut"><h3>Robot nereye erişebilir?</h3><table class="liste"><thead><tr><th></th><th>Yazılım çalışırsa, izinli alanın dışına</th><th>Yazılım çalışmazsa, dayandığı bariyerin ötesine</th></tr></thead><tbody>
<tr><td>Kol veya bacak</td><td>${enAz(o.tasma)}</td><td>${sabit ? enAz(hedef) : bariyersiz}</td></tr><tr><td>Devrilirse</td><td>${enAz(o.devrilme)}</td><td>${sabit ? enAz(boyD) : bariyersiz}</td></tr></tbody></table>
<p><small>Yazılan boy ve uzanmadan hesaplandı; kollar, sendeleme ve bariyerin yüksekliği hesaba katılmadı. Varsayım: gövde yarıçapı ${tr(D.GOVDE, 2)} m, alan kenarına bırakılan pay ${tr(D.PAY, 2)} m. Bariyer ikinci sütuna göre seçilmeli. Kesin değerler gerçek robotta ölçülmeli.</small></p></div>`);
    B.push(`<div class="tut"><h2>3. Robot, görevli ve seyirci</h2>${cevapTablo(cev, ["model", "seri", "boy", "kilo", "hiz", "kol", "bacak", "uzanma_kaynak", "hareket", "kontrol", "durdur_var", "durdur_etki", "ce", "kilavuz", "pil", "sarj", "gorevli_sayi", "gorevli_ad", "gorevli_egitim", "cocuk", "temas"])}</div>`);
    B.push(`<div class="tut"><h2>4. Robota konan sınırlar</h2><p><b>${e(sinirNot)}</b> Sınırlar, komutu robota gitmeden önce kısıtlayan sertifikasız bir prototiptir.</p>${et.length ? `<table class="liste"><thead><tr><th>Sınır</th><th>Ne yapması isteniyor</th><th>Çalışması için</th></tr></thead><tbody>${et.map(k => `<tr><td>${e(k.ad)}</td><td>${kuralYazi(k)}</td><td>${e(GEREK[k.tur] ?? "Yazılmadı")}</td></tr>`).join("")}</tbody></table>` : `<p>${BOS("Açık olan sınır yok")}</p>`}</div>`);
    B.push(`<div class="tut"><h2>5. Tehlikeler</h2><p>Liste başlangıç içindir, tam değildir. Uzman ekler, çıkarır ve alttaki boş satırları kendi yöntemiyle doldurur. Yazılım sınırları devrilme, sıkışma, düşen eşya, pil, kalabalık, takılma ve kurulum tehlikelerini azaltmaz.</p>
<h3>Bütün tehlikeler için yazılan ortak önlemler</h3>${tablo([["Bariyer", yaz(cev, "bariyer_tur") + (c("bariyer_boy") !== null ? `, ${yaz(cev, "bariyer_boy")} yüksek` : "")], ["Görevli", `${yaz(cev, "gorevli_sayi")}, eğitim: ${yaz(cev, "gorevli_egitim")}`], ["Acil durdurma", yaz(cev, "durdur_var")]])}</div>${teHtml}${yok.length ? `<p><b>Cevaplara göre listeye alınmayanlar:</b> ${yok.map(t => e(t.ad)).join("; ")}. Program değişirse geri eklenmeli.</p>` : ""}
<section class="teh"><h3>Uzmanın ekleyeceği tehlikeler</h3><table class="uzman uzun"><tr><th class="gen">Tehlike</th><th>Olasılık</th><th>Şiddet</th><th>Risk</th><th class="gen">Alınacak önlem</th><th>Sorumlu, tarih</th></tr>${"<tr><td></td><td></td><td></td><td></td><td></td><td></td></tr>".repeat(3)}</table></section>`);
    B.push(`<div class="tut"><h2>6. Bu dosyanın kapsamadıkları</h2><ul><li>Standın kendisinin sağlamlığı, elektrik projesi ve yangın güvenliği</li><li>Siber güvenlik</li><li>Robot kamerasının topladığı kişisel veriler ve çocuk görüntüleri; firmanın kişisel veri sorumlusuna sorulmalı</li><li>Salonun acil durum planı; bu dosya onun yerine geçmez</li><li>Robotun makine mevzuatına uygunluğu; bunu üretici beyan eder</li></ul></div>`);
    B.push(`<div class="sayfa"><h2>7. Acil durumda ne yapılacak?</h2><p>Uzman onaylamadan stanta asılmaz. Sıra genel bilgiyle yazıldı; uzman, robotun kılavuzuna ve salonun planına göre düzeltir. Robotla ilgisi olmayan alarmda da gösteri durur ve salon görevlisinin sözüne uyulur.</p>
<ol class="adim"><li><b>Robotu hemen durdur, aynı anda insanları uzaklaştır.</b> İki görevli varsa biri durdurur, öteki uzaklaştırır. Robot birine çarpıyorsa veya biri sıkıştıysa beklemeden durdur. Durdurma yeri: ${yaz(cev, "durdur_var")}. Durunca: ${yaz(cev, "durdur_etki")}.</li>
<li><b>Durmuyorsa yaklaşma.</b> Alanı boş tut ve ikinci durdurma yolunu kullan: ${BOS()}</li>
<li><b>Düşen veya hareket eden robotu tutma.</b></li>
<li><b>Yaralı varsa 112'yi ara.</b> Salonun ilk yardım ekibine de haber ver; salon, stant ve kapı numarasını söyle.</li>
<li><b>Robotu yeniden çalıştırma.</b> Duman, koku, ısınma, şişme veya darbe varsa robota ve pile dokunma. Yaralanma olduysa kurtarma dışında robotu yerinden oynatma. Bunlar yoksa eğitimli görevli robotu kılavuza göre kapatır.</li>
<li><b>Yaz ve bildir.</b> Saati, yeri ve olanı not et, varsa olay kaydını sakla, organizatöre bildir.</li></ol>
<div class="durum"><p><b>Duman, tıslama veya yanık kokusu varsa sırayı bekleme.</b> Herkesi uzaklaştır, dumanı soluma, yangın düğmesine bas, salon güvenliğini ve 112'yi ara. Pile dokunma, taşıma. Söndü sanılan pil yeniden alevlenebilir; itfaiye izin vermeden yaklaşma.</p></div>
${tablo([["Robotu durduracak kişi", CIZGI], ["İnsanları uzaklaştıracak kişi", CIZGI], ["Robotun altında kalan nasıl kurtarılır (uzman yazar)", CIZGI], ["Pil için söndürme yöntemi (uzman yazar)", CIZGI], ["Toplanma yeri", CIZGI], ["Sorumlu ve telefonu", `${yaz(cev, "sorumlu")}, ${yaz(cev, "sorumlu_tel")}`], ["Salonun acil telefonu", yaz(cev, "salon_acil")], ["Organizatör", yaz(cev, "org_irtibat")]])}</div>`);
    B.push(`<div class="sayfa"><h2>8. Her gün açılmadan önce</h2><table class="liste kontrol"><thead><tr><th>Kontrol (tarihi sütun başına yazın)</th><th></th><th></th><th></th><th></th></tr></thead><tbody>${KONTROL.map(k => `<tr><td>${e(k)}</td>${"<td></td>".repeat(4)}</tr>`).join("")}<tr class="son"><td><b>Kontrol eden, saat</b></td>${"<td></td>".repeat(4)}</tr></tbody></table><p>Bir satır bile olumsuzsa robot çalıştırılmaz.</p></div>`);
    B.push(`<div class="tut"><h2>9. Organizatörün isteyebileceği belgeler</h2><p>Liste MWC Doha 2026'nın robot kurallarından ve başka fuarların makine kurallarından çıkarıldı; sigorta ve eğitim kaydını biz ekledik. Türkiye'de robota özel bir fuar listesi bulunamadı. Etkinlik fuarda değilse mekân yönetiminin kuralları ayrıca sorulmalı.</p><table class="liste"><thead><tr><th>Belge</th><th>Nereden</th><th>Durum</th></tr></thead><tbody>${belgeler.map(([a, b, d]) => `<tr><td>${e(a)}</td><td>${e(b)}</td><td>${d}</td></tr>`).join("")}</tbody></table></div>`);
    B.push(`<div class="tut"><h2>10. Risk değerlendirmesini yapanlar</h2><p>Bu bölümü araç doldurmaz. Türkiye'de çalışanı olan işyerinde değerlendirmeyi işverenin kurduğu ekip yapar; ekipte iş güvenliği uzmanı da olur. Yapanlar her sayfayı paraflar, son sayfayı imzalar (Risk Değerlendirmesi Yönetmeliği, md. 6 ve 11). Bu kurallar çalışanları korur ve ziyaretçiyi açıkça anmaz; ziyaretçi riskini uzman ve organizatör ayrıca ele almalı.</p>
<table class="uzman uzun"><tr><th class="gen">Ad soyad</th><th class="gen">Görevi</th><th>Belge no</th><th class="orta">Tarih</th><th class="gen">İmza</th></tr>${"<tr><td></td><td></td><td></td><td></td><td></td></tr>".repeat(6)}</table>
${tablo([["Kullanılan yöntem", CIZGI], ["Değerlendirme tarihi", CIZGI], ["Geçerlilik", CIZGI], ["Robot çalıştırılabilir mi? (Kararı değerlendirme ekibi verir.)", CIZGI]])}</div>`);

    const html = `<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${e((c("etk_ad") ?? "Robot") + " güvenlik dosyası, taslak")}</title><style>${ek.stil ?? ""}</style></head>
<body><table class="govde"><thead><tr><td><div class="tas">${TASLAK}</div></td></tr></thead><tbody><tr><td>${B.join("\n")}</td></tr></tbody><tfoot><tr><td><div class="paraf">Paraf ${"<span></span>".repeat(6)}</div></td></tr></tfoot></table></body></html>`;
    return { html, sonuc, olcek: p.olcek };
  }
  const disari = { belge, plan, tehlikeler, kuralYazi };
  if (node) module.exports = disari; else kok.DosyaBelge = disari;
})(typeof globalThis !== "undefined" ? globalThis : this);
