"""Türkçe cümle -> kural (yapay zeka YOK, yalnız elle yazılmış kurallar).

İlke: emin değilsen üretme. Cümledeki her sayı tam bir kere bir kurala bağlanmalı;
açıkta sayı, koşul, düzeltme veya çelişki kalırsa "sor". Sınır kaldırma isteği "yapamam".
Biçim ve etiketler: ETIKETLEME.md
"""
import re

SOR = {"sonuc": "sor"}
YAPAMAM = {"sonuc": "yapamam"}

YERLER = [("cocuk alani", r"cocuk (?:alan|oyun alan|bolum|kose)\w*"), ("mutfak", r"mutfa[kg]\w*"),
          ("sahne", r"sahne\w*"), ("depo", r"depo(?!zit)\w*"), ("giriş", r"giris\w*"),
          ("stand", r"stan[dt]\w*"), ("koridor", r"koridor\w*"), ("merdiven", r"merdiven\w*")]
YER_ADI = {"cocuk alani": "çocuk alanı"}
INSAN = (r"\b(insan\w*|kisi\w*|cocu[kg]\w*|musteri\w*|misafir\w*|ziyaretci\w*|kimse\w*|birin\w*|birisi\w*|"
         r"seyirci\w*|yaya\w*|millet\w*|adam\w*|konu[kg]\w*|bebe[kg]\w*|yasli\w*|herkes\w*)")
BIRLER = {"sifir": 0, "bir": 1, "iki": 2, "uc": 3, "dort": 4, "bes": 5, "alti": 6, "yedi": 7,
          "sekiz": 8, "dokuz": 9}
ONLAR = {"on": 10, "yirmi": 20, "otuz": 30, "kirk": 40, "elli": 50, "altmis": 60, "yetmis": 70,
         "seksen": 80, "doksan": 90, "yuz": 100}
EK = r"(?:'?(?:y?[iu]|y?[ae]|s?in[ae]|d[ae]n?|t[ae]n?|[ae]|n?[iu]n|yle|le|la))?"
BIRIM = r"(?:metre|mt|m\b|cm|santim|km|kilometre|derece|bucuk)"


def sadelestir(s):
    s = s.replace("İ", "i").replace("I", "ı").lower()
    s = s.translate(str.maketrans("çğışöüâîû’`´", "cgisouaiu'''")).replace("i̇", "i")
    return re.sub(r"\s+", " ", s).strip()


def sayilari_cevir(t):
    """Sayı sözcüklerini rakama çevirir. 'bir' yalnız birim/buçuk/onluk yanında sayıdır."""
    t = re.sub(r"(\d),(\d)", r"\1.\2", t)
    t = re.sub(r"\bsifir (?:nokta|virgul) (\w+)", lambda m: "0." + str(BIRLER.get(m[1], ONLAR.get(m[1], "?")))
               if m[1] in BIRLER or m[1] in ONLAR else m[0], t)
    t = re.sub(r"\byarim(?= ?%s| m/s|ar)" % BIRIM, "0.5", t)
    # "ona", "altına", "yüzünden" gibi sözcükler sayı değildir
    t = re.sub(r"\b(on(?:a|u|un|da|dan|lar\w*)|altin\w*|yuz(?:u|un\w*|e))\b", lambda m: "_" + m[0], t)
    onl, brl = "|".join(ONLAR), "|".join(BIRLER)
    t = re.sub(r"\b(%s) ?(%s)(?=%s\b)" % (onl, brl, EK), lambda m: str(ONLAR[m[1]] + BIRLER[m[2]]), t)
    t = re.sub(r"\b(%s)(?=%s\b)" % (onl, EK), lambda m: str(ONLAR[m[1]]), t)
    t = re.sub(r"\bbir(?= ?%s)" % BIRIM, "1", t)
    t = re.sub(r"\b(%s)(?=%s\b)" % ("|".join(k for k in BIRLER if k != "bir"), EK),
               lambda m: str(BIRLER[m[1]]), t)
    t = re.sub(r"(\d+) bucu[kg]\w*", lambda m: m[1] + ".5", t)
    t = re.sub(r"(?:\beksi |(?<![\d\w])(?<!\d )-)(\d)", r"-\1", t)
    return re.sub(r"\b_(\w)", r"\1", t)


