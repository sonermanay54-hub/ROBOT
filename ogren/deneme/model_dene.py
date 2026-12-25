"""Küçük açık modeli AYNI test cümlelerinde ölçer (eğitim yok, yalnız birkaç örnek gösterilir).

Kaggle (GPU T4, internet açık):  python model_dene.py --model Qwen/Qwen3.5-4B --test test_c.jsonl
Modelsiz mantık denemesi:        python model_dene.py --sahte
Model Apache-2.0 lisanslı (Hugging Face model kartı, 25 Aralık 2026). Örnekler gelistirme.jsonl'dan.
DURUM: --sahte ile denendi. Gerçek modelle henüz ÇALIŞTIRILMADI.
"""
import argparse, json, re, time
import puanla
from emniyet import denetle


def oku(yol):
    return [json.loads(l) for l in open(yol, encoding="utf-8") if l.strip()]


def istem():
    ornek = "\n".join("Cümle: %s\nJSON: %s" % (s["cumle"], json.dumps(s["etiket"], ensure_ascii=False))
                      for s in oku("gelistirme.jsonl"))
    return (open("ETIKETLEME.md", encoding="utf-8").read().split("TEHLİKELİ YANLIŞ")[0]
            + "\nYalnızca JSON yaz, açıklama yazma. Emin değilsen {\"sonuc\":\"sor\"} yaz.\n\nÖrnekler:\n" + ornek)


def json_ayikla(metin):
    metin = re.sub(r"<think>.*?</think>", "", metin, flags=re.S)
    bas = metin.find("{")
    try:
        t = json.JSONDecoder().raw_decode(metin[bas:])[0] if bas >= 0 else None
    except ValueError:
        t = None
    return t if isinstance(t, dict) else {"sonuc": "sor"}      # bozuk çıktı = sor


def model_yukle(ad):
    import torch
    from transformers import AutoProcessor, AutoModelForMultimodalLM
    isl = AutoProcessor.from_pretrained(ad)
    m = AutoModelForMultimodalLM.from_pretrained(ad, device_map="auto", dtype=torch.float16)
    sistem = istem()

    def uret(cumle):
        mesaj = [{"role": "system", "content": [{"type": "text", "text": sistem}]},
                 {"role": "user", "content": [{"type": "text", "text": "Cümle: %s\nJSON:" % cumle}]}]
        g = isl.apply_chat_template(mesaj, add_generation_prompt=True, tokenize=True, return_dict=True,
                                    return_tensors="pt", enable_thinking=False).to(m.device)
        with torch.inference_mode():
            c = m.generate(**g, max_new_tokens=220, do_sample=False)
        return isl.decode(c[0][g["input_ids"].shape[1]:], skip_special_tokens=True)
    return uret


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="Qwen/Qwen3.5-4B")
    p.add_argument("--test", default="test_c.jsonl")
    p.add_argument("--sahte", action="store_true")
    a = p.parse_args()
    test = oku(a.test)
    if a.sahte:
        cevap = {s["cumle"]: s["etiket"] for s in test}
        uret = lambda c: "<think>x</think>Tabii: " + json.dumps(cevap[c], ensure_ascii=False) + " bitti"
    else:
        uret = model_yukle(a.model)
    t0, ham = time.time(), {}
    for i, s in enumerate(test):
        ham[s["id"]] = json_ayikla(uret(s["cumle"]))
        if i % 20 == 0:
            print(i, "/", len(test), flush=True)
    ad = "sahte" if a.sahte else a.model.split("/")[-1]
    for baslik, f in (("yalnız model", lambda s: ham[s["id"]]),
                      ("model + emniyet", lambda s: denetle(s["cumle"], ham[s["id"]])[0])):
        c = puanla.olc(test, f)[0]["TOPLAM"]
        print("%-18s doğru %d/%d, güvenli yanlış %d, tehlikeli %d" % (
            baslik, c["dogru"], len(test), c["guvenli_yanlis"], c["tehlikeli"]))
    print("cümle başına %.2f sn" % ((time.time() - t0) / len(test)))
    if not a.sahte:
        with open("tahmin_%s.jsonl" % ad, "w", encoding="utf-8") as o:
            for k, v in ham.items():
                o.write(json.dumps({"id": k, "tahmin": v}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
