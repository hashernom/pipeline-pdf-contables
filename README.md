# Pipeline de extracción verificable de acuerdos tributarios municipales

Este sistema extrae datos de los acuerdos municipales del **impuesto de industria y comercio (ICA)** de Colombia. Cada dato sale con la **cita literal y la página del PDF** de donde viene, y el código verifica que esa cita exista. Si un dato no se encuentra, se marca así y nunca se inventa.

El proyecto nace del macroproyecto de investigación de Contaduría Pública de las UTS, *"Alcance del concepto de presencia económica significativa en el impuesto de industria y comercio"* (DIE-PI-001-126). Hoy los estudiantes llenan a mano una matriz de unas 850 columnas por municipio. La meta es que solo **revisen** lo que extrae el sistema.

Responsables: Santiago Afanador Aguello y Mariana Acero.

> La ficha técnica v4 ([docs/ficha/](docs/ficha/)) se escribió pensando en estados financieros. El material real resultó ser de acuerdos tributarios del ICA, así que el dominio cambió. Los principios siguen iguales: cita, folio, verificación por código y revisión humana.

## Estado

| Hito | Qué es | Estado |
|---|---|---|
| 0. Base y set de oro | Corpus de 638 PDFs, matriz normalizada, catálogo borrador y verificación de citas (`motor/`) | **Hecho** |
| 1. Motor de extracción | Extraer los campos del catálogo con su cita en los PDFs digitales y medirlo contra el set de oro | **Piloto medido**, con pendientes |
| 2. Frontend del dominio | Adaptar `web/` (hoy simula estados financieros) para revisar acuerdos tributarios | Pendiente |
| OCR (hito aparte) | Sacar texto de los PDFs escaneados y volver a verificar | Pendiente |
| Backend y despliegue | API, cola, base de datos | Pendiente |

**Resultado del hito 0:** de unos 77.000 datos de la matriz, 10.305 quedaron `confiable` (la cita está en la página anotada). Detalle en [docs/informes/set-de-oro-resumen.md](docs/informes/set-de-oro-resumen.md).

**Medición original (sin exclusión y con el pedido anterior de Tarifas; grupo `prueba`, 104 documentos, estrategia `completa`):** citas reales 100 %, citas en verde 88,0 %, cobertura 97,0 % (802/827), página correcta 93,6 % y acierto en valores 79,8 % (5.847/7.325). Por hoja, el acierto es 85,2 % en Actividades No Sujetas, 85,3 % en Elementos del tributo y 46,8 % en Tarifas (citas en verde 15,1 %). Costo del piloto a tarifa pico: 10,14 USD en 104 documentos (0,10 USD por documento) y unos 55 s de espera del modelo por documento; es la suma del uso original de cada respuesta; no cambia al repetir una corrida desde la caché, pero sí al reemplazar un bloque: con el pedido nuevo de Tarifas el informe da unos 9,81 USD en `prueba` (10,14 − 0,889 + 0,559). El gasto real descontado del saldo de DeepSeek fue unos 3,7 USD (0,035 USD por documento): la tarifa pico es a propósito el techo y la facturación real salió más baja. La tasa de citas rechazadas por el verificador es 1,0 %: el 100 % de citas reales es una garantía del sistema y esa tasa es la que mide al modelo. Detalle en [docs/informes/extraccion-piloto.md](docs/informes/extraccion-piloto.md).