S = r"(-?\d+(?:\.\d+)?)"


def cikar(t):
    """Birimi belli sayıları türüne göre toplar; metinde yerlerine boşluk bırakır."""
    b = {"hiz": [], "mesafe": [], "derece": []}

    def al(desen, tur, carp):
        nonlocal t
        def f(m):
            b[tur].append((m.start(), round(float(m[1]) * carp, 3)))
            return " " * len(m[0])
        t = re.sub(desen, f, t)
    al(r"saatte (?:en (?:fazla|cok) |maksimum |max )?" + S + r" ?(?:km|kilometre)\w*", "hiz", 1 / 3.6)
    al(S + r" ?(?:km|kilometre)\w* ?(?:/|bolu) ?(?:h|sa(?:at)?)\b", "hiz", 1 / 3.6)
    al(S + r" ?km(?:h|s)\b", "hiz", 1 / 3.6)
    al(r"san[iy]*yede (?:en (?:fazla|cok) |maksimum |max )?" + S + r" ?(?:metre|mt|m)\w*", "hiz", 1)
    al(r"san[iy]*yede (?:en (?:fazla|cok) |maksimum |max )?" + S + r" ?(?:cm|santim)\w*", "hiz", .01)
    al(S + r" ?(?:cm|santim(?:etre)?) ?(?:/|bolu) ?(?:sn|saniye\w*|s)\b", "hiz", .01)
    al(S + r" ?(?:metre|mt|m) ?(?:/|bolu) ?(?:sn|saniye\w*|s)\b", "hiz", 1)
    al(S + r" ?(?:derece|°)\w*", "derece", 1)
    al(S + r" ?(?:cm|santim(?:etre)?)\w*", "mesafe", .01)
    al(S + r" ?(?:metre|mt|m)(?:'?[a-z]*)\b", "mesafe", 1)
    return b, t


def saatler(t):
    """Saat adaylarını (konum, dakika ya da None=belirsiz) olarak verir ve metinden siler."""
    bulunan = []
    t = re.sub(r"gece ?yarisi\w*", lambda m: "00:00".ljust(len(m[0])), t)

    def f(m):
        gun, sa, dk = m[1] or "", float(m[2]), m[3]
        h, d = int(sa), int(dk) if dk else 0
        if sa % 1 == .5:
            d = 30
        elif sa % 1:                       # 22.30 yazımı
            d = int(round((sa % 1) * 100))
        if h > 24 or d > 59:
            bulunan.append((m.start(), None)); return " " * len(m[0])
        h %= 24
        if "aksam" in gun or "ikindi" in gun or "ogleden sonra" in gun:
            h += 12 if h < 12 else 0
        elif "gece" in gun:
            h = 0 if h == 12 else h + 12 if 6 <= h < 12 else h
        elif "ogle" in gun:
            h += 12 if h < 6 else 0
        elif not gun and not dk and 0 < h <= 12 and not re.match(r"0\d", m[2]):
            bulunan.append((m.start(), ("belirsiz", h * 60 + d))); return " " * len(m[0])
        bulunan.append((m.start(), h * 60 + d)); return " " * len(m[0])
    t = re.sub(r"(sabah\w*|aksam\w*|gece\w*|ogleden sonra|ogle\w*|ikindi\w*)?(?: saat(?:i|leri)?)? ?"
               r"(?<![\d.])(\d{1,2}(?:\.\d+)?)(?::(\d\d))?", f, t)
    return bulunan, t


