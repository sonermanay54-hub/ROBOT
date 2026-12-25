/* Sorular ve cevap denetimi. Form, belge ve eksik listesi aynı tablodan beslenir. Hiçbir sorunun hazır cevabı yoktur. */
(function (kok) {
  "use strict";
  // [anahtar, soru, tür, seçenekler | {en az, en çok, birim}, form ipucu]
  const EVET = { evet: "Evet", hayir: "Hayır" }, VAR = { var: "Var", yok: "Yok" };
  const GRUPLAR = [
    ["Etkinlik", [
      ["etk_ad", "Etkinliğin adı", "yazi"],
      ["etk_yer", "Yer ve salon", "yazi"],
      ["stand_no", "Stant numarası", "yazi"],
      ["tarih", "Tarihler", "yazi"],
      ["gosteri_bas", "Robot kaçta çalışmaya başlayacak?", "saat"],
      ["gosteri_bit", "Robot kaçta duracak?", "saat"],
      ["org_irtibat", "Organizatörden kiminle konuşuluyor? (ad, telefon)", "yazi"],
      ["salon_acil", "Salonun acil durum ve güvenlik telefonu", "yazi"]]],
    ["Sergileyen", [
      ["firma", "Firma", "yazi"],
      ["sorumlu", "Robottan sorumlu kişi", "yazi"],
      ["sorumlu_tel", "Sorumlunun telefonu", "yazi"],
      ["sigorta", "Ziyaretçiye verilecek zararı karşılayan sigorta", "sec", VAR]]],
    ["Robot", [
      ["model", "Marka ve model", "yazi", null, "Örneğin Unitree G1"],
      ["seri", "Seri numarası", "yazi"],
      ["boy", "Boy", "sayi", [0.05, 5, "m"]],
      ["kilo", "Ağırlık", "sayi", [0.1, 2000, "kg"]],
      ["hiz", "En yüksek hız (kılavuzdaki)", "sayi", [0.01, 20, "m/s"]],
      ["kol", "Kol en çok nereye uzanıyor? (robotun ortasından)", "sayi", [0, 5, "m"], "Kolu yoksa 0 yaz"],
      ["bacak", "Bacak en çok nereye uzanıyor? (robotun ortasından)", "sayi", [0, 5, "m"], "Bacağı yoksa 0 yaz"],
      ["uzanma_kaynak", "Bu uzanma ölçüleri nereden?", "sec", { kilavuz: "Üreticinin kılavuzundan", olcum: "Gerçek robotta ölçüldü", benzetim: "Bilgisayar modelinden" }],
      ["hareket", "Fuarda ne yapacak?", "cok", { dur: "Yerinde durup konuşma", yuru: "Yürüme veya gezme", kol: "El sallama, kol hareketi", dans: "Dans, zıplama, tekme", tasi: "Eşya taşıma" }],
      ["kontrol", "Robotu kim yönetiyor?", "sec", { kumanda: "Stanttaki görevli, kumandayla", otonom: "Kendi kendine çalışıyor", uzak: "Başka yerden, internet üzerinden" }],
      ["durdur_var", "Acil durdurma nerede?", "sec", { kumanda: "Kumandada", dugme: "Robotun üstünde veya sabit düğmede", ikisi: "İkisi de var", yok: "Yok" }],
      ["durdur_etki", "Durdurunca robot ne yapıyor?", "sec", { donar: "Olduğu yerde dengede durur", coker: "Yumuşayıp yere çöker", guc: "Gücü kesilir" }, "Kılavuza bak, tahmin etme"],
      ["ce", "Üreticinin AB uygunluk beyanı (CE)", "sec", { var: "Var, dosyaya eklenecek", yok: "Yok" }],
      ["kilavuz", "Güvenlik bölümü olan kullanım kılavuzu", "sec", { var: "Var, stantta duracak", yok: "Yok" }],
      ["pil", "Pilin türü ve kapasitesi", "yazi"],
      ["sarj", "Şarj nerede yapılacak?", "sec", { stant: "Stantta", baska: "Stant dışında ayrı bir yerde", yok: "Fuarda şarj edilmeyecek" }],
      ["sinir", "Çizdiğin sınırlar bu robotta çalışıyor mu?", "sec", { robotta: "Bu robotta denendi", benzetim: "Yalnız bilgisayarda denendi", plan: "Hayır, yalnız planda var" }]]],
    ["Görevli ve seyirci", [
      ["gorevli_sayi", "Robot çalışırken başında kaç görevli olacak?", "sayi", [0, 50, "kişi"]],
      ["gorevli_ad", "Görevlilerin adları", "yazi"],
      ["gorevli_egitim", "Görevliler bu robot için eğitim aldı mı?", "sec", { kayitli: "Var, yazılı kaydı da var", kayitsiz: "Var, yazılı kaydı yok", yok: "Eğitim yok" }],
      ["cocuk", "Çocuk ziyaretçi gelebilir mi?", "sec", EVET],
      ["temas", "Ziyaretçi robota dokunacak mı? (tokalaşma, sarılma, yanında fotoğraf)", "sec", EVET]]],
    ["Stant", [
      ["koridor", "Stant hangi kenarlardan koridora açık?", "cok", { alt: "Alt", sag: "Sağ", ust: "Üst", sol: "Sol" }],
      ["bariyer_tur", "Robotla seyirci arasında ne var?", "sec", { sabit: "Sabit panel, cam veya korkuluk", serit: "İp, şerit veya zincir", yok: "Hiçbir şey" }],
      ["bariyer_boy", "Bariyerin yüksekliği", "sayi", [0.05, 5, "m"]],
      ["zemin", "Zemin (halı, parke, platform, basamak)", "yazi"]]]];
  // Belgedeki adlar: soru formda "sen" diliyle, belgede resmî adla geçer.
  const AD = { etk_ad: "Etkinlik", etk_yer: "Yer ve salon", stand_no: "Stant numarası", tarih: "Tarihler", gosteri_bas: "Gösteri başlangıcı", gosteri_bit: "Gösteri bitişi", org_irtibat: "Organizatör irtibatı", salon_acil: "Salonun acil telefonu",
    firma: "Sergileyen firma", sorumlu: "Robottan sorumlu kişi", sorumlu_tel: "Sorumlunun telefonu", sigorta: "Üçüncü kişi sorumluluk sigortası", model: "Marka ve model", seri: "Seri numarası", boy: "Boy", kilo: "Ağırlık", hiz: "En yüksek hız",
    kol: "Kolun en uzak noktası", bacak: "Bacağın en uzak noktası", uzanma_kaynak: "Uzanma ölçüsünün kaynağı", hareket: "Fuardaki hareketleri", kontrol: "Yönetim şekli", durdur_var: "Acil durdurmanın yeri", durdur_etki: "Durdurunca robotun davranışı", ce: "AB uygunluk beyanı (CE)", kilavuz: "Güvenlik bölümü olan kılavuz", pil: "Pil türü ve kapasitesi", sarj: "Şarj yeri", sinir: "Sınırların robotta denenmesi",
    gorevli_sayi: "Robotun başındaki görevli sayısı", gorevli_ad: "Görevlilerin adları", gorevli_egitim: "Görevlilerin robot eğitimi", cocuk: "Çocuk ziyaretçi", temas: "Ziyaretçinin robota dokunması", koridor: "Koridora açık kenarlar", bariyer_tur: "Bariyer", bariyer_boy: "Bariyerin yüksekliği", zemin: "Zemin" };
  const SORULAR = GRUPLAR.flatMap(([, l]) => l.map(([k, soru, tur, ek, ipucu]) => ({ k, soru, tur, ek, ipucu, ad: AD[k] })));
  const TABLO = Object.fromEntries(SORULAR.map(s => [s.k, s]));
  const ISARETLER = { cikis: "Çıkış", gorevli: "Görevlinin yeri", seyirci: "Seyircinin yeri", durdurma: "Acil durdurma", yangin: "Yangın tüpü", sarj: "Şarj yeri" };

  const nesne = x => x !== null && typeof x === "object" && !Array.isArray(x);
  const say = (v, a, b) => typeof v === "number" && Number.isFinite(v) && v >= a && v <= b;
  const nokta = p => Array.isArray(p) && p.length === 2 && p.every(v => say(v, -1e4, 1e4));

  /* Cevap dosyasını denetler. Hatalı cevap sessizce atılmaz, dosya reddedilir. */
  function cevapDogrula(d) {
    if (!nesne(d)) return ["Bu bir cevap dosyası değil."];
    const h = [];
    for (const a of Object.keys(d)) if (!["surum", "ornek", "cevaplar", "plan"].includes(a)) h.push(`"${a.slice(0, 40)}" diye bir bölüm tanımıyorum.`);
    if (d.surum !== "0.1") h.push("Cevap dosyasının sürümü 0.1 olmalı.");
    if (d.ornek !== undefined && typeof d.ornek !== "boolean") h.push("ornek: true veya false olmalı.");
    const c = d.cevaplar ?? {}, p = d.plan ?? {};
    if (!nesne(c) || !nesne(p)) return h.concat("Cevaplar okunamadı.");
    for (const [k, v] of Object.entries(c)) {
      const s = Object.hasOwn(TABLO, k) ? TABLO[k] : null;
      if (!s) { h.push(`"${k.slice(0, 40)}" diye bir soru yok.`); continue; }
      const ok = s.tur === "yazi" ? typeof v === "string" && [...v].length <= 200
        : s.tur === "saat" ? typeof v === "string" && /^([01]\d|2[0-3]):[0-5]\d$/.test(v)
        : s.tur === "sayi" ? say(v, s.ek[0], s.ek[1])
        : s.tur === "sec" ? typeof v === "string" && Object.hasOwn(s.ek, v)
        : Array.isArray(v) && v.every(x => typeof x === "string" && Object.hasOwn(s.ek, x)) && new Set(v).size === v.length;
      if (!ok) h.push(`"${s.soru}" cevabı hatalı${s.tur === "sayi" ? ` (${String(s.ek[0]).replace(".", ",")} ile ${s.ek[1]} ${s.ek[2]} arası olmalı)` : ""}.`);
    }
    for (const [k, v] of Object.entries(p)) {
      if (k === "bariyer") { if (!Array.isArray(v) || v.length > 50 || !v.every(l => Array.isArray(l) && l.length >= 2 && l.length <= 200 && l.every(nokta))) h.push("Bariyer çizgisi hatalı."); }
      else if (k === "cikis") { if (!Array.isArray(v) || v.length > 50 || !v.every(q => nesne(q) && nokta([q.x, q.y]) && say(q.en, 0.1, 100) && Object.keys(q).length === 3)) h.push("Çıkış işareti hatalı."); }
      else if (Object.hasOwn(ISARETLER, k)) { if (!Array.isArray(v) || v.length > 50 || !v.every(nokta)) h.push(`"${ISARETLER[k]}" işareti hatalı.`); }
      else h.push(`Planda "${k.slice(0, 40)}" diye bir işaret yok.`);
    }
    return h;
  }
  /* Boş, yalnız boşluk ve boş liste "cevaplanmadı" sayılır. */
  const cevap = (d, k) => { const v = d.cevaplar?.[k]; return v === undefined || (typeof v === "string" && !v.trim()) || (Array.isArray(v) && !v.length) ? null : v; };

  const disari = { GRUPLAR, SORULAR, TABLO, ISARETLER, cevapDogrula, cevap };
  if (typeof module !== "undefined" && module.exports) module.exports = disari; else kok.DosyaSorular = disari;
})(typeof globalThis !== "undefined" ? globalThis : this);