**Medición vigente (29 nov 2026, pedido nuevo de Tarifas y exclusión plana):** el bloque `tarifas_actividades_economicas` ahora pide una tarifa única por categoría y la métrica excluye las referencias de Tarifas planas: documentos con 3 o más secciones con valor numérico, todos iguales (el 0 cuenta como valor; `claves_tarifa_no_informativas` en `evaluacion.py`). Son 13 documentos (8 de `prueba` y 5 de `ajuste`), que equivalen a 304 valores en `prueba` y 190 en `ajuste`. Un documento con 5 en unas categorías y 0 en las demás (Chinavita) no es plano, y tampoco el que trae todo en 0. No se excluyen los rangos con mínimo = máximo, porque un acuerdo con tarifa única por actividad los tiene legítimamente. En `prueba`/`completa`: citas reales 100 %, citas en verde 87,9 %, cobertura 97,0 % (802/827), página correcta 93,6 %, acierto total 83,2 % (5.841/7.021) y Tarifas 65,4 % (477/729), con citas en verde de Tarifas 15,0 %, cobertura de Tarifas 97,2 % (35/36) y citas rechazadas de Tarifas 0,0 %. En `ajuste`/`completa`: total 80,1 % (1.757/2.193) y Tarifas 59,5 % (188/316). Costo de la re-extracción de Tarifas a tarifa pico (tope): 0,16 USD ajuste + 0,56 USD prueba; el gasto real por saldo no se pudo medir por el retraso de la API de saldo (DeepSeek pasó de 3,80 a 3,53 USD en toda la sesión de re-extracción). El grupo `todos` ya se re-corrió con el pedido nuevo (ver pendientes). El comando `evaluar` prefiere la corrida propia de cada grupo sobre la del grupo `todos`.

**Criterios nuevos del catálogo (29 nov 2026):** se desambiguaron los criterios de 9 bloques (`sujeto_pasivos`, `hecho_generador`, `causacion_del_ingreso_para_el_ica`, `causacion_de_los_servicios_publicos_domiciliarios_para_el_ica`, `base_gravable`, `base_gravable_especial`, `base_presunta_minima`, `anticipo` y `actividades_no_sujetas`): se separó `faccion_del_ano` de `fecha_de_generacion`, se fijó la regla de los campos `otra`/`otros`, el alcance de `ley_1819` y el sentido de `juegos_de_suerte_y_azar`, y `anticipo.cual` pasó a texto libre (`TIPOS_FORZADOS`). Los 9 bloques se re-extrajeron; los otros 6 siguen con su caché. La métrica cambió así: un valor de referencia `no` de un campo Sí/No se excluye del acierto cuando su propia cita nombra el campo (la matriz se contradice), y el texto libre se compara normalizado (parecido >= 90). Los bloques en rojo se clasifican por causa y se consolidan por acuerdo (`rojos_todos_completa.csv`, sección de rojos del informe). Se implementó la opción `--segundo-intento-rojos` (segundo intento opcional para los bloques no encontrados), que NO se ha corrido. Resultados en `prueba`/`completa`: acierto total 83,5 % (5.820/6.970), frente a 83,7 % (5.831/6.970) con la métrica nueva y los criterios viejos y 83,2 % con la métrica anterior; cobertura 97,0 % (802/827), citas en verde 87,9 % y citas rechazadas 1,0 % (14), sin cambio relevante. Por bloque cambiado, el acierto subió en `sujeto_pasivos`, `causacion_del_ingreso_para_el_ica`, `causacion_de_los_servicios_publicos_domiciliarios_para_el_ica` y `actividades_no_sujetas`, y bajó en `hecho_generador` (90,2 a 88,8 %), `base_gravable` (77,1 a 72,1 %), `base_gravable_especial`, `base_presunta_minima` (sin cambio, 50,9 %) y `anticipo` (90,6 a 88,7 %). En `ajuste`/`completa`: acierto 80,6 % (1.756/2.179), igual que antes, y cobertura 97,6 %. Costo a tarifa pico: 0,87 USD en `ajuste` (270 bloques nuevos) y 3,05 USD en `prueba` (936 bloques nuevos), 0 fallidos; el saldo de DeepSeek pasó de 3,33 a 0,79 USD (gasto real cercano a dos tercios de la tarifa pico). El grupo `todos` quedó pendiente: faltan 855 bloques nuevos (los 95 documentos fuera del set de oro), unos 4,08 USD de estimación y cerca de 2 USD reales; con el saldo actual no alcanza y se necesitan unos 1,5 USD más de recarga.

**Pendientes del hito 1:**

