"""Fusiona las decisiones de la revisión ciega de verdes de ajuste al overlay (valida todo o nada)."""
import csv
from motor import config, oro_correcciones as oc
def leer(p):
    with open(p, encoding="utf-8-sig", newline="") as fh: return list(csv.DictReader(fh))
C = config.RAIZ / "motor/catalogo"
lista = {f["item_id"]: f for f in leer(C / "revision_verdesp_prueba.csv")}
clave = {c["item_id"]: c for c in leer(config.EXTRACCION / "revision_verdesp_prueba_clave.csv")}
reglas = oc.reglas_de_criterios()
actuales = leer(config.CORRECCIONES_ORO)
idx = {(r["sha256"], r["bloque"], r["campo"]): i for i, r in enumerate(actuales)}
errores, nuevas, reemplazos, log, borrar = [], [], 0, [], set()
for n in (1, 2):
    for d in leer(C / f"decisiones_verdesp_prueba_{n}.csv"):
        it, cl = lista[d["item_id"]], clave[d["item_id"]]
        log.append({"id": d["item_id"], "sha256": it["sha256"], "campo": it["campo"], "oro_vigente": it["oro_original"],
                    "oro_matriz": cl["oro_matriz"], "decision": d["decision"], "oro_corregido": d["oro_corregido"],
                    "regla": d["regla"], "nota": d["revisor_nota"]})
        if d["decision"] != "corregir":
            continue
        c = oc.Correccion(it["sha256"], it["bloque"], it["campo"], cl["oro_matriz"].strip(), d["oro_corregido"].strip(),
                          d["regla"].strip(), d["pagina"].strip(), d["evidencia"].strip(), d["revisor_nota"].strip())
        if c.oro_corregido == c.oro_original and c.clave_campo in idx:
            borrar.add(c.clave_campo); log[-1]["decision"] = "revertir_correccion_previa"; continue
        try:
            oc.validar(c, d["item_id"], reglas); oc.verificar_evidencia(c)
        except oc.CorreccionInvalida as e:
            log[-1]["decision"] = "duda"; log[-1]["nota"] = f"evidencia no verificable: {e}. " + log[-1]["nota"]
            print("a duda:", d["item_id"], e); continue
        nuevas.append(c)
if errores:
    raise SystemExit("No se escribió nada:\n" + "\n".join(errores))
for c in nuevas:
    fila = {k: getattr(c, k) for k in oc.COLUMNAS}
    k = c.clave_campo
    if k in idx: actuales[idx[k]] = fila; reemplazos += 1
    else: idx[k] = len(actuales); actuales.append(fila)
actuales = [r for r in actuales if (r["sha256"], r["bloque"], r["campo"]) not in borrar]
print("revertidas:", len(borrar))
with open(config.CORRECCIONES_ORO, "w", encoding="utf-8-sig", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=oc.COLUMNAS); w.writeheader(); w.writerows(actuales)
with open(C / "oro_revision_verdesp_prueba.csv", "w", encoding="utf-8-sig", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(log[0])); w.writeheader(); w.writerows(log)
oc.cargar(config.CORRECCIONES_ORO, reglas)  # revalida el overlay completo
print(f"{len(nuevas)} correcciones ({reemplazos} reemplazan una previa); overlay {len(actuales)} filas")
