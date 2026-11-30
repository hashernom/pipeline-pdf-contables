# Visión general

## El problema

Cada municipio de Colombia regula el ICA con uno o varios **acuerdos del concejo municipal**: quién paga, qué actividades no pagan y qué tarifas aplica. El equipo de investigación de Contaduría de las UTS reunió **638 PDFs únicos** de esos acuerdos (509 municipios, 105.818 páginas). Con ellos, los estudiantes llenaron a mano una **matriz Excel** de 508 filas (una por municipio y acuerdo) y unas 850 columnas.

Llenarla a mano trae tres problemas:

- **Errores de digitación:** casillas Sí/No invertidas, valores en el campo equivocado, citas recortadas.
- **Datos sin respaldo:** parte de las citas no aparece en el PDF.
- **Escaneos:** cerca de la mitad de los PDFs emparejados son imágenes sin texto.

## La solución, en una frase

Un pipeline que lee cada acuerdo, extrae los campos del catálogo **con su cita y su página**, **verifica por código** que la cita exista, y deja a los estudiantes solo la revisión.

## Las piezas

| Pieza | Carpeta | Tecnología | Estado |
|---|---|---|---|
| Motor | `motor/` | Python 3.12, uv, PyMuPDF, RapidFuzz, openpyxl, Pydantic | Hito 0 hecho: set de oro. Hito 1: piloto medido |
| Interfaz de revisión | `web/` | Next.js 16, React 19, Tailwind 4, PDF.js | Construida con datos simulados de estados financieros |
| Datos | `datos/` (fuera de git) | PDFs, Excel, CSV | Corpus y set de oro generados |
| Referencias | `referencias/` | Excel y Word del equipo | DIVIPOLA y material de trabajo |

```mermaid
flowchart LR
    subgraph equipo[Equipo de investigación]
        PDFs[(638 PDFs de acuerdos)]
        MAT[(Matriz ICA en Excel)]
    end
    subgraph motor[motor/ · Python]
        BASE[Hito 0<br/>corpus, matriz larga,<br/>catálogo, set de oro]
        EXT[Hito 1<br/>extracción con cita]
        VER[Verificador de citas]
    end
    WEB[web/ · Next.js<br/>revisión humana]
    DS[(Dataset final)]

    PDFs --> BASE
    MAT --> BASE
    BASE -- set de oro --> EXT
    PDFs --> EXT
    EXT --> VER
    BASE --> VER
    VER --> WEB
    WEB --> DS
```

## Principios que no se negocian

1. **Ningún dato sin cita y página.** Si no se encuentra, queda `NO_ENCONTRADO`; nunca se inventa.
2. **La confianza la da el código, no el modelo.** Se comprueba que la cita esté en la página, que el valor salga de la cita y que el formato sea válido.
3. **Reproducible.** Desde los archivos fuente, un comando regenera todo y el resultado sale idéntico.
4. **El original no se toca.** `datos/fuente/` y la matriz son de solo lectura. Toda corrección queda registrada con su motivo.

## Hitos

```mermaid
flowchart LR
    H0[Hito 0<br/>Base y set de oro<br/>HECHO]:::hecho
    H1[Hito 1<br/>Motor de extracción<br/>piloto medido]:::siguiente
    H2[Hito 2<br/>Frontend del dominio]
    OCR[Hito OCR<br/>aparte]
    BE[Backend y despliegue]
    H0 --> H1 --> H2 --> BE
    H0 -.-> OCR
    OCR -. amplía el set de oro<br/>y la cobertura .-> H1
    classDef hecho fill:#d4edda,stroke:#2e7d32
    classDef siguiente fill:#fff3cd,stroke:#b8860b
```

