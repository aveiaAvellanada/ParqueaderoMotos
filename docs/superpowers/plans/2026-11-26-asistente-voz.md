# Asistente de voz del parqueadero — plan de construcción

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** una ventana que responde por voz preguntas sobre el lote real (cupo, puesto N, dónde parquear desde cada entrada, motos, fila con más cupo, otra hora) y lo muestra en el plano.

**Architecture:** carpeta autónoma `asistente_voz/` sin dependencias del resto del proyecto en tiempo de ejecución: datos exportados una vez (`datos/`), `lote.py` (datos, recomendación y plano), `lenguaje.py` (limpieza y clasificación), `respuestas.py` (frases), `voz.py` (Vosk y SAPI) y `app.py` (Tkinter).

**Tech Stack:** Python 3.11, vosk + sounddevice, spaCy `es_core_news_sm`, pyttsx3 (SAPI), Pillow, Tkinter, unittest.

**Spec:** `docs/superpowers/specs/2026-11-26-asistente-voz-design.md`

## Global Constraints

- Sin internet, sin GPU y sin Unreal al ejecutar; solo `Instalar.bat` usa internet.
- Toda cifra sale de una lectura guardada; nunca se recomienda un puesto que no esté `libre`.
- Lecturas: 07:01, 10:01 y 13:01 (`runs/puestos/reales/clip1..3/estado.json`).
- Entrada 1: x = 0 m, y de 21,54 a 23,74 m. Entrada 2: x = 26,40 m, y de 36,46 a 40,62 m. Lote 26,40 × 45,28 m.
- Colores del plano: libre (70, 190, 90), ocupado (215, 60, 60), sin confirmar (240, 190, 0), sin cámara (190, 190, 190).
- Textos en español; nada menciona herramientas de asistencia. No se toca `pipeline/.venv`.

## Review Focus

- Vosk no oye nada o solo ruido → «No te escuché, intenta otra vez», sin tocar la lectura activa.
- Puesto fuera de 1–364 (o «puesto cero») → «El lote tiene puestos del 1 al 364».
- Hora sin lectura («a las ocho») → usa la más cercana y lo dice.
- Ningún puesto libre en la lectura → lo dice en vez de recomendar.
- Portátil sin micrófono o sin voz en español → la ventana abre igual; se escribe la pregunta y responde con la voz que haya.

---

### Task 1: Carpeta, entorno e instalación

**Files:** Create `asistente_voz/requirements.txt`, `asistente_voz/Instalar.bat`, `asistente_voz/Iniciar.bat`; Modify `.gitignore` (añadir `asistente_voz/.venv/`, `asistente_voz/modelos/`, `asistente_voz/registro/`).

