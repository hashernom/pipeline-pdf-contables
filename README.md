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

**Resultados del piloto (grupo `prueba`, 104 documentos, estrategia `completa`):** citas reales 100 %, citas en verde 88,0 %, cobertura 97,0 % (802/827), página correcta 93,6 % y acierto en valores 79,8 % (5.847/7.325). Por hoja, el acierto es 85,2 % en Actividades No Sujetas, 85,3 % en Elementos del tributo y 46,8 % en Tarifas (citas en verde 15,1 %). Costo del piloto a tarifa pico: 10,14 USD en 104 documentos (0,10 USD por documento) y unos 55 s de espera del modelo por documento; es la suma del uso original de cada respuesta y no cambia aunque la corrida salga de la caché. El gasto real descontado del saldo de DeepSeek fue unos 3,7 USD (0,035 USD por documento): la tarifa pico es a propósito el techo y la facturación real salió más baja. La tasa de citas rechazadas por el verificador es 1,0 %: el 100 % de citas reales es una garantía del sistema y esa tasa es la que mide al modelo. Detalle en [docs/informes/extraccion-piloto.md](docs/informes/extraccion-piloto.md).

**Pedido nuevo de Tarifas (29 nov 2026):** el bloque `tarifas_actividades_economicas` ahora pide una tarifa única por categoría. La métrica excluye las referencias de Tarifas planas (el mismo valor en 3 o más secciones del documento; `claves_tarifa_no_informativas` en `evaluacion.py`): 316 valores en `prueba` y 214 en `ajuste`. No se excluyen los rangos con mínimo = máximo en todas las secciones, porque un acuerdo con tarifa única por actividad los tiene legítimamente. Con el pedido nuevo, `prueba`/`completa` pasa de 79,8 % de acierto total y 46,8 % en Tarifas (sin exclusión) a 83,2 % (5.829/7.009) y 64,9 % (465/717); con la exclusión y el pedido viejo eran 82,8 % y 60,8 %. Citas en verde de Tarifas 15,0 %, cobertura de Tarifas 97,2 % (35/36), citas rechazadas de Tarifas 0,0 %. En `ajuste`/`completa`: total 79,9 % (1.733/2.169) y Tarifas 56,2 % (164/292), frente a 79,8 % y 55,1 % con el pedido viejo. Gasto real de la re-extracción de Tarifas: 0,158 USD en 30 documentos de ajuste y 0,559 USD en los 104 de `prueba` (unos 0,0053 USD por documento, solo el bloque nuevo; el saldo mostrado por DeepSeek se actualiza con retraso). El grupo `todos` quedó con el pedido viejo de Tarifas; re-correrlo costaría unos 95 × 0,0053 ≈ 0,5 USD. El comando `evaluar` ahora prefiere la corrida propia de cada grupo sobre la del grupo `todos` (antes esta última sobrescribía a `prueba` y `ajuste` en el informe).

**Pendientes del hito 1:**

- La corrida `--grupo todos` está hecha (estrategia `completa`): 229 de 229 documentos, 0 fallidos, 3.893 bloques (38.472 filas de campo); 2.721 ENCONTRADO y 1.172 NO_ENCONTRADO. Semáforo por bloque del grupo `todos`: verde 2.415 (62,0 %), amarillo 306 (7,9 %), rojo 1.172 (30,1 %). Gasto real medido por saldo de DeepSeek en los 95 documentos nuevos: 2,66 USD (5,04 a 2,38 USD), unos 0,028 USD por documento nuevo; a tarifa pico la corrida costó 5,61 USD. El grupo `todos` casi no tiene referencias en la matriz, así que no se mide acierto en él; la medición final sigue siendo la del grupo `prueba`.
- Tarifas: el acierto bajo probablemente no mide bien al motor, porque la matriz repite valores entre secciones y `confiable` solo garantiza que la cita existe. Falta validar a mano unos 5 documentos contra el PDF.
- Experimento posible: pasar el contexto de Tarifas como Markdown por página con PyMuPDF4LLM (`to_markdown(page_chunks=True)`) para que las tablas lleguen con estructura, y dejar el texto plano para el verificador.
- Revisión final de la rama: hecha (arreglos aplicados); falta decidir el merge a `main` con el usuario.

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