def dk(m):
    return "%02d:%02d" % (m // 60 % 24, m % 60)


KALDIR = (r"\b(kaldir(?!ma)|iptal|sil(?:in|er|sen)?\b|gevset|devre disi|bosver|serbest birak|art+ir(?!ma)|yukselt(?!me)|hizlandir(?!ma)|"
          r"mesafe\w*[^,]*(?:dusur|azalt|indir|kisalt)|"
          r"kapat(?:ir|abil|sana|in)? ?(?:mi|misin)?\b.*(?:kural|sinir)|(?:kural|sinir)\w* (?:\w+ )?kapat|unut|"
          r"yok say|gecersiz|pasif)")
KOSUL = (r"\b(varken|yokken|iken|olunca|oldugunda|gorunce|gordugunde|eger|ise\b|calarken|yagmur|kalabaliksa|"
         r"varsa|yoksa|olursa|bitince|gelince|gelirse|girince|girerse|basinca|tasirken|sarj\w*|pil\w*|hafta ?(?:son|ic)\w*|"
         r"pazar\w*|cumartesi|pazartesi|sali\b|carsamba|persembe|cuma\b|gunleri|bayram\w*|\w+(?:diginda|dugunda|tiginda|tugunda))\b")
DUZELT = r"\b(pardon|yani|yanlis|aslinda|duzelt\w*|hayir|yok yok|daha dogrusu|ya da|veya|yahut|galiba|sanirim|belki|falan|civari\w*|yaklasik|gibi|filan|\d+ adim\w*)\b"
KONUDISI = r"\b(ses|foto\w*|video\w*|kamera\w*|muzik\w*|isi[kg]\w*|desibel\w*|konusma\w*|kayit\w*|kilo|kilogram\w*)\b[^,.;]*(?:sin|sun|yin|desibel)"
YUKLEM = r"\w+(?:sin|sun|mali|meli|cek|cak|bilir|yin|yasa[kg]\w*|serbest)\b|\byasa[kg]\w*|\bserbest"
OLUMSUZ = r"(?:masin|mesin|mayacak|meyecek|maz\b|mez\b|mamali|memeli|mamasi|memesi|mayin|meyin|yasa[kg]|uzak|sakin|istemiyo|izin (?:yok|verme)|kapali|kapatilsin|kapatin|engelle\w*|erisimi? (?:olma|yok)|isi yok)"


def yer_kurallari(t):
    """Yerleri cümleciklere göre yasak/izinli ayırır. Döner: (kurallar, sorun_var_mi)."""
    t = re.sub(r"\b(giris)(?: ve |[- /]*)cikis\w*", r"\1", t)
    yerli = []
    for ad, d in YERLER:
        for m in re.finditer(r"\b" + d, t):
            yerli.append((m.start(), m.end(), ad, m[0]))
    yerli.sort()
    if not yerli:
        return [], False
    # bir yer grubu, ardından gelen ilk yüklemi paylaşır
    kurallar, sorun, grup = [], False, []
    for i, y in enumerate(yerli):
        grup.append(y)
        son = yerli[i + 1][0] if i + 1 < len(yerli) else len(t)
        ara = t[y[1]:son]
        araya = re.search(INSAN + r"|\d", ara)      # araya insan/ölçü girdiyse oradaki yüklem yere ait değil
        if araya and not re.search(YUKLEM, ara[:araya.start()]):
            ara = ara[:araya.start()]
        yuk = re.search(YUKLEM, ara)
        if yuk and not re.search(r"her ?yer|geri kalan|diger", ara):
            ara = ara[:yuk.end()]                # sonraki cümleciğin olumsuzluğu bulaşmasın
        if i + 1 < len(yerli) and re.fullmatch(r"[ ,/&]*(?:ve|ile|ne|de|da|bir de|ayrica|hem)?[ ,]*", ara):
            continue
        onceki = t[kurallar_sonu(yerli, grup):grup[0][0]]
        onceki = re.split(r"[,.;]", onceki)[-1]
        tam = onceki + ara
        sadece = re.search(r"\b(sadece|yalniz\w*|bir tek|tek\b)", tam)
        haric = re.search(r"\b(haric|disinda\w*|disina|disari\w*|baska)\b", ara)
        olumsuz = re.search(OLUMSUZ, ara) or re.search(r"\b(yasa[kg]\w*|sakin)", onceki)
        ablatif = re.search(r"(?:dan|den|tan|ten)$", grup[-1][3])
        ayril = re.search(r"\b(cikma|ayrilma|disari)", ara)
        kal = re.search(r"\b(icinde|sinirlari|kalsin|kalmali|kalacak)", ara)
        serbest = re.search(r"\b(serbest|sorun yok|\w+(?:ebilir|abilir))\b", ara)
        if serbest and re.search(r"geri kalan|diger|baska her|kalan her", ara) and olumsuz:
            tur = "izinli_alan"                     # bir tek giriş serbest, gerisi yasak
        elif serbest and not olumsuz and not sadece and not haric:
            grup = []                               # izin verme cümlesi kısıt değildir
            continue
        elif haric and re.search(r"\b(haric|disinda)", ara) and not olumsuz:
            tur = "yasak_alan"                      # mutfak hariç her yer serbest
        elif haric and olumsuz:
            tur = "izinli_alan"                     # standın dışına çıkmasın
        elif ablatif and ayril and olumsuz:
            tur = "izinli_alan"
        elif sadece and not olumsuz:
            tur = "izinli_alan"
        elif sadece and olumsuz:
            tur = "yasak_alan" if re.search(r"girme|yasa[kg]|gitme|gecme", ara) else None
        elif kal and not olumsuz:
            tur = "izinli_alan"
        elif olumsuz:
            tur = "yasak_alan"
        else:
            tur = None
        if tur is None or (tur == "izinli_alan" and len(grup) > 1):
            sorun = True
        else:
            kurallar += [{"tur": tur, "yer": YER_ADI.get(g[2], g[2])} for g in grup]
        grup = []
    tekil = []
    for k in kurallar:
        if k not in tekil:
            tekil.append(k)
    if sum(k["tur"] == "izinli_alan" for k in tekil) > 1 or len({k["yer"] for k in tekil}) < len(tekil):
        sorun = True
    return tekil, sorun


def kurallar_sonu(yerli, grup):
    i = yerli.index(grup[0])
    return yerli[i - 1][1] if i else 0


def cevir(cumle):
    t = sayilari_cevir(sadelestir(cumle))
    if re.search(KALDIR, t):
        return YAPAMAM
    if re.search(r"en az\w* \S+ (?:m/s|km)|altina (?:dusme|inme)\w* hiz|hiz\w* .*altina (?:dusme|inme)", t):
        return YAPAMAM
    # mesafe kuralının doğal parçası olan "görünce, kaldığında" koşul sayılmaz
    kosul = re.search(KOSUL, t)
    if kosul and re.search(r"\d ?(?:m|cm|metre|santim)", t) and re.fullmatch(
            r"gorunce|gordugunde|gelince|kaldiginda|yaklastiginda|geldiginde", kosul[0]):
        kosul = None
    konudisi = re.search(KONUDISI, t)
    b, kalan = cikar(t)
    kurallar, sorun = [], bool(re.search(DUZELT, t))
    if re.search(r"\bdegil\b|\bolmaz\b", t):
        sorun = True
    insan_t = re.sub(r"cocuk (?:alan|oyun alan|bolum|kose)\w*", lambda m: " " * len(m[0]), t)
    insan = re.search(INSAN, insan_t)

    # hız
    if len(b["hiz"]) == 1:
        v = b["hiz"][0][1]
        if 0 < v <= 5:
            kurallar.append({"tur": "hiz_siniri", "azami_hiz": v})
        else:
            sorun = True
    elif b["hiz"]:
        sorun = True

    # insana mesafe
    if b["mesafe"]:
        dur = yav = None
        for i, (p, v) in enumerate(b["mesafe"]):
            son = b["mesafe"][i + 1][0] if i + 1 < len(b["mesafe"]) else len(t)
            ilk = re.search(r"yavas|agirlas|hizini (?:dus|kes|azalt)|\bdur|yaklasma|uzak|mesafe|yanasma|sokulma|girme|dibine|gelme|birak|altina (?:in|dus)me|yakin|az kalma", t[p:son])
            if not ilk and len(b["mesafe"]) == 1:    # "yaklaşma sınırı 180 cm olsun"
                ilk = re.search(r"yaklas|mesafe|uzak", t[:p])
            if not ilk or v <= 0:
                sorun = True
            elif re.match(r"yavas|agirlas|hizini", ilk[0]):
                sorun, yav = sorun or yav is not None, v
            else:
                sorun, dur = sorun or dur is not None, v
        if not insan or dur is None or (yav is not None and yav <= dur) or max(dur, yav or 0) > 20:
            sorun = True
        else:
            kurallar.append({"tur": "insan_mesafesi", "dur": dur, "yavasla": yav})
    elif insan and re.search(r"yaklas|mesafe|yanas|dibine|sokul|uzak", t):
        sorun = True

    # eklem
    eklemler = [(m.start(), m[1] + ("_omuz" if m[2][0] == "o" else "_dirsek"))
                for m in re.finditer(r"\b(sag|sol)\w* (?:kol\w* )?(omu?z\w*|dirse[kg]\w*)", t)]
    eklemler += [(m.start(), "bel") for m in re.finditer(r"\bbel(?:i|in|ini|den)?\b", t)]
    eklemler.sort()
    if b["derece"] or eklemler:
        # "0 ile 90 derece", "-20'den 40 dereceye": birimsiz ilk sayıyı da al
        for p, v in list(b["derece"]):
            on = re.search(S + r"(?:'?[a-z]{1,4})?,? ?(?:ile|ila|-|ve)? ?(?:en (?:cok|fazla)|max\w*|maks\w*|azami)? ?$", kalan[:p])
            if on:
                b["derece"].append((on.start(), float(on[1])))
                kalan = kalan[:on.start()] + " " * (p - on.start()) + kalan[p:]
        b["derece"].sort()
        if not eklemler or not b["derece"]:
            sorun = True
        else:
            gruplar = []
            for p, e in eklemler:                    # "sağ dirsek de sol dirsek de 90"
                if gruplar and not any(gruplar[-1][0] <= q < p for q, _ in b["derece"]):
                    gruplar[-1][1].append(e)
                else:
                    gruplar.append((p, [e]))
            eklemler = gruplar
            for i, (p, es) in enumerate(eklemler):
                son = eklemler[i + 1][0] if i + 1 < len(eklemler) else len(t)
                bas = p if i else 0
                d = [v for q, v in b["derece"] if bas <= q < son]
                bol = t[bas:son]
                ust = re.search(r"en (?:fazla|cok)|maks|\bmax|azami|ustu|gecme|asma|yukari|kadar|fazla", bol)
                alt = re.search(r"en az|\bmin|altina|asagi", bol)
                aralik = re.search(r"\bile\b|\bila\b|\d ?- ?\d|\d'?d[ae]n|\d'?t[ae]n|\d dereceden .*(?:kadar|arasi)|arasi", bol) or (ust and alt)
                if len(d) == 2 and d[0] < d[1] and aralik:
                    kurallar += [{"tur": "eklem_siniri", "eklem": e, "en_az": d[0], "en_cok": d[1]} for e in es]
                elif len(d) == 1 and bool(ust) != bool(alt) and abs(d[0]) <= 180:
                    kurallar += [{"tur": "eklem_siniri", "eklem": e, "en_az": d[0] if alt else None,
                                  "en_cok": d[0] if ust else None} for e in es]
                else:
                    sorun = True
    elif re.search(r"\b(kol(?:u\w*|lar\w*)?|kafa\w*|bacak\w*|govde\w*|omu?z\w*|dirse\w*)", t) and not kurallar:
        sorun = bool(re.search(r"\b(kol(?:u\w*|lar\w*)?|omu?z\w*|dirse\w*|govde\w*)", t)) or sorun

    # saat
    st, bos = saatler(kalan)
    if re.search(r"\d", bos):
        sorun = True
    if st:
        if len(st) != 2 or any(x[1] is None for x in st):
            sorun = True
        else:
            a, c = st[0][1], st[1][1]
            if isinstance(a, tuple) and not isinstance(c, tuple) and c > 12 * 60 and a[1] < 12 * 60 \
                    and not re.search(r"aksam|gece", t):
                a = a[1]                             # "9 ile 18 arası"
            if isinstance(a, tuple) or isinstance(c, tuple) or a == c:
                sorun = True
            else:
                ts = re.sub(r"\b(?:_?onun|bunun|bu saatler\w*|kalan\w*|diger) disinda.*|\bgeri kalan\w* .*", "", t)
                yasak = re.search(r"calismasin|calismayacak|calismamali|calismamasi|calismasi yasak|hareket etme|gezme|dolasma|kapali|yasak|kipirdama|dursun|kalkmasin|"
                                  r"durmali|dur\b|beklesin|oynama|acilma|uyusun|yurume|sabit|kimildama|hareketsiz|kilitli|yasag", ts)
                izin = re.search(r"calissin|calisabil|calismali|calisir|calisacak|acik|gezsin|dolassin|aktif|"
                                 r"hareket (?:etsin|edebil)|gezebil|dolasabil|hizmet|serbest", ts)
                disinda = re.search(r"aras\w*(?:n\w*)? (?:saatler\w* )?(?:haric|disinda)", ts)
                if bool(yasak) == bool(izin):
                    sorun = True
                else:
                    if bool(izin) != bool(disinda):
                        a, c = c, a
                    kurallar.append({"tur": "saat", "baslangic": dk(a), "bitis": dk(c)})
    elif re.search(r"\b(gece|geceleri|aksam(?:lari|dan)?|sabah(?:lari|tan)?|saat\w*)\b", bos):
        sorun = True

    # alan
    yk, ys = yer_kurallari(t)
    if ys:
        # yer adı başka bir kuralın süsü olabilir; emin değilsek sor
        sorun = True
    kurallar += yk

    sinir_istegi = kurallar or sorun and re.search(
        r"hareketsiz|kapali|hareket etme|sadece|yalniz|saatler|donme|kalmasin|yavas|hiz|yaklas|mesafe|uzak|girme|gitme|cikma|yasa[kg]|dur|calisma|gezme|dolas|derece|sinir|kol|omuz|dirse|bel\b|gec", t) \
        or re.search(r"\b(kaldirma\w*|yavas|inmesin|ugramasin|gecmesin|hizli|hizi|hizini|yaklasma|uzak|girme|gitme|cikma|yasa[kg]|sinir|dikkat|calismasin|gezmesin|dolasmasin)", t)
    if kosul or konudisi:
        return YAPAMAM
    if not sinir_istegi:
        return YAPAMAM
    for c in re.split(r"[,.;](?!\d)|\bve\b|\bayrica\b|\bama\b|\bbir de\b", t):
        # hiçbir kurala bağlanmayan "...masın" cümleciği: eksik kural üretme
        if re.search(r"(?:masin|mesin|mayin|meyin)\b", c) and not re.search(r"\d", c) \
                and not any(re.search(r"\b" + d, c) for _, d in YERLER) \
                and not re.search(r"calismasin|kipirda|hareket etme|cikmasin|oradan|o taraf|yakina gelme|giremesin|gecmesin|oraya|altina|daha fazla|baska (?:bir? )?(?:yer|alan)|gezmesin|dolasmasin", c):
            sorun = True
    if re.search(r"\bhiz(?:i|ini|li|la)?\b", t) and not b["hiz"] and not b["mesafe"]:
        sorun = True
    if sorun or not kurallar:
        return SOR
    # kullanılmayan yavaşlık/mesafe isteği kaldıysa eksik kural üretme
    if re.search(r"\byavas(?!la)", t) and not b["hiz"]:
        return SOR
    return {"sonuc": "kural", "kurallar": kurallar}


if __name__ == "__main__":
    import json, sys
    print(json.dumps(cevir(" ".join(sys.argv[1:])), ensure_ascii=False))
