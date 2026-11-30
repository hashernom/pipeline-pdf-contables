# Handoff — corrección del gold set ("oro") — 2026-11-30

Estado: **en pausa** por límite de uso. Retomar en una sesión nueva.

## Reglas de trabajo (vigentes)

- La sesión principal orquesta. El código y los planes los ejecutan subagentes con `model: "sonnet"`, salvo que el usuario pida otro; para análisis pidió Opus.
- `git add` siempre explícito. **Nunca** commitear `.claude/launch.json`.
- Preguntar antes de push o merge.
- No imprimir nunca `DEEPSEEK_API_KEY`.
- No ajustar nada mirando `prueba`. La revisión de su oro es **ciega**: los revisores no ven la respuesta del modelo, el semáforo, las cifras ni la clave de acuerdo/desacuerdo.
- Los criterios los decidimos nosotros. El equipo no aprueba; se entrega producto terminado.

## Qué se hizo hoy (commits locales, **sin push** después de `dfd3c9b`)

| Commit | Qué |
|---|---|
| `60780bc` | Precisión por color del semáforo en el informe |
| `224ad85` | `docs/informes/criterios-oro.md`: 12 reglas R01–R12, **congeladas** |
| `f0b2d2f` | Overlay auditable `motor/catalogo/oro_correcciones.csv` (`motor/src/motor/oro_correcciones.py`); e-commerce comparado por presencia (R09) |
| `e2d9a0f` | Correcciones de `ajuste` (185 sobre 828 revisados), `oro_revision_ajuste.csv`, `docs/informes/revision-oro-ajuste.md`, `criterios-oro-aclaraciones.md` |
| `fefa1a9` | "Acierto corregido ajustado": descuenta los errores esperados del oro en los acuerdos no revisados |
| `d08da2c` | Lista ciega de `prueba`, herramienta del revisor y fusión (`motor/src/motor/revision_ciega.py`, `motor/scripts/revisar_item.py`) |

Tests: 288 pasan con `uv run pytest -m "not datos"` desde `motor/`. Los 10 tests `datos` offline pasaron en `60780bc`.

## Hallazgos clave

- **Precisión por color en `prueba`, oro original.** Verde: 87,3 % por valor, 55,7 % de bloques todo correctos. Amarillo: 67,7 %. Sin extracción: ~1 %. Un verde hoy no permite saltarse la revisión.
- **Análisis de errores de `ajuste` (Opus).** Del verde:
  - ~28 % son errores probables del oro;
  - ~19 % son convenciones no fijadas;
  - ~17 % son errores claros del modelo, entre ellos citar el artículo del **predial** en vez del ICA y aun así salir verde;
  - además hay omisiones y tablas de Tarifas que no se extrajeron (Zipacón).
  - Causa estructural: el prompt pide **una sola cita por bloque**, así que el verde no verifica cada valor.
  - El detalle de los 418 fallos estaba en el scratchpad de la sesión (`fallos_ajuste.csv`). Puede haberse borrado; se regenera con un análisis igual si hace falta.
- **`ajuste` tras corregir el oro:**
  - 81,0 % → 88,0 % sin ajustar, **85,8 % ajustado** (IC 95 % 84,4–86,7);
  - verde 88,9 % ajustado; bloques verdes todo correctos 50,4 % → 68,1 % sin ajustar;
  - Tarifas casi no cambia (~62 %): las tablas por categoría quedaron en "duda".
- **`prueba` sigue en 83,7 %** con el oro original. Todavía no tiene correcciones.

## Dónde quedó la revisión de `prueba`

- Lista ciega de 2.268 ítems (todos los desacuerdos más una muestra pareada de acuerdos, semilla 20261130), en tres archivos:
  - `motor/catalogo/revision_prueba_actividades_no_sujetas.csv` (340)
  - `motor/catalogo/revision_prueba_elementos_del_tributo.csv` (1.424)
  - `motor/catalogo/revision_prueba_tarifas.csv` (504)
- Clave privada (acuerdo/desacuerdo): `datos/extraccion/revision_prueba_clave.csv`. Está gitignored; **no abrirla**.
- Se lanzaron 4 revisores Sonnet en paralelo (No Sujetas, Tarifas, Elementos A = primera mitad de los sha256 ordenados, Elementos B = segunda mitad) y **el usuario los detuvo**.
- Lo único que quedó es `motor/catalogo/decisiones_prueba_elementos_b.csv`, con 711 filas, **sin commitear ni validar**. Se cortó mientras corregía estados, así que hay que revisarlo y validarlo antes de usarlo, o descartarlo.
- El formato de salida de cada revisor es `item_id,decision,oro_corregido,regla,pagina,evidencia,revisor_nota`, con `decision` ∈ {sin_cambio, corregir, duda}.
- Para fusionar hay que volcar las decisiones en las columnas de los tres `revision_prueba_*.csv` y luego correr `uv run motor revision-fusionar` (valida todo o no escribe nada) y `uv run motor evaluar`.
- Herramienta del revisor: `uv run python scripts/revisar_item.py <item_id> [--paginas 5,6,7]`, desde `motor/`.

## Pendiente

1. **Preguntar al usuario por qué detuvo a los revisores** y cómo seguir. Opciones:
   - mismo esquema;
   - otro modelo;
   - menos ítems, por ejemplo excluir Tarifas, que casi todo queda en "duda";
   - lotes más chicos por documento.
2. Terminar la revisión de `prueba`, fusionar, regenerar el informe y reportar: cifra original, corregida y ajustada, correcciones por regla separadas en acuerdo/desacuerdo, y la tasa de cambios en acuerdos.
3. **Cambios de catálogo y prompt pendientes**, que salen de las reglas R03–R08 (no aplicados):
   - el artículo de hecho imponible cuenta para hecho generador;
   - EICE y cuentas de participación cuentan también en parágrafos;
   - la fórmula no es cita de ley;
   - inicio de actividades no es primer ingreso.
   Ver `docs/informes/criterios-oro.md` y la sección de pendientes del informe de revisión de `ajuste`.
4. **Mejoras al motor priorizadas** (después del oro):
   - (1) evidencia literal verificada por cada "sí", y si falta, el bloque baja a amarillo;
   - (2) chequear que la cita sea del ICA y no de otro tributo;
   - (3) Tarifas: extraer u hacer OCR de las tablas cuando el texto dice "siguiente tarifa:" pero no trae números.
   Cada corrida completa cuesta unos 2–3 USD a tarifa pico. Saldo de DeepSeek: ~2,17 USD.
5. Hacer push de los commits locales cuando el usuario lo apruebe.
