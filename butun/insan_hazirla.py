"""Rocketbox insan modellerini (MIT) MuJoCo'nun okuyacağı parçalara çevirir. Bir kez çalışır.
    ROCKETBOX=.../Assets/ python insan_hazirla.py CIKTI_KLASORU     (bpy gerekir)"""
import os, sys, json
from pathlib import Path
CIK = Path(sys.argv[1]); sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "algilama" / "olcum"))
from sahne import *
KISILER = ["Business_Female_02", "Male_Adult_05", "Delivery_Male_01", "Female_Adult_10", "Male_Child_01"]; FAZ = 8
CIK.mkdir(parents=True, exist_ok=True); bilgi = {}
for ad in KISILER:
    bpy.ops.wm.read_factory_settings(use_empty=True); k = yukle(ad); parca = []
    for f in range(FAZ):
        me = pozla(k, f / FAZ); me.transform(Matrix.Rotation(math.pi / 2, 4, "Z"))      # yürüyüş yönü +x olsun
        me.calc_loop_triangles(); uv = me.uv_layers.active.data
        for m, mat_ in enumerate(me.materials):
            if "opacity" in mat_.name.lower(): continue
            v, ix, satir = {}, [], []
            for t in me.loop_triangles:
                if t.material_index != m: continue
                for l in t.loops:
                    a = (me.loops[l].vertex_index, round(uv[l].uv.x, 5), round(uv[l].uv.y, 5)); ix.append(v.setdefault(a, len(v) + 1))
            if not v: continue
            for (vi, a, b) in v: c = me.vertices[vi].co; satir.append(f"v {c.x:.4f} {c.y:.4f} {c.z:.4f}")
            satir += [f"vt {a} {b}" for _, a, b in v]; satir += [f"f {ix[i]}/{ix[i]} {ix[i+1]}/{ix[i+1]} {ix[i+2]}/{ix[i+2]}" for i in range(0, len(ix), 3)]
            n = f"{ad}_{f}_{m}"; (CIK / f"{n}.obj").write_text("\n".join(satir)); parca.append((f, m, n))
            if f == 0:
                r = next(x.image for x in mat_.node_tree.nodes if x.type == "TEX_IMAGE" and "color" in x.image.filepath); r = r.copy(); r.scale(1024, 1024); r.filepath_raw = str(CIK / f"{ad}_{m}.png"); r.file_format = "PNG"; r.save()
        if f == 0: boy = max(q.co.z for q in me.vertices)
    bilgi[ad] = {"parca": parca, "boy": round(boy, 3)}
json.dump({"faz": FAZ, "kisi": bilgi}, open(CIK / "bilgi.json", "w"))
