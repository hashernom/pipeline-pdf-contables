"""Herramienta del revisor ciego: muestra el texto del acuerdo para un ítem de la lista de prueba.

Uso (desde motor/):  uv run python scripts/revisar_item.py P0001 [--paginas 5,6,7]
       verdes del holdout: uv run python scripts/revisar_item.py N001 --grupo nuevos

Imprime campo, criterio, valor del oro y las páginas del documento que más se acercan a las
palabras clave del bloque y del campo. No lee la clave privada ni nada del modelo.
"""

import argparse
import sys

from motor import catalogo, config, corpus, revision_ciega


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("item_id")
    ap.add_argument("--paginas", help="folios separados por coma (en vez de los localizados)")
    ap.add_argument("--directorio", default=str(config.RAIZ / "motor/catalogo"))
    ap.add_argument("--grupo", default=revision_ciega.GRUPO_REVISION)
    args = ap.parse_args(argv)
    try:
        item = revision_ciega.buscar_item(args.item_id, args.directorio, args.grupo)
    except KeyError as exc:
        print(exc, file=sys.stderr)
        return 1
    cat = catalogo.cargar_yaml(config.CATALOGO)
    paginas = corpus.paginas_con_texto(item["sha256"])
    folios = [int(p) for p in args.paginas.split(",")] if args.paginas else None
    sys.stdout.reconfigure(encoding="utf-8")
    print(revision_ciega.contexto(item, cat, paginas, folios))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
