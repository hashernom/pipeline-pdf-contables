"""Lista ciega de verdes de ajuste: 75 errados + 75 correctos al azar (desde motor/)."""
import csv, random
from motor import catalogo, config, oro_correcciones, revision_ciega
from motor.muestras import referencias

X = config.EXTRACCION
def leer(p):
    with open(p, encoding="utf-8-sig", newline="") as fh: return list(csv.DictReader(fh))
err = leer(X / "verdes_errados_prueba_completa.csv")
claves_err = {(e["sha256"], e["campo"]) for e in err}
vals = [v for v in leer(X / "valores_prueba_completa.csv") if v["semaforo_valor"] == "verde"]
refs, _ = referencias(config.ORO / "set_de_oro.csv")
corr = oro_correcciones.cargar(config.CORRECCIONES_ORO, oro_correcciones.reglas_de_criterios())
por_celda = {(c.sha256, c.campo): c.oro_corregido for c in corr}
ref_por = {(r.sha256, r.campo_key): r for r in refs.values()}
buenos = [v for v in vals if (v["sha256"], v["campo_key"]) not in claves_err and (v["sha256"], v["campo_key"]) in ref_por]
random.seed(20261202)
muestra = random.sample(buenos, len(err))
cat = catalogo.cargar_yaml(config.CATALOGO)
campos = {c.key: c for b in cat.bloques for c in b.campos}
docs = revision_ciega.nombres_documentos(config.ORO / "set_de_oro.csv", config.CORPUS / "corpus.csv")
items = [(e["sha256"], e["campo"], "error") for e in err] + [(v["sha256"], v["campo_key"], "acierto") for v in muestra]
random.shuffle(items)
filas, clave = [], []
for i, (sha, campo, tipo) in enumerate(items, 1):
    r = ref_por[(sha, campo)]
    vigente = por_celda.get((sha, campo), r.valor)
    iid = f"W{i:03d}"
    filas.append({"item_id": iid, "sha256": sha, "doc": docs.get(sha, ""), "hoja": r.hoja,
                  "bloque": r.bloque_key, "campo": campo, "tipo": campos[campo].tipo if campo in campos else "",
                  "oro_original": vigente, "criterio": campos[campo].criterio if campo in campos else "",
                  "oro_cita": r.cita, "oro_pagina": r.pag})
    clave.append({"item_id": iid, "sha256": sha, "campo": campo, "tipo_item": tipo,
                  "oro_matriz": r.valor, "ya_corregido": (sha, campo) in por_celda})
cols = revision_ciega.COLUMNAS_CIEGO
with open(config.RAIZ / "motor/catalogo/revision_verdesp_prueba.csv", "w", encoding="utf-8-sig", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=cols, restval=""); w.writeheader(); w.writerows(filas)
with open(X / "revision_verdesp_prueba_clave.csv", "w", encoding="utf-8-sig", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(clave[0])); w.writeheader(); w.writerows(clave)
print(len(filas), "items;", sum(c["ya_corregido"] for c in clave), "ya corregidos")
