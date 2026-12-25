# Sınırlar için AI damıtmak mantıklı mı?

**Sınırı uygulayan kısım: HAYIR.** Durdurma kararı sabit kodda kalmalı. AI'ın yüzde birkaç yanılması bile kabul edilemez;
ayrıca AB tüzüğünde kendi öğrenen güvenlik işlevi onaylı kuruluş ister.
**Cümleyi kurala çeviren kısım: ŞİMDİLİK HAYIR.** AI yardımı mantıklı olabilir, ama önce hazır küçük model eğitilmeden
denenmeli. Damıtma ancak o yetmezse gündeme gelir.

## Ölçtüklerimiz
Cümleler ve etiketler yapay (Claude yazdı, çeviriciyi görmeyen ayrı bir ajan). Gerçek kullanıcı cümlesi değiller,
gerçek hayatta sonuç farklı olabilir. B ve C, çevirici dondurulduktan sonra bir kez ölçüldü.

| Yapay zekasız çevirici | Doğru | Güvenli yanlış (sordu / daha sıkı) | Tehlikeli yanlış |
|---|---|---|---|
| A, ilk ölçüm (sürüm 1) | 77/120 | 39 | 4 |
| B, ilk ölçüm (sürüm 2) | 80/120 | 39 | 1 |
| C, ilk ölçüm (sürüm 3) | 77/120 | 36 | 7 |

Her turda yeni kalıplar ekledik, eski setlerde sonuç yükseldi (A 107, B 90) ama yeni cümlelerde %64-67'de kaldı.
Elle kalıp eklemek tıkanıyor; dil modelinin yeri tam burası.
C'deki 7 tehlikeli hatanın 6'sı "yapılamaz" denmesi gereken cümlelerdi: "yerler ıslakken..." gibi koşulu atlayıp
kuralı koymak, ya da gevşetme isteğini yeni kural sanmak.

**Emniyet denetimi** (`emniyet.py`): AI ne yazarsa yazsın sayı ve yerleri cümleyle karşılaştırır.
C'de bilerek bozulan 217 öneriden 203'ünü yakaladı (kaçan 14: yasak/izinli takası 5, sağ/sol 4, en az/en çok 3,
eksik kural 2). Bedeli: 86 doğru öneriden 22'sini de geri çevirip soruyor. Çeviricinin kendi 7 hatasının
HİÇBİRİNİ yakalamadı, çünkü ikisi aynı kalıpları kullanıyor. Yani onay ekranı şart: "Şunu anladım: ... Doğru mu?"

## Ölçemediğimiz
Küçük AI'ın kendisi. Bu ortam huggingface.co'ya kapalı, model indirilemedi. `kucuk_ai_denemesi.ipynb` Kaggle için hazır:
Qwen3.5-4B (Apache-2.0), aynı 120 cümle. Mantığı sahte modelle denendi, gerçek modelle hiç çalışmadı.

## Karar eşiği (öneri)
- Eğitimsiz model + emniyet C'de en az 100/120 doğru ve en çok 2 tehlikeli: eğitim gereksiz, modeli kullan.
- 85-100 arası: önce istemi düzelt, yeni bir D seti yaz, tekrar ölç.
- 85 altı ya da tehlikeli 5+: o zaman ince ayar düşün. Eğitim verisi gerçek kullanıcı cümleleri veya şartları izin
  veren açık modelden gelmeli; Claude ya da başka kapalı model çıktısıyla eğitme.
