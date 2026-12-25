/* Seçilen robot, çizilen kuralları dışarıdan alabiliyor mu? Ekrana dokunmaz.
   Durumlar cevirici/robot_cevirici/markalar.json'dan gelir (derle.mjs kopyalar: MARKALAR). Buradaki EK yalnız
   çeviricilerin söylediği zayıflamaları gündelik dille ekler; hiçbir durumu iyileştiremez.
   Burada "çalışıyor" diye bir sonuç yoktur: hiçbir şey gerçek robotta denenmedi. */
(function (kok) {
  "use strict";
  const M = /*MARKALAR*/null/*SON*/ || (typeof require === "function" ? require("./markalar.json") : null);
  const kisa = v => String(Math.round(v * 100) / 100).replace(".", ",");

  /* en kötüden iyiye; ekranda da bu sırayla görünür */
  const SINIF = {
    yok: ["Belgesinde bulamadık", "Okuduğumuz belgede böyle bir ayar yok. Robotta olmadığını kanıtlamaz ama güvenme."],
    bilinmiyor: ["Bilmiyoruz", "Belge bulamadık ya da robotunu tanımıyoruz. Var sayma."],
    sigmaz: ["Bu değeri alamıyor", "Robotta buna benzer bir ayar var ama senin seçtiğin değer sığmıyor."],
    elle: ["Yalnız elle", "Dışarıdan verilemiyor. Üreticinin kendi uygulamasında senin ayarlaman gerekir."],
    zayif: ["Zayıflayarak verilebilir", "Belgeye göre dışarıdan verilebilir ama senin kuralın kadar sıkı olmaz."],
    alir: ["Dışarıdan verilebilir", "Belgeye göre böyle bir ayar var. Gerçek robotta denemedik."],
    uygulanmaz: ["Bu robotu ilgilendirmiyor", "Bu robotta kol yok."]
  };
  const TABAN = { api: "alir", kismi: "zayif", elle: "elle", yok: "yok", bilinmiyor: "bilinmiyor", uygulanmaz: "uygulanmaz" };
  const YURUYEN = "Yürüyen ve insansı robotlar", SERVIS = "Servis robotları", DEPO = "Depo robotları", SUPURGE = "Robot süpürgeler", YAZILIM = "Robot yazılımları";

  /* z: zayıflatır (çeviricinin ZAYIFLADI dediği), n: durum aynı kalır, yalnız açıklama */
  const kutu = "Kutularla örtülür ve kutular bir süre sonra silinir. Yenileyen program durursa sınır da kalkar.";
  const duvar = "Çevresine sanal duvar çizilir. Robot yanlış tarafta başlarsa o tarafta kalır.";
  const orten = "Düz dikdörtgenlerle örtülür. Süpürge haritasını kaybederse sınırı da unutur.";
  const cizgi = "Robotun yol çizgileri kapatılır. Çizgiden saparsa ya da elle sürülürse durmaz.";
  const varsa = "Yalnız robotun bu özelliği destekliyorsa. Üreticisine sor.";
  const EK = {
    unitree_g1: { g: YURUYEN }, unitree_go2: { g: YURUYEN }, booster: { g: YURUYEN }, fourier: { g: YURUYEN }, neo: { g: YURUYEN }, figure: { g: YURUYEN },
    spot: { g: YURUYEN, yasak_alan: { z: kutu }, izinli_alan: { z: kutu }, hiz_siniri: { z: "Hız her komuta ayrı eklenir. Kumanda ya da başka bir program sınırsız komut gönderebilir." } },
    pepper: { g: YURUYEN, hiz_siniri: { z: "Hız her gidiş için ayrı verilir, kalıcı bir sınır değildir." }, insan_mesafesi: { z: "Bütün engeller için tek bir durma mesafesi var. İnsana özel değil, yavaşlama da yok." } },
    agibot_x2: { g: YURUYEN, hiz_siniri: { z: "Üç hazır hız var, en yavaşı 0,8 m/sn.", enAz: .8 } },
    temi: { g: SERVIS, yasak_alan: { z: duvar }, izinli_alan: { z: duvar, tek: true }, hiz_siniri: { z: "Beş hazır hızdan biri seçilir. Yalnız robot bir yere kendi giderken geçerli.", enAz: .3 } },
    pudu: { g: SERVIS }, keenon: { g: SERVIS },
    bear: { g: SERVIS, hiz_siniri: { n: "0,2 ile 1,2 m/sn arası ayarlanabiliyor. Robot kendi giderken geçerli, elle sürüşte ne olduğu yazmıyor.", enAz: .2 } },
    mir: { g: DEPO }, otto: { g: DEPO },
    vda5050: { g: DEPO, yasak_alan: { n: varsa }, izinli_alan: { n: varsa }, hiz_siniri: { n: varsa } },
    valetudo: { g: SUPURGE, yasak_alan: { z: orten }, izinli_alan: { z: orten } }, roomba: { g: SUPURGE }, ecovacs: { g: SUPURGE },
    matter: { g: SUPURGE, izinli_alan: { z: "Yalnız hazır odalar seçilebilir, çizdiğin şekil verilemez." } },
    nav2: { g: YAZILIM, yasak_alan: { z: "Robot buraya yol çizmez ama kumandayla sürülürse durmaz." }, izinli_alan: { z: "Robot dışarıya yol çizmez ama kumandayla sürülürse durmaz." },
      hiz_siniri: { n: "Hız sınırı konabilir. Yalnız bu yazılımdan geçen komutlar için geçerli." }, insan_mesafesi: { z: "İnsanları gören ayrı bir kamera gerekir. Yavaşlama basamak basamak olur." } },
    rmf: { g: YAZILIM, yasak_alan: { z: cizgi }, izinli_alan: { z: cizgi }, hiz_siniri: { z: "Hız yazılır ama uyup uymamak robotun kendi yazılımına kalır." } }
  };
  const varMi = id => typeof id === "string" && !!M && Object.hasOwn(M.markalar, id);
  const adi = id => varMi(id) ? M.markalar[id].ad : "";

  function tekKural(id, k, dosya) {
    if (!varMi(id)) return { s: "bilinmiyor", neden: "" };
    if (k.tur === "sorumlu_baglantisi") return { s: "bilinmiyor", neden: "Bu kuralı robotların belgelerinde henüz aramadık. Telefon tarafını da yapmadık." };
    const ham = M.markalar[id][k.tur], e = (EK[id] || {})[k.tur] || {};
    let s = Object.hasOwn(TABAN, ham || "") ? TABAN[ham] : "bilinmiyor", neden = "";
    if (s === "alir" || s === "zayif") {
      if (e.z) s = "zayif";
      neden = e.z || e.n || "";
      if (k.tur === "hiz_siniri" && k.azami_hiz === 0) return { s: "sigmaz", neden: "Sıfır hız bu ayarla anlatılamaz." };
      if (e.enAz && k.azami_hiz < e.enAz - 1e-9) return { s: "sigmaz", neden: `En yavaş ayarı ${kisa(e.enAz)} m/sn, senin kuralın ${kisa(k.azami_hiz)} m/sn.` };
      if (e.tek && dosya.kurallar.filter(q => q.etkin && q.tur === k.tur).length > 1) return { s: "sigmaz", neden: "Birden çok izinli alan duvarla anlatılamaz, araları da kapanır." };
    }
    return { s, neden };
  }
  /* Açık her kural ve mekânın kenarı için bir satır. Hiçbir kural sessizce düşmez. */
  function bak(id, dosya) {
    const l = dosya.kurallar.filter(k => k.etkin).map(k => ({ id: k.id, ad: k.ad, tur: k.tur, ...tekKural(id, k, dosya) }));
    const kenar = tekKural(id, { tur: "yasak_alan" }, dosya), iz = ((EK[id] || {}).izinli_alan || {}).z;
    if (kenar.s === "zayif" && iz) kenar.neden = iz;
    l.push({ id: "_mekan", ad: "Mekânın dış kenarı", tur: "mekan", ...kenar });
    return l;
  }
  function gruplar() {
    const g = new Map([YURUYEN, SERVIS, DEPO, SUPURGE, YAZILIM, "Diğer"].map(a => [a, []]));
    if (M) for (const [id, m] of Object.entries(M.markalar)) g.get((EK[id] || {}).g || "Diğer").push([id, m.ad]);
    return [...g].filter(q => q[1].length).map(([a, l]) => [a, l.sort((p, q) => p[1].localeCompare(q[1], "tr"))]);
  }
  const disari = { M, EK, SINIF, TABAN, varMi, adi, tekKural, bak, gruplar, tarih: M ? M.okuma_tarihi : "" };
  if (typeof module !== "undefined" && module.exports) module.exports = disari;
  else kok.Robotlar = disari;
})(typeof globalThis !== "undefined" ? globalThis : this);