- La corrida `--grupo todos` está hecha (estrategia `completa`) con el pedido nuevo de Tarifas: 229 de 229 documentos, 0 fallidos, 3.893 bloques; solo se pidieron al modelo los 95 bloques de Tarifas de los documentos fuera del set de oro, el resto salió de la caché. Semáforo por bloque del grupo `todos`: verde 2.407 (61,8 %), amarillo 315 (8,1 %), rojo 1.171 (30,1 %); antes, con el pedido viejo, verde 2.415 (62,0 %), amarillo 306 (7,9 %), rojo 1.172 (30,1 %). Solo en el bloque de Tarifas (229 bloques): verde 27 (11,8 %), amarillo 190 (83,0 %), rojo 12 (5,2 %); antes verde 35 (15,3 %), amarillo 181 (79,0 %), rojo 13 (5,7 %). Filas de Tarifas con valor no vacío: 6.869 de 8.931, antes 6.007. Costo de esta corrida a tarifa pico (tope): 0,48 USD (estimación previa 0,73 USD); saldo de DeepSeek de 3,52 a 3,38 USD (la API puede tardar en reflejarlo). El grupo `todos` casi no tiene referencias en la matriz, así que no se mide acierto en él; la medición final sigue siendo la del grupo `prueba`, cuyas cifras no cambiaron al re-correr `evaluar`. Se conserva la medición anterior del grupo (pedido viejo): gasto real por saldo de 2,66 USD en los 95 documentos nuevos y 5,61 USD a tarifa pico.
- Tarifas: la validación manual contra el PDF está hecha ([validacion-tarifas.md](docs/informes/validacion-tarifas.md)); la regla de exclusión plana salió de ella.
- Experimento posible: pasar el contexto de Tarifas como Markdown por página con PyMuPDF4LLM (`to_markdown(page_chunks=True)`) para que las tablas lleguen con estructura, y dejar el texto plano para el verificador.
- Revisión final de la rama: hecha y la rama ya está mergeada en `main`.

## Estructura

```
.
├── README.md            este archivo
├── PRODUCT.md           usuarios, propósito y principios del producto
├── DESIGN.md            sistema visual del frontend
├── motor/               Python: corpus, matriz, catálogo y set de oro (ver motor/README.md)
├── web/                 Next.js: interfaz de revisión, hoy con datos simulados (ver web/README.md)
├── referencias/         material del equipo que sí va en git: DIVIPOLA, cruces, hallazgos
├── docs/                documentación (índice en docs/README.md)
│   ├── arquitectura/    visión general, motor, UML, frontend, integración
│   ├── datos/           diagnóstico de la base de PDFs y de la matriz
│   ├── informes/        salidas generadas por el motor (catálogo en Excel, resumen del set de oro)
│   ├── ficha/           ficha técnica v4
│   └── superpowers/     diseños y planes de cada hito
└── datos/               NO va en git: PDFs, matriz Excel y CSV generados
```

`datos/` pesa unos 25 GB (incluido el zip original del equipo) y no está en el repo. Para trabajar con el motor hay que tenerlo en la raíz con esta forma:

```
datos/
├── fuente/              PDFs originales extraídos del zip del equipo
├── matriz/              Matriz ICA Distribución Curación_verificacion.xlsx
├── inventario/          generado: pdfs.csv, paginas.csv
├── corpus/              generado: un PDF por sha256 + corpus.csv
└── oro/                 generado: matriz_larga.csv, documentos.csv, set_de_oro.csv
```

## Empezar

**Motor** (Python 3.12+ y [uv](https://docs.astral.sh/uv/)):

```powershell
cd motor
uv sync
uv run pytest -m "not datos"
uv run motor verificar
```

**Frontend** (Node.js, Next.js 16):

```powershell
cd web
npm install
npm run dev
```

## Documentación

Empieza por [docs/README.md](docs/README.md). Lo principal:

- [Visión general](docs/arquitectura/vision-general.md): qué piezas hay y cómo encajan.
- [Motor](docs/arquitectura/motor.md): los pasos del motor (incluida la extracción), los archivos que produce y las reglas de veredicto.
- [Diagramas UML](docs/arquitectura/uml.md), en Mermaid.
- [Glosario](docs/glosario.md): ICA, DANE, folio, bloque, set de oro...
