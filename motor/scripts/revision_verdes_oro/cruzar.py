import csv, collections
from motor import config, normalizar
def leer(p):
    with open(p, encoding="utf-8-sig", newline="") as fh: return list(csv.DictReader(fh))
C = config.RAIZ / "motor/catalogo"
dec = {d["item_id"]: d for n in (1, 2) for d in leer(C / f"decisiones_verdesp_prueba_{n}.csv")}
clave = {c["item_id"]: c for c in leer(config.EXTRACCION / "revision_verdesp_prueba_clave.csv")}
err = {(e["sha256"], e["campo"]): e for e in leer(config.EXTRACCION / "verdes_errados_prueba_completa.csv")}
assert set(dec) == set(clave), set(dec) ^ set(clave)
t = collections.Counter(); resto = []
for i, c in clave.items():
    d = dec[i]; t[(c["tipo_item"], d["decision"])] += 1
    if c["tipo_item"] == "error":
        e = err[(c["sha256"], c["campo"])]
        if d["decision"] == "corregir":
            ok = str(d["oro_corregido"]).strip().replace(",", ".").rstrip("0").rstrip(".") == str(e["valor"]).strip().rstrip("0").rstrip(".")
            t[("error_corregido_modelo_acierta", ok)] += 1
            if not ok: resto.append((i, c["campo"].split(".")[-1], e["valor"], d["oro_corregido"]))
        else:
            resto.append((i, c["campo"].split(".")[-1], e["valor"], d["decision"]))
for k, v in sorted(t.items(), key=str): print(k, v)
print("verdes errados que siguen siendo error del motor o duda:", len(resto))
for r in resto: print(r)