- [ ] `requirements.txt`: vosk, sounddevice, spacy, pyttsx3, pillow (versiones fijadas tras instalar).
- [ ] `Instalar.bat`: `py -3.11 -m venv .venv`; pip install -r; `python -m spacy download es_core_news_sm`; descarga y descomprime `https://alphacephei.com/vosk/models/vosk-model-small-es-0.42.zip` en `modelos\` con PowerShell.
- [ ] Correrlo. Verificación: `.venv\Scripts\python -c "import vosk, sounddevice, spacy, pyttsx3, PIL; spacy.load('es_core_news_sm')"` sin error y existe `modelos\vosk-model-small-es-0.42`.
- [ ] `Iniciar.bat`: `.venv\Scripts\pythonw.exe app.py` desde su carpeta.

### Task 2: Datos y lote

**Files:** Create `asistente_voz/exportar_datos.py`, `asistente_voz/lote.py`, `asistente_voz/tests/test_lote.py`, `asistente_voz/datos/`.

**Interfaces — Produces:**
- `HORAS = ("07:01", "10:01", "13:01")`; `ENTRADAS = {1: (0.0, 21.54, 23.74), 2: (26.40, 36.46, 40.62)}` (x, y0, y1 en m).
- `cargar(carpeta=DATOS) -> dict[str, Lectura]`; `Lectura`: `hora`, `resumen` (cuentas de estado.json), `puestos` (lista de dict `id, zona, rect` en m, `estado`).
- `nombre_fila(zona: str) -> str` («Doble_3_S» → «fila doble 3, lado sur»; «Sencillo_N» → «fila sencilla norte»).
- `recomendar(lectura, entrada: int) -> dict | None` con `id, zona, distancia_m, mas_cerca_sin_confirmar` (cuántos puestos no libres-confirmados están más cerca). Distancia: del punto más cercano de la abertura de la entrada al centro del puesto, en línea recta.
- `exportar_datos.py` (corre en el PC del proyecto con `pipeline/.venv`): escribe `datos/puestos.json` (desde `Scripts/layout_parqueadero.build_layout`, rect en m) y `datos/lecturas/0701.json`, `1001.json`, `1301.json` (estado.json tal cual).

- [ ] Tests (`unittest`): `cargar()` trae las 3 horas y 364 puestos cada una; con 13:01, `recomendar(l, 1)` y `recomendar(l, 2)` devuelven puestos `libre` y no hay otro `libre` más cerca; con todos los puestos forzados a `ocupado`, `recomendar` → `None`; `nombre_fila("Doble_3_S") == "fila doble 3, lado sur"`.
- [ ] Implementar, exportar los datos y pasar los tests.

### Task 3: Lenguaje

**Files:** Create `asistente_voz/lenguaje.py`, `asistente_voz/tests/test_lenguaje.py`.

**Interfaces — Produces:**
- `numero_de_palabras(palabras: list[str]) -> list[int]`: «ciento veinte» → [120], «trescientos sesenta y cuatro» → [364], «doce» → [12], «120» → [120].
- `Consulta` (dataclass): `texto, tokens, sin_parada, lemas, intencion, puesto, entrada, hora`.
- `entender(texto: str) -> Consulta`. Intenciones: `cupo, puesto, recomendar, motos, zona, hora, ayuda, desconocida`. `hora` (entidad) es una de `HORAS` o `None`: número tras «la/las», 7→07:01, 10→10:01, 1 o 13→13:01, otras → la más cercana con `hora_aproximada=True`. `entrada`: número tras «entrada», «primera/segunda», «izquierda» → 1, «derecha» → 2. `puesto`: número tras puesto/sinónimo, o número suelto que no sea hora ni entrada.
- Clasificación: puntaje por intención con palabras clave sobre lemas y sinónimos (cupo/espacio/lugar/sitio → puesto; parquear/estacionar/dejar/parqueo → parquear). Las palabras interrogativas (dónde, cuánto, cuál, qué) se miran antes de quitar las palabras de parada.

- [ ] Tests con ~30 frases, entre ellas: «¿hay cupo?» → cupo; «cuántos puestos libres hay» → cupo; «el puesto ciento veinte está libre» → puesto 120; «dónde parqueo si entro por la entrada dos» → recomendar, entrada 2; «dónde dejo la moto, vengo por la izquierda» → recomendar, entrada 1; «cuántas motos hay» → motos; «qué fila tiene más espacio» → zona; «cómo estaba a las diez» → hora, 10:01; «cuántas motos había a la una» → motos, 13:01; «qué te puedo preguntar» → ayuda; «hola qué tal» → desconocida; «puesto cuatrocientos» → puesto 400.
- [ ] Implementar y pasar los tests.

### Task 4: Respuestas

**Files:** Create `asistente_voz/respuestas.py`, `asistente_voz/tests/test_respuestas.py`.

**Interfaces:** Consumes `Consulta`, `Lectura`, `recomendar`, `nombre_fila`. Produces `Respuesta` (`texto, hora, resaltar: list[int], entrada: int | None`) y `responder(c: Consulta, lecturas: dict, hora_activa: str) -> Respuesta`.

- [ ] Tests: las cifras del texto coinciden con la lectura (13:01: 200 libres, 18 ocupados, 60 sin confirmar); puesto 400 → texto con «del 1 al 364»; «a las ocho» → `hora == "07:01"` y el texto lo aclara; recomendar sin entrada → menciona las dos entradas y `resaltar` tiene dos puestos; texto vacío → «No te escuché».
- [ ] Implementar y pasar los tests.

### Task 5: Plano

**Files:** Modify `asistente_voz/lote.py` — `dibujar(lectura, resaltar=(), entrada=None, ancho=560) -> PIL.Image`.

- [ ] Plano Norte arriba como el boceto aprobado: puestos con número y color de estado, pasillos, las dos entradas con flecha y nombre, título con hora y cuentas; los puestos de `resaltar` con borde grueso azul y línea desde la entrada indicada.
- [ ] Verificación: guardar el plano de 13:01 con la recomendación de cada entrada y mirarlo.

### Task 6: Voz

**Files:** Create `asistente_voz/voz.py`.

**Interfaces:** `Oyente(carpeta_modelo)` con `empezar()` y `terminar() -> str` (graba del micrófono a 16 kHz con sounddevice mientras se mantiene el botón; Vosk); `hablar(texto)` en un hilo propio con SAPI, voz cuyo nombre o idioma contenga «es» (si no hay, la predeterminada). Errores de micrófono → excepción `SinMicrofono` con mensaje legible.

- [ ] Verificación a mano: decir «hay cupo» y «el puesto ciento veinte» y ver el texto; `hablar("Hola")` suena con Helena.

### Task 7: Ventana

**Files:** Create `asistente_voz/app.py`, `asistente_voz/LEEME.md`.

- [ ] Tkinter: plano a la izquierda; a la derecha selector de hora, conversación, panel «Cómo lo entendí» (tokens → sin palabras de parada → lemas → intención y datos), caja de texto con Enter y botón «Hablar» (mantener) y barra espaciadora cuando la caja no tiene el foco. Cada pregunta se agrega a `registro/preguntas.txt`.
- [ ] Verificación a mano: las 7 preguntas por voz y escritas; abrir con el micrófono desconectado y preguntar escribiendo.
- [ ] `LEEME.md`: cómo instalar en el portátil, cómo iniciar, qué preguntar.
