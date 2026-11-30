import csv

from motor.informe_extraccion import escribir
from motor.rojos import clasificar, escribir_csv, lineas_informe

COLS_CORPUS = ["sha256", "archivo_corpus", "archivo_estandar", "dane", "numero", "anio",
               "es_modificacion", "paginas", "digital", "capa_ocr"]
COLS_EXT = ["sha256", "hoja", "bloque_key", "campo_key", "estado"]


def corpus(path, docs):
    """docs: (sha, archivo, dane, numero, anio, es_mod, paginas, digital, ocr)."""
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(COLS_CORPUS)
        for sha, arch, dane, num, anio, mod, pag, dig, ocr in docs:
            w.writerow([sha, f"{sha}_{arch}", arch, dane, num, anio, mod, pag, dig, ocr])
    return path


def extracciones(path, estados):
    """estados: {(sha, bloque): True si ENCONTRADO}; todos en la hoja H."""
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(COLS_EXT)
        for (sha, bloque), ok in estados.items():
            w.writerow([sha, "H", bloque, bloque + ".c", "ENCONTRADO" if ok else "NO_ENCONTRADO"])
    return path


DOCS = [
    ("n1", "01001_Acuerdo_001_2020_A.pdf", "01001", "001", "2020", False, 100, 100, 0),
    ("e1", "02002_Acuerdo_002_2020_B.pdf", "02002", "002", "2020", False, 100, 2, 0),   # escaneado
    ("m1", "03003_Acuerdo_003_2021_C_Modificacion.pdf", "03003", "003", "2021", True, 10, 10, 0),
    ("p1", "04004_Acuerdo_004_2019_D.pdf", "04004", "004", "2019", False, 70, 70, 0),
    ("p2", "04004_Acuerdo_004_2019_D_Parte2.pdf", "04004", "004", "2019", False, 70, 70, 0),
    ("p3", "04004_Acuerdo_004_2019_D_Parte3.pdf", "04004", "004", "2019", False, 70, 0, 60),
    ("c1", "05005_Acuerdo_005_2018_E.pdf", "05005", "005", "2018", False, 20, 0, 0),    # escaneado
    ("c2", "05005_Acuerdo_005_2018_E_Parte2.pdf", "05005", "005", "2018", False, 20, 0, 0),
]


def test_causas_por_archivo_y_consolidacion(tmp_path):
    cp = corpus(tmp_path / "c.csv", DOCS)
    ext = extracciones(tmp_path / "e.csv", {
        ("n1", "b1"): False, ("n1", "b2"): True,           # documento normal
        ("e1", "b1"): False,                               # sin texto útil
        ("m1", "b1"): False,                               # modificación
        ("p1", "b1"): False, ("p2", "b1"): True, ("p3", "b1"): False,   # b1 está en la parte 2
        ("p1", "b2"): False, ("p2", "b2"): False, ("p3", "b2"): False,  # no está en ninguna
        ("c1", "b1"): False, ("c2", "b1"): False})         # ambas sin texto útil
    r = clasificar(ext, cp)
    assert r.bloques_total == 12 and r.bloques_rojos == 10 and r.documentos == 8
    assert r.por_causa == {"documento_normal": 1, "sin_texto_util": 3, "modificacion": 1,
                           "parte_de_acuerdo_partido": 5}
    # p1-b1 y p3-b1 se recuperan porque la parte 2 lo trae
    assert r.recuperados == 2
    # unidades: n1(2) e1 m1 p-b1 p-b2 c-b1 = 7; rojas: n1-b1, e1, m1, p-b2, c-b1 = 5
    assert (r.unidades_total, r.unidades_rojas) == (7, 5)
    assert r.por_causa_consolidada == {"documento_normal": 1, "sin_texto_util": 2,
                                       "modificacion": 1, "parte_de_acuerdo_partido": 1}
    assert r.acuerdos_partidos == 2  # el de p1-p3 y el de c1-c2


def test_el_umbral_de_texto_util_y_el_primer_archivo_sin_sufijo(tmp_path):
    cp = corpus(tmp_path / "c.csv", [
        ("a", "01_Acuerdo_001_2020_X.pdf", "01", "001", "2020", False, 100, 24, 0),   # 24 %
        ("b", "02_Acuerdo_001_2020_Y.pdf", "02", "001", "2020", False, 100, 25, 0)])   # 25 %
    r = clasificar(extracciones(tmp_path / "e.csv", {("a", "b"): False, ("b", "b"): False}), cp)
    assert r.por_causa == {"sin_texto_util": 1, "documento_normal": 1}


def test_csv_e_informe_deterministas(tmp_path):
    cp = corpus(tmp_path / "c.csv", DOCS)
    ext = extracciones(tmp_path / "e.csv", {("p1", "b1"): False, ("p2", "b1"): True,
                                            ("n1", "b1"): False})
    r = clasificar(ext, cp)
    ruta = escribir_csv(r, tmp_path / "rojos.csv")
    filas = list(csv.DictReader(open(ruta, encoding="utf-8-sig")))
    assert [(f["archivo"][:5], f["causa"], f["encontrado_en_otra_parte"]) for f in filas] == [
        ("01001", "documento_normal", "0"), ("04004", "parte_de_acuerdo_partido", "1")]
    t = "\n".join(lineas_informe(r, "todos_completa"))
    assert "Rojos de la corrida todos_completa" in t and "Documento sin texto útil" in t
    a = escribir({}, {}, [], tmp_path / "a.md", rojos=("todos_completa", r)).read_text("utf-8")
    assert "Consolidado por acuerdo" in a