- **Hito 0, base y set de oro (hecho).** Ver [motor.md](motor.md).
- **Hito 1, motor de extracción.** Recibe un PDF digital y devuelve los campos del catálogo, cada uno con artículo, página y cita. Se mide contra los datos `confiable` del set de oro, y el verificador revisa sus citas.

  **Medición original (sin exclusión y con el pedido anterior de Tarifas; grupo `prueba`, 104 documentos, estrategia `completa`):** citas reales 100 %, citas en verde 88,0 %, cobertura 97,0 % (802/827), página correcta 93,6 % y acierto en valores 79,8 % (5.847/7.325). Por hoja, el acierto es 85,2 % en Actividades No Sujetas, 85,3 % en Elementos del tributo y 46,8 % en Tarifas (citas en verde 15,1 %). Costo del piloto a tarifa pico: 10,14 USD en 104 documentos (0,10 USD por documento) y unos 55 s de espera del modelo por documento; es la suma del uso original de cada respuesta; no cambia al repetir una corrida desde la caché, pero sí al reemplazar un bloque: con el pedido nuevo de Tarifas el informe da unos 9,81 USD en `prueba` (10,14 − 0,889 + 0,559). El gasto real descontado del saldo de DeepSeek fue unos 3,7 USD (0,035 USD por documento): la tarifa pico es a propósito el techo y la facturación real salió más baja. La tasa de citas rechazadas por el verificador es 1,0 %: el 100 % de citas reales es una garantía del sistema y esa tasa es la que mide al modelo. Detalle en [docs/informes/extraccion-piloto.md](../informes/extraccion-piloto.md).

  **Medición vigente (29 nov 2026, pedido nuevo de Tarifas y exclusión plana):** el bloque `tarifas_actividades_economicas` ahora pide una tarifa única por categoría y la métrica excluye las referencias de Tarifas planas: documentos con 3 o más secciones con valor numérico, todos iguales (el 0 cuenta como valor; `claves_tarifa_no_informativas` en `evaluacion.py`). Son 13 documentos (8 de `prueba` y 5 de `ajuste`), que equivalen a 304 valores en `prueba` y 190 en `ajuste`. Un documento con 5 en unas categorías y 0 en las demás (Chinavita) no es plano, y tampoco el que trae todo en 0. No se excluyen los rangos con mínimo = máximo, porque un acuerdo con tarifa única por actividad los tiene legítimamente. En `prueba`/`completa`: citas reales 100 %, citas en verde 87,9 %, cobertura 97,0 % (802/827), página correcta 93,6 %, acierto total 83,2 % (5.841/7.021) y Tarifas 65,4 % (477/729), con citas en verde de Tarifas 15,0 %, cobertura de Tarifas 97,2 % (35/36) y citas rechazadas de Tarifas 0,0 %. En `ajuste`/`completa`: total 80,1 % (1.757/2.193) y Tarifas 59,5 % (188/316). Costo de la re-extracción de Tarifas a tarifa pico (tope): 0,16 USD ajuste + 0,56 USD prueba; el gasto real por saldo no se pudo medir por el retraso de la API de saldo (DeepSeek pasó de 3,80 a 3,53 USD en toda la sesión de re-extracción). El grupo `todos` ya se re-corrió con el pedido nuevo (ver pendientes). El comando `evaluar` prefiere la corrida propia de cada grupo sobre la del grupo `todos`.

  **Criterios nuevos del catálogo (29 nov 2026):** se desambiguaron los criterios de 9 bloques (`sujeto_pasivos`, `hecho_generador`, `causacion_del_ingreso_para_el_ica`, `causacion_de_los_servicios_publicos_domiciliarios_para_el_ica`, `base_gravable`, `base_gravable_especial`, `base_presunta_minima`, `anticipo` y `actividades_no_sujetas`): se separó `faccion_del_ano` de `fecha_de_generacion`, se fijó la regla de los campos `otra`/`otros`, el alcance de `ley_1819` y el sentido de `juegos_de_suerte_y_azar`, y `anticipo.cual` pasó a texto libre (`TIPOS_FORZADOS`). Los 9 bloques se re-extrajeron; los otros 6 siguen con su caché. La métrica cambió así: un valor de referencia `no` de un campo Sí/No se excluye del acierto cuando su propia cita nombra el campo (la matriz se contradice), y el texto libre se compara normalizado (parecido >= 90). Los bloques en rojo se clasifican por causa y se consolidan por acuerdo (`rojos_todos_completa.csv`, sección de rojos del informe). Se implementó la opción `--segundo-intento-rojos` (segundo intento opcional para los bloques no encontrados), que NO se ha corrido. Resultados en `prueba`/`completa`: acierto total 83,5 % (5.820/6.970), frente a 83,7 % (5.831/6.970) con la métrica nueva y los criterios viejos y 83,2 % con la métrica anterior; cobertura 97,0 % (802/827), citas en verde 87,9 % y citas rechazadas 1,0 % (14), sin cambio relevante. Por bloque cambiado, el acierto subió en `sujeto_pasivos`, `causacion_del_ingreso_para_el_ica`, `causacion_de_los_servicios_publicos_domiciliarios_para_el_ica` y `actividades_no_sujetas`, y bajó en `hecho_generador` (90,2 a 88,8 %), `base_gravable` (77,1 a 72,1 %), `base_gravable_especial`, `base_presunta_minima` (sin cambio, 50,9 %) y `anticipo` (90,6 a 88,7 %). En `ajuste`/`completa`: acierto 80,6 % (1.756/2.179), igual que antes, y cobertura 97,6 %. Costo a tarifa pico: 0,87 USD en `ajuste` (270 bloques nuevos) y 3,05 USD en `prueba` (936 bloques nuevos), 0 fallidos; el saldo de DeepSeek pasó de 3,33 a 0,79 USD (gasto real cercano a dos tercios de la tarifa pico). El grupo `todos` quedó pendiente: faltan 855 bloques nuevos (los 95 documentos fuera del set de oro), unos 4,08 USD de estimación y cerca de 2 USD reales; con el saldo actual no alcanza y se necesitan unos 1,5 USD más de recarga.

  **Pendientes del hito 1:**

  - La corrida `--grupo todos` está hecha (estrategia `completa`) con el pedido nuevo de Tarifas: 229 de 229 documentos, 0 fallidos, 3.893 bloques; solo se pidieron al modelo los 95 bloques de Tarifas de los documentos fuera del set de oro, el resto salió de la caché. Semáforo por bloque del grupo `todos`: verde 2.407 (61,8 %), amarillo 315 (8,1 %), rojo 1.171 (30,1 %); antes, con el pedido viejo, verde 2.415 (62,0 %), amarillo 306 (7,9 %), rojo 1.172 (30,1 %). Solo en el bloque de Tarifas (229 bloques): verde 27 (11,8 %), amarillo 190 (83,0 %), rojo 12 (5,2 %); antes verde 35 (15,3 %), amarillo 181 (79,0 %), rojo 13 (5,7 %). Filas de Tarifas con valor no vacío: 6.869 de 8.931, antes 6.007. Costo de esta corrida a tarifa pico (tope): 0,48 USD (estimación previa 0,73 USD); saldo de DeepSeek de 3,52 a 3,38 USD (la API puede tardar en reflejarlo). El grupo `todos` casi no tiene referencias en la matriz, así que no se mide acierto en él; la medición final sigue siendo la del grupo `prueba`, cuyas cifras no cambiaron al re-correr `evaluar`. Se conserva la medición anterior del grupo (pedido viejo): gasto real por saldo de 2,66 USD en los 95 documentos nuevos y 5,61 USD a tarifa pico.
  - Tarifas: la validación manual contra el PDF está hecha ([validacion-tarifas.md](../informes/validacion-tarifas.md)); la regla de exclusión plana salió de ella.
  - Experimento posible: pasar el contexto de Tarifas como Markdown por página con PyMuPDF4LLM (`to_markdown(page_chunks=True)`) para que las tablas lleguen con estructura, y dejar el texto plano para el verificador.
  - Revisión final de la rama: hecha y la rama ya está mergeada en `main`.
- **Hito 2, frontend del dominio.** Adaptar `web/` a acuerdos tributarios, con la cita y su página a la vista para aprobar o corregir.
- **Hito OCR, aparte.** El extractor recibe texto página por página sin importar de dónde sale, así que el OCR se conecta después sin cambiar nada más.

## Preguntas abiertas con el equipo de contaduría

- **P1:** ¿en qué unidad van las tarifas (¿por mil?) y qué significa el `0`?
- **P2:** ¿qué hacer con las 51 filas que citan varios acuerdos?
- Revisión del catálogo borrador: [`docs/informes/catalogo-borrador.xlsx`](../informes/catalogo-borrador.xlsx).
- Limpieza de `datos/fuente/`: propuesta en [base-datos-fuente.md](../datos/base-datos-fuente.md), sin aprobar.
