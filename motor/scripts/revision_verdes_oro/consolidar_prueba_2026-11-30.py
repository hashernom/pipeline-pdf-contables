"""Vuelca las decisiones de los revisores en las listas revision_prueba_*.csv (desde motor/)."""
import csv
from pathlib import Path

CAT = Path("catalogo")
CAMPOS = ["decision", "oro_corregido", "regla", "pagina", "evidencia", "revisor_nota"]
SJC = "P0121 P0256 P0278 P0360 P0368 P0434 P0577 P0926 P1017 P1158 P1273 P1503 P1544 P1824".split()
A_DUDA = {"P0969": "segunda lectura: corrección menos firme (sin artículo de no sujetas del ICA)",
          "P0625": "auditoría: fila 363 podría caer en la sección; máximo 8 o 10",
          "P1264": "auditoría: parágrafo 1 del 363 incluye servicios médicos a 10; dos lecturas"}
A_DUDA |= {i: "auditoría: tabla con código y tarifa en orden irregular (R10, tabla desalineada)"
           for i in SJC}


def leer(p):
    with open(p, encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def main():
    dec = {}
    for nombre in ["actividades_no_sujetas", "tarifas", "elementos_a", "elementos_b"]:
        for f in leer(CAT / f"decisiones_prueba_{nombre}.csv"):
            assert f["item_id"] not in dec, f["item_id"]
            dec[f["item_id"]] = f
    rere = {f["item_id"]: f for f in leer(CAT / "decisiones_prueba_elementos_b_rerevision.csv")}
    for i, f in rere.items():
        assert dec[i]["decision"] == "sin_cambio", i
        dec[i] = f
    for i, nota in A_DUDA.items():
        f = dec[i]
        assert f["decision"] == "corregir", i
        previa = f"[propuesto {f['oro_corregido']} {f['regla']}] {f['revisor_nota']}".strip()
        dec[i] = {"item_id": i, "decision": "duda", "oro_corregido": "", "regla": "",
                  "pagina": "", "evidencia": "", "revisor_nota": f"{nota}. {previa}"}
    usados = set()
    for hoja in ["actividades_no_sujetas", "elementos_del_tributo", "tarifas"]:
        p = CAT / f"revision_prueba_{hoja}.csv"
        filas = leer(p)
        cols = list(filas[0])
        for f in filas:
            d = dec[f["item_id"]]
            usados.add(f["item_id"])
            for c in CAMPOS:
                f[c] = (d.get(c) or "").strip() if c != "revisor_nota" else (d.get(c) or "")
        with open(p, "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(filas)
        from collections import Counter
        print(hoja, len(filas), Counter(f["decision"] for f in filas))
    assert usados == set(dec), set(dec) ^ usados


if __name__ == "__main__":
    main()
