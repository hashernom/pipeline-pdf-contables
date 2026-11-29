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

  **Resultados del piloto (grupo `prueba`, 104 documentos, estrategia `completa`):** citas reales 100 %, citas en verde 88,0 %, cobertura 97,0 % (802/827), página correcta 93,6 % y acierto en valores 79,8 % (5.847/7.325). Por hoja, el acierto es 85,2 % en Actividades No Sujetas, 85,3 % en Elementos del tributo y 46,8 % en Tarifas (citas en verde 15,1 %). Costo del piloto a tarifa pico: 10,14 USD en 104 documentos (0,10 USD por documento) y unos 55 s de espera del modelo por documento; es la suma del uso original de cada respuesta y no cambia aunque la corrida salga de la caché. El gasto real descontado del saldo de DeepSeek fue unos 3,7 USD (0,035 USD por documento): la tarifa pico es a propósito el techo y la facturación real salió más baja. La tasa de citas rechazadas por el verificador es 1,0 %: el 100 % de citas reales es una garantía del sistema y esa tasa es la que mide al modelo. Detalle en [docs/informes/extraccion-piloto.md](../informes/extraccion-piloto.md).

  **Pedido nuevo de Tarifas (29 nov 2026):** el bloque `tarifas_actividades_economicas` ahora pide una tarifa única por categoría. La métrica excluye las referencias de Tarifas planas (el mismo valor en 3 o más secciones del documento; `claves_tarifa_no_informativas` en `evaluacion.py`): 316 valores en `prueba` y 214 en `ajuste`. No se excluyen los rangos con mínimo = máximo en todas las secciones, porque un acuerdo con tarifa única por actividad los tiene legítimamente. Con el pedido nuevo, `prueba`/`completa` pasa de 79,8 % de acierto total y 46,8 % en Tarifas (sin exclusión) a 83,2 % (5.829/7.009) y 64,9 % (465/717); con la exclusión y el pedido viejo eran 82,8 % y 60,8 %. Citas en verde de Tarifas 15,0 %, cobertura de Tarifas 97,2 % (35/36), citas rechazadas de Tarifas 0,0 %. En `ajuste`/`completa`: total 79,9 % (1.733/2.169) y Tarifas 56,2 % (164/292), frente a 79,8 % y 55,1 % con el pedido viejo. Gasto real de la re-extracción de Tarifas: 0,158 USD en 30 documentos de ajuste y 0,559 USD en los 104 de `prueba` (unos 0,0053 USD por documento, solo el bloque nuevo; el saldo mostrado por DeepSeek se actualiza con retraso). El grupo `todos` quedó con el pedido viejo de Tarifas; re-correrlo costaría unos 95 × 0,0053 ≈ 0,5 USD. El comando `evaluar` ahora prefiere la corrida propia de cada grupo sobre la del grupo `todos` (antes esta última sobrescribía a `prueba` y `ajuste` en el informe).

    **Pendientes del hito 1:**

    - La corrida `--grupo todos` está hecha (estrategia `completa`): 229 de 229 documentos, 0 fallidos, 3.893 bloques (38.472 filas de campo); 2.721 ENCONTRADO y 1.172 NO_ENCONTRADO. Semáforo por bloque del grupo `todos`: verde 2.415 (62,0 %), amarillo 306 (7,9 %), rojo 1.172 (30,1 %). Gasto real medido por saldo de DeepSeek en los 95 documentos nuevos: 2,66 USD (5,04 a 2,38 USD), unos 0,028 USD por documento nuevo; a tarifa pico la corrida costó 5,61 USD. El grupo `todos` casi no tiene referencias en la matriz, así que no se mide acierto en él; la medición final sigue siendo la del grupo `prueba`.
  - Tarifas: el acierto bajo probablemente no mide bien al motor, porque la matriz repite valores entre secciones y `confiable` solo garantiza que la cita existe. Falta validar a mano unos 5 documentos contra el PDF.
  - Experimento posible: pasar el contexto de Tarifas como Markdown por página con PyMuPDF4LLM (`to_markdown(page_chunks=True)`) para que las tablas lleguen con estructura, y dejar el texto plano para el verificador.
  - Revisión final de la rama: hecha (arreglos aplicados); falta decidir el merge a `main` con el usuario.
- **Hito 2, frontend del dominio.** Adaptar `web/` a acuerdos tributarios, con la cita y su página a la vista para aprobar o corregir.
- **Hito OCR, aparte.** El extractor recibe texto página por página sin importar de dónde sale, así que el OCR se conecta después sin cambiar nada más.

## Preguntas abiertas con el equipo de contaduría

- **P1:** ¿en qué unidad van las tarifas (¿por mil?) y qué significa el `0`?
- **P2:** ¿qué hacer con las 51 filas que citan varios acuerdos?
- Revisión del catálogo borrador: [`docs/informes/catalogo-borrador.xlsx`](../informes/catalogo-borrador.xlsx).
- Limpieza de `datos/fuente/`: propuesta en [base-datos-fuente.md](../datos/base-datos-fuente.md), sin aprobar.
