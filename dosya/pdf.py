"""Taslağın PDF'i (WeasyPrint gerekir):  python pdf.py taslak.html taslak.pdf
WeasyPrint, unicode-range ile bölünmüş yazı tiplerini karıştırıyor; PDF için iki parça tek yazı tipinde birleştirilir."""
import base64, io, re, sys
from fontTools import subset
from fontTools.merge import Merger
from fontTools.ttLib import TTFont
import weasyprint, tempfile, pathlib
html = open(sys.argv[1], encoding="utf-8").read()
parca = re.findall(r"@font-face\{font-family:(Barlow\w*);font-weight:(\d+);.*?base64,([A-Za-z0-9+/=]+)\).*?\}", html)
yeni = ""
with tempfile.TemporaryDirectory() as d:
    for w in sorted({p[1] for p in parca}):
        yollar = []
        for i, p in enumerate(p for p in parca if p[1] == w):
            f = TTFont(io.BytesIO(base64.b64decode(p[2]))); f.flavor = None
            for t in ("GPOS", "GSUB", "GDEF"):
                if t in f: del f[t]
            y = f"{d}/{w}-{i}.ttf"; f.save(y); yollar.append(y)
        b = io.BytesIO(); m = Merger().merge(yollar); m.save(b)
        yeni += f"@font-face{{font-family:Barlow;font-weight:{w};src:url(data:font/ttf;base64,{base64.b64encode(b.getvalue()).decode()})}}"
html = re.sub(r"@font-face\{.*?\}", "", html, flags=re.S).replace("<style>", "<style>" + yeni, 1)
weasyprint.HTML(string=html).write_pdf(sys.argv[2])
