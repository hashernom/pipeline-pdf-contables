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

  **Medición intermedia, historia (29 nov 2026, pedido nuevo de Tarifas y exclusión plana; 83,2 % en `prueba`):** el bloque `tarifas_actividades_economicas` ahora pide una tarifa única por categoría y la métrica excluye las referencias de Tarifas planas: documentos con 3 o más secciones con valor numérico, todos iguales (el 0 cuenta como valor; `claves_tarifa_no_informativas` en `evaluacion.py`). Son 13 documentos (8 de `prueba` y 5 de `ajuste`), que equivalen a 304 valores en `prueba` y 190 en `ajuste`. Un documento con 5 en unas categorías y 0 en las demás (Chinavita) no es plano, y tampoco el que trae todo en 0. No se excluyen los rangos con mínimo = máximo, porque un acuerdo con tarifa única por actividad los tiene legítimamente. En `prueba`/`completa`: citas reales 100 %, citas en verde 87,9 %, cobertura 97,0 % (802/827), página correcta 93,6 %, acierto total 83,2 % (5.841/7.021) y Tarifas 65,4 % (477/729), con citas en verde de Tarifas 15,0 %, cobertura de Tarifas 97,2 % (35/36) y citas rechazadas de Tarifas 0,0 %. En `ajuste`/`completa`: total 80,1 % (1.757/2.193) y Tarifas 59,5 % (188/316). Costo de la re-extracción de Tarifas a tarifa pico (tope): 0,16 USD ajuste + 0,56 USD prueba; el gasto real por saldo no se pudo medir por el retraso de la API de saldo (DeepSeek pasó de 3,80 a 3,53 USD en toda la sesión de re-extracción). El grupo `todos` ya se re-corrió con el pedido nuevo y después con los criterios vigentes (ver abajo). El comando `evaluar` prefiere la corrida propia de cada grupo sobre la del grupo `todos`.

  **Medición vigente (29 nov 2026, criterios de `base_gravable` revertidos y métrica de texto libre y de exclusión por cita corregida):** es la del informe [docs/informes/extraccion-piloto.md](../informes/extraccion-piloto.md), regenerado sin gasto (0,00 USD; todo salió de la caché). En `prueba`/`completa` (104 documentos): acierto total 83,7 % (5.838/6.972); por hoja, 86,0 % en Actividades No Sujetas (1.044/1.214), 85,8 % en Elementos del tributo (4.317/5.029) y 65,4 % en Tarifas (477/729); cobertura 97,0 % (802/827), citas en verde 87,8 %, página correcta 93,6 % y citas rechazadas 1,0 %. En `ajuste`/`completa` (30 documentos): acierto total 80,8 % (1.761/2.179); Actividades No Sujetas 85,1 % (319/375), Elementos del tributo 84,3 % (1.254/1.488) y Tarifas 59,5 % (188/316); cobertura 97,6 % (242/248). **Los criterios nuevos del catálogo no mejoraron ni `ajuste` ni `prueba`:** las subidas desde el 83,2 % anterior vienen de la métrica (exclusión de referencias `no` que contradicen su propia cita, con guarda de negación, y texto libre normalizado con las cifras comparadas aparte), no del modelo. `base_gravable` se revirtió por evidencia de `ajuste` (se vio antes de correr `prueba`): el criterio nuevo de `otros` se pisaba con el de `ley_1819_de_2016` (aplicar el artículo 28 del Estatuto Tributario cuenta como Ley 1819 y a la vez como otra norma) y `otros` cayó de 23 a 18 de 27 en 7 documentos; el cambio de `ley_1819` fue neutro. Con el criterio anterior, `base_gravable` da 77,8 % en `ajuste` (84/108; con el criterio nuevo daba 73,1 %), `otros` 23/27 y `ley_1819` 13/27, y 77,1 % en `prueba` (249/323; con el criterio nuevo daba 72,1 %), `otros` 69/81 y `ley_1819` 47/81. Su número en `prueba` ya no es una medición a ciegas, porque su caída en `prueba` también se vio antes de revertir. Cifras por bloque con criterio nuevo en `ajuste` (acierto): `sujeto_pasivos` 87,1 % (433/497), `hecho_generador` 81,2 % (182/224), `causacion_del_ingreso_para_el_ica` 80,9 % (76/94), `causacion_de_los_servicios_publicos_domiciliarios_para_el_ica` 87,7 % (93/106), `base_gravable_especial` 77,1 % (185/240), `base_presunta_minima` 75,0 % (9/12), `anticipo` 72,2 % (13/18) y `actividades_no_sujetas` 86,6 % (311/359). En `prueba`, con los criterios nuevos subieron `sujeto_pasivos`, `causacion_del_ingreso_para_el_ica`, `causacion_de_los_servicios_publicos_domiciliarios_para_el_ica` y `actividades_no_sujetas`, y bajaron `hecho_generador` (90,2 a 88,8 %), `base_gravable_especial` y `anticipo` (90,6 a 88,7 %); `base_presunta_minima` no cambió (50,9 %). Los bloques que conservan los mensajes de antes y su caché son 7 (`sujeto_activo`, `hecho_imponible`, `periodo_gravable`, `evidencia_de_la_disminucion_de_la_base_gravable`, `actividades_ocasionales`, `contribuyentes_..._estan_obligados_a` y `base_gravable`, esta última por la reversión) más los 2 de Tarifas. **Qué cambió en la métrica:** una referencia `no` de un campo Sí/No se excluye del acierto cuando su propia cita nombra el campo (la matriz se contradice) salvo que haya una negación cerca ("no son", "salvo"; ventana de 8 palabras): en `ajuste` siguen 13 exclusiones (la guarda no quita ninguna; incluye un falso positivo conocido, `0daa9849` `establecimientos_publicos`, cuya cita no trae negación) y en `prueba` pasaron de 47 a 45. El texto libre se compara normalizado (parecido >= 90) y, si ambos textos traen cifras, deben coincidir en las mismas cifras ("30 %" no es "40 %"; los numerales de lista como "8." no cuentan); "no aplica" frente a un valor vacío o un bloque rojo no se cuenta como acierto ni como comparable (el motor no respondió). Texto libre: 72/165 en `prueba` y 15/40 en `ajuste`. **Mediciones anteriores (historia):** 79,8 % original (sin exclusión y con el pedido anterior de Tarifas); 83,2 % con el pedido nuevo de Tarifas y la exclusión plana; 83,7 % con la métrica nueva y los criterios viejos; 83,5 % con todos los criterios nuevos (la medición que motivó la reversión de `base_gravable`). Costo de la re-extracción con criterios nuevos a tarifa pico: 0,87 USD en `ajuste` (270 bloques nuevos) y 3,05 USD en `prueba` (936 bloques nuevos), 0 fallidos; el saldo de DeepSeek pasó de 3,33 a 0,79 USD. **Grupo `todos` con los criterios vigentes (29 nov 2026):** re-corrido con los 760 bloques nuevos (95 documentos fuera del set de oro por 8 bloques; el resto salió de la caché): 229 de 229 documentos, 0 fallidos. Semáforo por bloque (3.893): verde 2.394 (61,5 %), amarillo 327 (8,4 %), rojo 1.172 (30,1 %); antes, con los criterios viejos, verde 2.407 (61,8 %), amarillo 315 (8,1 %), rojo 1.171 (30,1 %). Rojos por causa (archivo-bloque): sin texto útil 98 (8,4 %), modificación 80 (6,8 %), parte de un acuerdo partido 51 (4,4 %) y documento normal 943 (80,5 %); antes 942 normales y 1.171 rojos en total. Consolidado por acuerdo: 1.125 rojos de 3.842 (29,3 %), con 943 normales (83,8 %); antes 1.124 y 942. Costo a tarifa pico: 0,68 USD el primer tramo (30 documentos nuevos) y 1,50 USD el segundo (65 documentos nuevos), 2,18 USD en total; saldo de DeepSeek de 2,76 a 2,17 USD (la API puede tardar en reflejarlo). Las cifras de `prueba` (83,7 % total, 65,4 % en Tarifas) y de `ajuste` (80,8 %) no cambiaron: solo cambió la sección de rojos del grupo `todos` en el informe. La opción `--segundo-intento-rojos` está implementada y NO se ha corrido; su estimación es un techo de hasta 2N llamadas (la re-pregunta y un reintento de cita por cada bloque no encontrado). Pruebas: `uv run pytest -m "not datos" -q` da 250 passed, 11 deseleccionadas.

  **Pendientes del hito 1:**

  - La corrida `--grupo todos` está hecha (estrategia `completa`) con el pedido nuevo de Tarifas: 229 de 229 documentos, 0 fallidos, 3.893 bloques; solo se pidieron al modelo los 95 bloques de Tarifas de los documentos fuera del set de oro, el resto salió de la caché. Semáforo por bloque del grupo `todos`: verde 2.407 (61,8 %), amarillo 315 (8,1 %), rojo 1.171 (30,1 %); antes, con el pedido viejo, verde 2.415 (62,0 %), amarillo 306 (7,9 %), rojo 1.172 (30,1 %). Solo en el bloque de Tarifas (229 bloques): verde 27 (11,8 %), amarillo 190 (83,0 %), rojo 12 (5,2 %); antes verde 35 (15,3 %), amarillo 181 (79,0 %), rojo 13 (5,7 %). Filas de Tarifas con valor no vacío: 6.869 de 8.931, antes 6.007. Costo de esta corrida a tarifa pico (tope): 0,48 USD (estimación previa 0,73 USD); saldo de DeepSeek de 3,52 a 3,38 USD (la API puede tardar en reflejarlo). El grupo `todos` casi no tiene referencias en la matriz, así que no se mide acierto en él; la medición final sigue siendo la del grupo `prueba`, cuyas cifras no cambiaron al re-correr `evaluar`. Se conserva la medición anterior del grupo (pedido viejo): gasto real por saldo de 2,66 USD en los 95 documentos nuevos y 5,61 USD a tarifa pico. Actualización con los criterios vigentes del catálogo: el grupo `todos` se re-corrió después (ver la medición vigente): semáforo por bloque verde 2.394, amarillo 327, rojo 1.172.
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
