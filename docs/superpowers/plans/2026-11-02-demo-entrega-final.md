# Demostración de la entrega final: plan de construcción

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Un panel local con el que Camilo arma en Unreal la escena que pide el profesor, le pregunta al modelo y muestra su respuesta junto a la verdad, sin tocar nada de lo entrenado.

**Architecture:** `demo_escena.py` arma el plan de la escena y calcula la verdad, sin Unreal. `demo_ronda.py` aplica ese plan, captura por la misma ruta del dataset, lee con YOLO y la etapa de puestos, y guarda la ronda. `panel_demo.py` es un servidor local que expone todo a una página de un solo archivo y maneja las ventanas.

**Tech Stack:** Python 3.11 de `pipeline/.venv`, biblioteca estándar (`http.server`, `ctypes`, `unittest`), OpenCV, Ultralytics, MCP de Unreal por HTTP, HTML y JavaScript sin dependencias.

**Spec:** `docs/superpowers/specs/2026-11-02-demo-entrega-final-design.md`

## Global Constraints

- Todo el texto, los comentarios y los nombres van en español, con el estilo de `pipeline/`: constantes arriba, docstrings cortas.
- No se instala nada nuevo. `pytest` no está en el venv: las pruebas usan `unittest`.
- Los scripts se corren con `pipeline/.venv/Scripts/python.exe -I -X utf8 <script>`.
- Con `-I` la carpeta del script no entra al path: cada archivo agrega `pipeline/` y `Scripts/` a `sys.path`, como `evaluar_puestos.py`.
- `pipeline/pesos_puestos.json` y `runs/motos/final/weights/best.pt` no se modifican. Nunca se corre `evaluar_puestos.py --ajustar`.
- No se mide el conjunto de prueba. Las mediciones usan validación.
- Horas 05:30-22:30, los 5 climas de `CLIMAS`, semillas desde la 1001.
- Moto de referencia 195×65 cm, holguras de 5 cm a los lados y 10 cm adelante y atrás.
- La página no carga nada de internet.
- Textos fijos del panel: "imágenes sintéticas; escena nueva, nunca usada para entrenar" y "imágenes sintéticas, medido solo en simulación".
- Unreal se usa por MCP. No se activa el Python del editor ni se ejecuta `ModelContextProtocol.GenerateClientConfig`.
- El editor no se minimiza. Al terminar un trabajo con Unreal se apaga el tiempo real del visor o se cierra el editor, para no dejar la GPU cargada.
- La demostración se ve por Chrome Remote Desktop, ya instalado en el PC. La sesión se conecta antes de abrir la demostración, con la opción de ajustar el escritorio apagada.
- Si Unreal abre con "Restaurar paquetes", hay que omitirlo a mano.
- Rama `fase-8-demo`, creada desde `fase-7-puestos-libres`. Un commit local por tarea, con `git add` de rutas explícitas. Nada de `push`.
- `parkinglot.dxf` y `parkinglot.dxf~` no se tocan.
- Los commits terminan con `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. **Entradas inválidas en el panel** (hora "25:00", puesto 0, 341 o "abc", ocupación 1,5, JSON roto): mensaje claro en español y nada llega a Unreal. Prueba en la tarea 4 y en la 8.
2. **Doble clic en "Preguntar al modelo"** o dos operaciones a la vez: corre solo una y la otra se rechaza. Prueba en la tarea 8.
3. **Unreal se cae y vuelve a abrir** sin reiniciar el panel: el panel lo dice, y se reconecta con referencias nuevas. Prueba en la tarea 7.
4. **Ocupación extrema** (0 y 100 %): la lectura sin detecciones no falla, y poner una moto en el pasillo sin actores libres funciona. Pruebas en las tareas 2 y 4.
5. **Ronda a medias o `ronda.json` dañado**: el historial la ignora y sigue funcionando. Prueba en la tarea 6.

---

## Orden y cambio frente al diseño

El diseño pone la prueba de factibilidad de primera. Aquí va después de dos tareas cortas, porque usa código que igual hay que escribir y así mide la ruta real, no una copia. Sigue siendo una compuerta: **nada del panel se construye hasta que la tarea 3 pase**.

Las tareas 11 y 12 son lo deseable. Se hacen solo si Camilo lo confirma según la fecha de entrega. La tarea 13 va siempre.

## Archivos

| Archivo | Responsabilidad |
|---|---|
| `pipeline/demo_escena.py` | Pedido, plan editado, colocaciones, verdad y calificación. Sin Unreal |
| `pipeline/demo_ronda.py` | Captura, lectura, resultado, guardado, historial y `Sesion` |
| `pipeline/panel_demo.py` | Servidor HTTP y estado del panel |
| `pipeline/ventanas_demo.py` | Ventana del panel y vigilancia del editor (`ctypes`) |
| `pipeline/sesion_falsa.py` | Sesión sin Unreal para pruebas y para ver la página |
| `pipeline/panel/index.html` | La página |
| `pipeline/verificar_demo.py` | Comprobaciones con Unreal y comprobación final |
| `pipeline/test_demo.py` | Pruebas sin Unreal ni GPU (`unittest`) |
| `AbrirDemo.bat` | Arranque con doble clic |
| `docs/GUIA_DEMO.md` | Guía de una página para Camilo |

Las pruebas de `test_demo.py` usan `dataset/motos_yolo` y `runs/puestos/detecciones_val.npz`, que solo están en el PC de Camilo.

Para correr una prueba: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py <Clase> -v`.

---

### Task 1: Línea base y separar captura y lectura

**Files:**
- Modify: `pipeline/puestos.py:321-326`
- Modify: `pipeline/capturar_dataset.py:132-262`
- Create: `pipeline/test_demo.py`

**Interfaces:**
- Produces, en `puestos.py`:
  - `rasgos_camaras(vistas, detecciones, grises) -> list[np.ndarray]`: alinea cada vista y devuelve sus rasgos.
  - `votos(lista_rasgos, pesos, k) -> list[float]`: `x[k] @ pesos["votos"][1:]` por cámara. Positivo apunta a ocupado.
- Produces, en `capturar_dataset.py`:
  - `Recursos`: dataclass con `u, catalogo, refs, refs_gente, refs_capas, pp, pp_mascara, comp_lluvia, luces, poses, lentes`.
  - `cargar_recursos(u, camaras) -> Recursos`.
  - `variar_camaras(semilla, camaras, poses) -> dict`: `{c: dict(rng, pose, dpitch, dyaw, exposicion_ev)}`.
  - `capturar_imagenes(u, pp, clima, var) -> dict`: `{c: BGR 1280x720}`, y deja la exposición en la del clima.
  - `restaurar_visor(u) -> None`: el bloque `finally` de `main`.

- [ ] **Step 1: Crear la rama**

Run: `git switch -c fase-8-demo`
Expected: `Switched to a new branch 'fase-8-demo'`

- [ ] **Step 2: Guardar la línea base**

Corre `pipeline/evaluar_puestos.py --conjunto val`. Copia `runs/puestos/evaluacion_val.json` a `runs/demo/linea_base_val.json`. Escribe en `runs/demo/huellas.json` el SHA-256 de `pipeline/pesos_puestos.json` y de `runs/motos/final/weights/best.pt`.
Expected: los dos archivos existen.

- [ ] **Step 3: Escribir la prueba que falla**

```python
class PruebasLectura(unittest.TestCase):
    def test_leer_puestos_no_cambia(self):
        # primera escena de validación, con las detecciones guardadas
        prob, luz = pu.leer_puestos(vistas, detecciones, grises, pesos)
        np.testing.assert_allclose(prob, pu.probabilidad(pu.rasgos_camaras(vistas, detecciones, grises), pesos, mapa))

    def test_votos_tienen_el_signo_de_la_lectura(self):
        lista = pu.rasgos_camaras(vistas, detecciones, grises)
        # un puesto con prob >= 0.9 suma positivo; uno con prob <= 0.1 suma negativo
        self.assertGreater(sum(pu.votos(lista, pesos, k_ocupado)), 0)
        self.assertLess(sum(pu.votos(lista, pesos, k_libre)), 0)
```

- [ ] **Step 4: Comprobar que falla**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasLectura -v`
Expected: FAIL con `module 'puestos' has no attribute 'rasgos_camaras'`

- [ ] **Step 5: Implementar `rasgos_camaras` y `votos`**

`leer_puestos` pasa a usar `rasgos_camaras`, con el mismo resultado.

- [ ] **Step 6: Comprobar que pasa**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasLectura -v`
Expected: PASS

- [ ] **Step 7: Sacar las funciones de `capturar_dataset.py`**

`main` y `una_escena` pasan a usar `cargar_recursos`, `variar_camaras`, `capturar_imagenes` y `restaurar_visor`. El orden de los sorteos de `rng` no cambia: `degradar` sigue usando el mismo `rng` después de `variar_camaras`.

- [ ] **Step 8: Comprobar con Unreal que la captura no cambió**

Abre el editor con `AbrirUnreal.bat`. Corre `pipeline/capturar_dataset.py runs/demo/regresion --escenas 1 --semilla-inicial 3 --mascaras`. Compara cada `meta/e00003_<c>.json` con el de `dataset/crudo/meta/`.
Expected: `variacion.dpitch`, `variacion.dyaw`, `variacion.exposicion_ev`, `variacion.desenfoque_sigma` y `escena.motos_en_escena` son iguales, y `motos` difiere en 2 o menos por cámara, por el ruido del render.

- [ ] **Step 9: Commit**

```bash
git add docs/superpowers pipeline/puestos.py pipeline/capturar_dataset.py pipeline/test_demo.py
git commit -m "Demo: separa captura y lectura para reutilizarlas"
```

---

### Task 2: Ruta de la demostración

**Files:**
- Create: `pipeline/demo_escena.py`
- Create: `pipeline/demo_ronda.py`
- Modify: `pipeline/test_demo.py`

**Interfaces:**
- Consumes: todo lo producido en la tarea 1.
- Produces, en `demo_escena.py`:
  - `armado_base(semilla, ocupacion=None, hora=None, clima=None, fecha=None, catalogo=None) -> dict`, con claves `semilla, escena, gente, clima, hojas, avisos`.
- Produces, en `demo_ronda.py`:
  - Constantes `CARPETA = RAIZ / "runs" / "demo"`, `CAMARAS = ("A", "B", "C")`, `TIMEOUT_UNREAL = 120`.
  - `aplicar_escena(r: Recursos, armado) -> None`.
  - `capturar_escena(r: Recursos, armado) -> dict`: `{c: imagen BGR}` decodificada del JPEG de `degradar`.
  - `detector_yolo(pesos=PESOS, modelo=None) -> callable`: recibe lista de imágenes y devuelve lista de arreglos `(N, 5)`. Tiene el atributo `aviso`.
  - `Lector(detector, camaras=CAMARAS)`, con atributos `mapa`, `vistas` (lista en orden A, B, C) y `pesos`, y `leer(imagenes: dict) -> dict`, claves `prob, luz, estados, fuera, detecciones, rasgos, grises`.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
class PruebasRuta(unittest.TestCase):
    def test_armado_base_igual_al_dataset(self):
        a = ds.armado_base(3, catalogo=catalogo)
        escena, gente = plan_completo(3, catalogo=catalogo)
        self.assertEqual(a["escena"]["motos"], escena["motos"])
        self.assertEqual(a["gente"], gente)
        self.assertEqual(a["clima"], plan_clima(3))
        self.assertEqual(a["hojas"], capas_hojas(3))

    def test_hora_no_cambia_las_motos(self):
        a, b = ds.armado_base(1001, hora="08:00", catalogo=catalogo), ds.armado_base(1001, hora="20:30", catalogo=catalogo)
        self.assertEqual(a["escena"]["motos"], b["escena"]["motos"])

    def test_lector_con_escena_de_validacion(self):
        l = dr.Lector(detector=detector_guardado).leer(imagenes)
        self.assertEqual(l["estados"].shape, (340,))
        self.assertTrue(((l["prob"] >= 0) & (l["prob"] <= 1)).all())

    def test_lector_sin_ninguna_deteccion(self):
        l = dr.Lector(detector=lambda ims: [np.zeros((0, 5)) for _ in ims]).leer(imagenes)
        self.assertEqual(l["fuera"], [])
        self.assertNotIn("ocupado", set(l["estados"].tolist()))

    def test_sin_memoria_pasa_al_procesador(self):
        modelo = ModeloSinMemoria()         # predict lanza RuntimeError("CUDA out of memory") salvo con device="cpu"
        detectar = dr.detector_yolo(modelo=modelo)
        detectar([imagen])
        self.assertEqual(modelo.ultimo_dispositivo, "cpu")
        self.assertIn("procesador", detectar.aviso)
```

- [ ] **Step 2: Comprobar que fallan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasRuta -v`
Expected: FAIL con `No module named 'demo_escena'`

- [ ] **Step 3: Implementar**

- `aplicar_escena`: `poblar`, `poblar_personas`, `poblar_hojas` y `aplicar_clima`, en ese orden.
- `capturar_escena`: lleva el visor a la pose de la cámara C, como quedaba en el dataset, y después espera `ESPERA_ESCENA`. Luego usa `variar_camaras(armado["semilla"], CAMARAS, r.poses)` y `capturar_imagenes`, pasa cada imagen por `aspecto.degradar` y decodifica el JPEG.
- `detector_yolo`: `predict` con `IMGSZ`, `CONF_GUARDADA`, `MAX_DET` y `verbose=False`, como `vigilar_puestos.py`. Si sale un `RuntimeError` con "out of memory", libera la caché de la GPU, sigue con `device="cpu"` y deja `aviso = "YOLO corre en el procesador: falta memoria de video"`. Importa `ultralytics` dentro de la función.
- `Lector.leer`: `rasgos_camaras`, `probabilidad`, `luz_puestos`, `clasificar` y `motos_fuera`. No usa `Seguimiento`.

- [ ] **Step 4: Comprobar que pasan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasRuta -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add pipeline/demo_escena.py pipeline/demo_ronda.py pipeline/test_demo.py
git commit -m "Demo: ruta de captura y lectura de una escena"
```

---

### Task 3: Prueba de factibilidad (compuerta)

**Files:**
- Create: `pipeline/verificar_demo.py`
- Modify: `pipeline/visor.py`
- Modify: `docs/superpowers/specs/2026-11-02-demo-entrega-final-design.md` (resultados en la sección 7)

**Interfaces:**
- Consumes: `cargar_recursos`, `aplicar_escena`, `capturar_escena`, `Lector`, `detector_yolo`, `armado_base`.
- Produces:
  - `visor.inmersivo(u) -> None`: como `alternar_vista_juego`, pero con F11.
  - `verificar_demo.py` con subcomandos `tiempos`, `ventana`, `equivalencia` y `seguidas`.
  - `runs/demo/factibilidad.json` con cada medición.
  - La constante `INMERSIVO` en `demo_ronda.py`, con el valor que decida esta prueba.

Esta tarea necesita a Camilo en los pasos 3 y 7: una sesión de Chrome Remote Desktop conectada desde otro equipo o celular.

- [ ] **Step 1: Implementar los subcomandos**

| Subcomando | Qué hace | Imprime |
|---|---|---|
| `tiempos --escenas 5` | Semillas desde la 1001, cronometrando aplicar, espera, cámaras, YOLO y puestos. Un hilo muestrea `nvidia-smi` cada 0,5 s | Tiempo por paso, total medio y pico de VRAM en MiB |
| `ventana` | Captura la pose A dos veces sin ventana encima y una vez con una ventana `tkinter` encima (`-topmost`) | `d0`, sin ventana, y `d1`, con ventana: diferencia absoluta media entre capturas |
| `equivalencia --semillas 10 [--inmersivo]` | Primeras semillas de validación. Antes de cada captura lleva el visor a una vista libre fija y espera 2 s. Compara con las imágenes del dataset de esa semilla | Tamaño del visor y acierto decidiendo en todos por cada ruta, y su diferencia |
| `seguidas --rondas 10` | Rondas seguidas con semillas desde la 1001 | Rondas terminadas y primer error, si hay |

- [ ] **Step 2: Medir tiempos sin conexión remota**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/verificar_demo.py tiempos --escenas 5`
Expected: 30 s o menos de media. Hasta 45 s se acepta con barra de avance. Con más de 45 s, para y consulta a Camilo.

- [ ] **Step 3: Medir memoria con Chrome Remote Desktop conectado**

Con la sesión remota conectada antes de empezar, repite el comando del paso 2.
Expected: sin errores de memoria y sin que Unreal se caiga. Si falla, ajusta `detector_yolo` para arrancar en el procesador y mide ese tiempo.

- [ ] **Step 4: Comprobar la ventana encima**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/verificar_demo.py ventana`
Expected: `d1 <= d0 + 1.0`, en niveles de 0 a 255. Si no pasa, el panel se oculta durante la captura.

- [ ] **Step 5: Comprobar la equivalencia**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/verificar_demo.py equivalencia --semillas 10`
Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/verificar_demo.py equivalencia --semillas 10 --inmersivo`
Expected: diferencia de 1 punto de acierto o menos. Si el modo inmersivo pasa y deja solo la vista, `INMERSIVO = True`. Si ninguna pasa, revisa la exposición automática y el tamaño del visor antes de seguir.

- [ ] **Step 6: Comprobar que aguanta**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/verificar_demo.py seguidas --rondas 10`
Expected: `10 de 10 rondas`

- [ ] **Step 7: Comprobar la conexión remota**

Con la sesión remota conectada antes de empezar, repite la equivalencia:
Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/verificar_demo.py equivalencia --semillas 10`
Expected: el mismo tamaño del visor que en el paso 5 y diferencia de 1 punto de acierto o menos. Si el tamaño cambia, revisa la opción de ajustar el escritorio. Si sigue cambiando, fíjalo antes de arrancar.

Después, Camilo corta y reconecta la sesión mientras corre:
Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/verificar_demo.py seguidas --rondas 3`
Expected: `3 de 3 rondas`

- [ ] **Step 8: Anotar los resultados y consultar**

Agrega una tabla con los resultados al final de la sección 7 del diseño. Si alguna prueba no pasó, detente y consulta a Camilo antes de la tarea 4. Apaga el tiempo real del visor.

- [ ] **Step 9: Commit**

```bash
git add pipeline/verificar_demo.py pipeline/visor.py pipeline/demo_ronda.py docs/superpowers/specs/2026-11-02-demo-entrega-final-design.md
git commit -m "Demo: prueba de factibilidad con Unreal"
```

---

### Task 4: Pedido y motos a mano

**Files:**
- Modify: `pipeline/demo_escena.py`
- Modify: `pipeline/test_demo.py`

**Interfaces:**
- Consumes: `armado_base`, y de `motos.py`: `poligono_moto`, `separados`, `ACTORES_LIBRES`, `SEPARACION`, `INCLINACION`, `color_moto`.
- Produces:
  - `SEMILLA_INICIAL = 1001`, `HORA_MIN = "05:30"`, `HORA_MAX = "22:30"`.
  - `COLOCACIONES = {"bien": (0, 0, 0), "torcida": (0, 0, 22), "afuera": (-75, 0, 0), "sobre_linea": (0, 40, 0)}`: (a lo largo, a lo ancho, giro). `lado` multiplica lo ancho y el giro.
  - `ErrorEscena(ValueError)`: su mensaje es para mostrarlo en el panel.
  - `Pedido`: dataclass con `semilla: int, ocupacion: float | None = None, hora: str | None = None, clima: str | None = None, fecha: str | None = None, cambios: list = field(default_factory=list)`.
  - Cada cambio es uno de:
    - `{"tipo": "poner", "puesto": 124, "colocacion": "sobre_linea", "lado": 1}`
    - `{"tipo": "quitar", "puesto": 124}`
    - `{"tipo": "pasillo", "x": 900.0, "y": 1500.0}`
  - `validar_pedido(pedido) -> None`.
  - `colocar(puesto, colocacion, lado=1) -> dict`, con claves `x, y, yaw, estado` y `desorden` si aplica.
  - `armar_plan(pedido, catalogo=None) -> dict`: como `armado_base`, con `avisos` y una lista `manuales` con los `id` de las motos puestas a mano.

- [ ] **Step 1: Escribir las pruebas que fallan**

Ayudas de las pruebas: `armar(**campos)` llama `armar_plan(Pedido(semilla=1001, **campos), catalogo)`; `poner(p, colocacion, lado=1)` arma el cambio; `moto(a, id)` busca la moto; `puesto(id)` busca el puesto. El puesto 124 tiene vecinos a los dos lados (123 y 125), y `y = 356` cae en un pasillo.

```python
class PruebasMotos(unittest.TestCase):
    def test_sin_cambios_es_el_plan_base(self):
        a = ds.armar_plan(ds.Pedido(semilla=1001), catalogo)
        self.assertEqual(a["escena"]["motos"], ds.armado_base(1001, catalogo=catalogo)["escena"]["motos"])

    def test_colocaciones(self):
        p = puesto(124)
        c, s = cos(p["yaw"]), sin(p["yaw"])         # en radianes
        m = ds.colocar(p, "sobre_linea", -1)
        self.assertAlmostEqual(-(m["x"] - p["cx"]) * s + (m["y"] - p["cy"]) * c, -40)
        self.assertEqual((m["estado"], m["desorden"]), ("mal_puesta", "sobre_linea"))
        m = ds.colocar(p, "afuera")
        self.assertAlmostEqual((m["x"] - p["cx"]) * c + (m["y"] - p["cy"]) * s, -75)
        self.assertAlmostEqual(ds.colocar(p, "torcida", -1)["yaw"], p["yaw"] - 22)
        self.assertEqual(ds.colocar(p, "bien")["estado"], "puesto")

    def test_reemplaza_la_moto_del_puesto(self):
        a = armar(ocupacion=1.0, cambios=[poner(124, "torcida")])
        self.assertEqual(sum(m["id"] == 124 for m in a["escena"]["motos"]), 1)
        self.assertEqual(moto(a, 124)["desorden"], "torcida")

    def test_choque_quita_la_vecina_y_avisa(self):
        a = armar(ocupacion=1.0, cambios=[poner(124, "sobre_linea", 1)])
        self.assertTrue(any("se quitó la moto del puesto" in t for t in a["avisos"]))

    def test_quitar(self):
        a = armar(ocupacion=1.0, cambios=[poner(124, "bien"), {"tipo": "quitar", "puesto": 124}])
        self.assertFalse(any(m["id"] == 124 for m in a["escena"]["motos"]))

    def test_personas_que_chocan_se_quitan(self):
        # coloca una moto sobre una persona a pie de la semilla: ya no está y las demás no cambian
        ...

    def test_pasillo_con_el_lote_lleno(self):
        a = armar(ocupacion=1.0, cambios=[{"tipo": "pasillo", "x": 900.0, "y": 356.0}])
        m = [m for m in a["escena"]["motos"] if m["estado"] == "pasillo" and m["id"] in a["manuales"]]
        self.assertEqual(len(m), 1)
        self.assertIn(m[0]["id"], ACTORES_LIBRES)

    def test_pasillo_dentro_de_un_puesto_se_rechaza(self):
        with self.assertRaisesRegex(ds.ErrorEscena, "dentro del puesto"):
            armar(cambios=[{"tipo": "pasillo", "x": puesto(124)["cx"], "y": puesto(124)["cy"]}])

    def test_es_determinista(self):
        self.assertEqual(armar(cambios=[poner(124, "torcida")]), armar(cambios=[poner(124, "torcida")]))

    def test_pedidos_invalidos(self):
        for pedido in (dict(hora="25:00"), dict(hora="8:30"), dict(hora="04:00"), dict(hora="23:00"),
                       dict(clima="nieve"), dict(ocupacion=1.5), dict(ocupacion=-0.1),
                       dict(cambios=[poner(0, "bien")]), dict(cambios=[poner(341, "bien")]),
                       dict(cambios=[poner("abc", "bien")]), dict(cambios=[poner(5, "volando")]),
                       dict(cambios=[{"tipo": "otra"}])):
            with self.subTest(pedido), self.assertRaises(ds.ErrorEscena):
                ds.validar_pedido(ds.Pedido(semilla=1001, **pedido))
```

- [ ] **Step 2: Comprobar que fallan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasMotos -v`
Expected: FAIL con `module 'demo_escena' has no attribute 'Pedido'`

- [ ] **Step 3: Implementar**

- `colocar`: misma fórmula de `agregar_desorden`: `x = cx + da*c - db*s`, `y = cy + da*s + db*c`, `yaw = p["yaw"] + dyaw`.
- `armar_plan` aplica los cambios en orden sobre `armado_base`, así la última palabra sobre un puesto gana.
- Cada moto nueva usa `random.Random(f"demo-{semilla}-{k}")`, con `k` su posición en la lista de cambios, para sortear modelo, color e inclinación. Así repetir el pedido da la misma moto. `inclinacion` va en el rango `INCLINACION`.
- Choques: `poligono_moto(info, x, y, yaw, SEPARACION / 2)` contra las otras motos con `separados`. La moto que choca se quita, con el aviso "se quitó la moto del puesto N para que cupiera".
- Topes: si la huella (`baja=True`) toca un tope, la moto se corre hacia el pasillo de 5 en 5 cm, hasta 30 cm. Si aún toca, `ErrorEscena`.
- Pasillo: el actor sale de `ACTORES_LIBRES`. Si no hay ninguno libre, se quita la moto de uno de esos puestos que no sea manual, con aviso. `yaw` es 90 si `x < 215` y 0 si no. El punto debe estar dentro del lote y fuera de todo `rect` de puesto.
- Personas: se quitan las que están con una moto quitada (`g["moto"]`) y las que chocan con la moto nueva (`personas.cuadro` contra `poligono_moto(..., baja=True)`). Las demás no cambian.

- [ ] **Step 4: Comprobar que pasan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasMotos -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add pipeline/demo_escena.py pipeline/test_demo.py
git commit -m "Demo: pedido de escena y motos puestas a mano"
```

---

### Task 5: Verdad y calificación

**Files:**
- Modify: `pipeline/demo_escena.py`
- Modify: `pipeline/test_demo.py`

**Interfaces:**
- Produces:
  - `REFERENCIA = (195.0, 65.0)`, `HOLGURA_ANCHO = 5.0`, `HOLGURA_LARGO = 10.0`.
  - `cabe_referencia(puesto, polys, referencia=REFERENCIA) -> bool`.
  - `verdad_puestos(escena, mapa, catalogo) -> np.ndarray`: `"ocupado"`, `"invadido"` o `"libre"` por puesto.
  - `calificar(verdad, estado) -> str`: `"acierto"`, `"falla"` o `"duda"`.
  - `calificar_pasillo(moto, fuera) -> str`: `"acierto"` o `"falla"`.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
class PruebasVerdad(unittest.TestCase):
    def test_reproduce_la_medicion_de_validacion(self):
        invadidos = propias = 0
        for s in ev.escenas_de("val"):
            escena, _ = plan_completo(s, catalogo=catalogo)
            invadidos += int((ds.verdad_puestos(escena, mapa, catalogo) == "invadido").sum())
            # cada moto mal puesta: su puesto no admite la moto de referencia
            propias += ...
        self.assertEqual(invadidos, 234)
        self.assertEqual(propias, 1858)

    def test_lote_vacio_todo_libre(self):
        self.assertEqual(set(ds.verdad_puestos({"motos": []}, mapa, catalogo)), {"libre"})

    def test_calificar(self):
        for verdad, estado, esperado in (("ocupado", "ocupado", "acierto"), ("invadido", "ocupado", "acierto"),
                                         ("ocupado", "libre", "falla"), ("invadido", "libre", "falla"),
                                         ("libre", "libre", "acierto"), ("libre", "ocupado", "falla"),
                                         ("ocupado", "sin_confirmar", "duda"), ("libre", "sin_confirmar", "duda")):
            self.assertEqual(ds.calificar(verdad, estado), esperado)

    def test_pasillo_a_tres_metros(self):
        moto = dict(x=1000.0, y=1000.0)
        self.assertEqual(ds.calificar_pasillo(moto, [(1299.0, 1000.0)]), "acierto")
        self.assertEqual(ds.calificar_pasillo(moto, [(1301.0, 1000.0)]), "falla")
        self.assertEqual(ds.calificar_pasillo(moto, []), "falla")
```

- [ ] **Step 2: Comprobar que fallan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasVerdad -v`
Expected: FAIL con `module 'demo_escena' has no attribute 'verdad_puestos'`

- [ ] **Step 3: Implementar**

`cabe_referencia` prueba una rejilla de 5 posiciones a lo largo por 7 a lo ancho (`np.linspace`), con `rango_a = max(0, (L - largo) / 2 + 10)` y `rango_b = max(0, (W - ancho) / 2 + 5)`. Cada posición es `huella(caja, x, y, p["yaw"])`, comparada con `separados` contra los polígonos completos (`poligono_moto(info, x, y, yaw)`) a menos de 450 cm. La cuenta de 234 sale de esta rejilla exacta.

`calificar_pasillo` usa `evaluar_puestos.CERCA_FUERA`. `evaluar_puestos.py` no se modifica.

- [ ] **Step 4: Comprobar que pasan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasVerdad -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add pipeline/demo_escena.py pipeline/test_demo.py
git commit -m "Demo: verdad con puestos invadidos y calificación"
```

---

### Task 6: Resultado, guardado e historial

**Files:**
- Modify: `pipeline/demo_ronda.py`
- Modify: `pipeline/test_demo.py`

**Interfaces:**
- Consumes: `Lector`, `verdad_puestos`, `calificar`, `calificar_pasillo`, `puestos.votos`, `puestos.informe`, `puestos.dibujar_vista`, `puestos.dibujar_mapa`, `vigilar_puestos.guardar_atomico`.
- Produces:
  - `armar_resultado(pedido, armado, lectura, mapa, catalogo, vistas, pesos, puestos_elegidos=()) -> dict`, con estas claves:
    - `id`: `f"{ahora:%Y%m%d-%H%M%S}_s{semilla}"`.
    - `semilla`, `pedido`, `clima` (`hora`, `clima`, `franja`), `avisos`.
    - `respuestas`: `{puesto, estado, prob, verdad, calificacion, camaras: {c: {cubre, voto}}}`, una por cada puesto de los cambios o de `puestos_elegidos`.
    - `vecinos`: las mismas claves sin `camaras`, para cada puesto invadido.
    - `pasillo`: `{x_m, y_m, calificacion}`, por cada moto manual en un pasillo.
    - `lote`: lo de `puestos.informe` sin sus listas, más `verdad: {libres, ocupados, invadidos, motos, fuera_de_puesto}`.
    - `puestos`: `{id, estado, prob, verdad, calificacion}`, los 340.
    - `fuera_de_puesto`: `[{x_m, y_m}]`.
    - `conteo`: `{aciertos, fallas, dudas}` de los 340.
    - `tiempos`: segundos por paso.
  - `dibujar_lectura(vista, imagen, estados, detecciones, elegidos=()) -> np.ndarray`: `dibujar_vista`, más cajas de YOLO y los elegidos resaltados.
  - `guardar_ronda(carpeta, resultado, imagenes, lectura, mapa, vistas) -> Path`: `A.jpg`, `B.jpg`, `C.jpg`, `A_lectura.jpg`, `B_lectura.jpg`, `C_lectura.jpg`, `mapa.png` y, de último, `ronda.json`.
  - `listar_rondas(carpeta) -> list[dict]`: las más recientes primero.
  - `leer_ronda(carpeta, id) -> dict | None`.
  - `siguiente_semilla(carpeta) -> int`.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
class PruebasResultado(unittest.TestCase):
    def test_resultado_de_una_escena(self):
        r = resultado_de_prueba(cambios=[poner(124, "sobre_linea", 1)])
        self.assertEqual(sum(r["conteo"].values()), 340)
        self.assertEqual(len(r["puestos"]), 340)
        self.assertEqual(r["respuestas"][0]["puesto"], 124)
        self.assertEqual(r["respuestas"][0]["verdad"], "ocupado")
        self.assertEqual(set(r["respuestas"][0]["camaras"]), {"A", "B", "C"})
        json.dumps(r)       # todo debe poder guardarse en JSON

    def test_guardar_y_listar(self):
        carpeta = guardar_prueba()
        self.assertTrue((carpeta / r["id"] / "A_lectura.jpg").exists())
        self.assertEqual(dr.listar_rondas(carpeta)[0]["id"], r["id"])
        self.assertEqual(dr.leer_ronda(carpeta, r["id"])["semilla"], r["semilla"])

    def test_historial_ignora_rondas_a_medias_o_danadas(self):
        (carpeta / "20261102-120000_s1001").mkdir()         # sin ronda.json
        (carpeta / "20261102-120100_s1002").mkdir()
        (carpeta / "20261102-120100_s1002" / "ronda.json").write_text("{roto", encoding="utf-8")
        self.assertEqual([r["id"] for r in dr.listar_rondas(carpeta)], [r["id"]])

    def test_siguiente_semilla(self):
        self.assertEqual(dr.siguiente_semilla(carpeta_vacia), 1001)
        self.assertEqual(dr.siguiente_semilla(carpeta_con_ronda_1004), 1005)
```

- [ ] **Step 2: Comprobar que fallan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasResultado -v`
Expected: FAIL con `module 'demo_ronda' has no attribute 'armar_resultado'`

- [ ] **Step 3: Implementar**

Los tipos de NumPy se convierten a `int`, `float` y `str` de Python. `guardar_atomico` viene de `vigilar_puestos.py`. La carpeta no entra en git porque `runs/` ya está ignorada.

- [ ] **Step 4: Comprobar que pasan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasResultado -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add pipeline/demo_ronda.py pipeline/test_demo.py
git commit -m "Demo: resultado de la ronda e historial"
```

---

### Task 7: Sesión con Unreal

**Files:**
- Modify: `pipeline/demo_ronda.py`
- Modify: `pipeline/test_demo.py`

**Interfaces:**
- Consumes: `Recursos`, `cargar_recursos`, `preparar_visor`, `restaurar_visor`, `mover_visor`, `marcadores_visibles`, `aplicar_escena`, `capturar_escena`, `armar_plan`, `armar_resultado`, `guardar_ronda`.
- Produces:
  - `SinUnreal(RuntimeError)`: su mensaje es para mostrarlo en el panel.
  - `FALLOS_UNREAL = (OSError, ErrorUnreal, visor.ErrorVisor)`.
  - `Sesion(lector=None, fabrica_unreal=None, carpeta=CARPETA)` con:
    - `avance`: callable que recibe el nombre del paso.
    - `conectada -> bool`.
    - `conectar() -> None`.
    - `aplicar(pedido) -> dict`: el armado.
    - `preguntar(pedido, puestos_elegidos=()) -> dict`: el resultado, ya guardado.
    - `ir_a(vista) -> None`, con vista `"general"`, `"A"`, `"B"`, `"C"` o `"puesto:124"`.
    - `cerrar() -> None`.
  - CLI: `demo_ronda.py --semilla N [--hora H] [--clima C] [--ocupacion F] [--poner P:COLOCACION:LADO] [--quitar P]`.

- [ ] **Step 1: Escribir las pruebas que fallan**

Con `unittest.mock.patch` sobre `aplicar_escena`, `capturar_escena`, `preparar_visor` y `cargar_recursos`:

```python
class PruebasSesion(unittest.TestCase):
    def test_no_reaplica_si_el_pedido_no_cambio(self):
        s.aplicar(pedido); s.preguntar(pedido)
        self.assertEqual(aplicar_escena.call_count, 1)

    def test_reaplica_si_el_pedido_cambio(self):
        s.aplicar(pedido); s.preguntar(replace(pedido, hora="20:30"))
        self.assertEqual(aplicar_escena.call_count, 2)

    def test_se_cae_unreal_y_vuelve(self):
        capturar_escena.side_effect = URLError("refused")
        with self.assertRaises(dr.SinUnreal):
            s.preguntar(pedido)
        self.assertFalse(s.conectada)
        self.assertEqual(visor._ref_consola, {})
        capturar_escena.side_effect = None
        s.conectar()
        self.assertTrue(s.conectada)
        self.assertEqual(fabrica.call_count, 2)        # sesión MCP y recursos nuevos

    def test_no_guarda_ronda_si_falla(self):
        ...
        self.assertEqual(dr.listar_rondas(carpeta), [])

    def test_vuelve_a_la_ultima_vista(self):
        s.ir_a("puesto:124"); pose = mover_visor.call_args
        s.preguntar(pedido)
        self.assertEqual(mover_visor.call_args, pose)

    def test_vista_invalida(self):
        with self.assertRaises(ds.ErrorEscena):
            s.ir_a("puesto:999")
```

- [ ] **Step 2: Comprobar que fallan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasSesion -v`
Expected: FAIL con `module 'demo_ronda' has no attribute 'Sesion'`

- [ ] **Step 3: Implementar**

- `conectar`: `Unreal(timeout=TIMEOUT_UNREAL)`, comprueba `NIVEL`, `cargar_recursos`, oculta marcadores, `preparar_visor` y aplica `INMERSIVO` si se decidió en la tarea 3.
- Todo uso de Unreal pasa por un método privado que atrapa `FALLOS_UNREAL`, limpia `self.r` y `visor._ref_consola`, y lanza `SinUnreal`.
- `preguntar` avisa los pasos `"escena"`, `"camaras"`, `"yolo"`, `"puestos"`, `"listo"`, llena `tiempos`, reaplica si `pedido != self.aplicado` y solo guarda al final. Si el detector dejó un `aviso`, va en `avisos` del resultado.
- `ir_a` guarda la última vista. `"general"` usa origen `(1320, -900, 1500)` mirando al centro del lote. `"puesto:N"` usa origen `(cx - 600 cos yaw, cy - 600 sin yaw, 260)` mirando a `(cx, cy, 60)`, con `rotacion_hacia`. `A`, `B` y `C` usan `r.poses`.

- [ ] **Step 4: Comprobar que pasan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasSesion -v`
Expected: PASS

- [ ] **Step 5: Comprobar con Unreal**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/demo_ronda.py --semilla 1001 --hora 20:30 --clima lluvia_ligera --ocupacion 0.5 --poner 124:torcida:1`
Expected: imprime la respuesta del puesto 124 y crea su carpeta en `runs/demo/`. Revisa `A_lectura.jpg`: las cajas y los puestos caen sobre las motos. Ajusta a ojo la vista general si hace falta.

- [ ] **Step 6: Commit**

```bash
git add pipeline/demo_ronda.py pipeline/test_demo.py
git commit -m "Demo: sesión con Unreal y ronda por línea de comandos"
```

---

### Task 8: Servidor del panel

**Files:**
- Create: `pipeline/panel_demo.py`
- Create: `pipeline/sesion_falsa.py`
- Modify: `pipeline/test_demo.py`

**Interfaces:**
- Consumes: la interfaz de `Sesion`, `Pedido`, `armar_plan`, `verdad_puestos`, `listar_rondas`, `leer_ronda`, `siguiente_semilla`.
- Produces:
  - `SesionFalsa(fallar_en=None)`: misma interfaz de `Sesion`, con una escena de validación, sus imágenes y las detecciones guardadas. `fallar_en` lanza `SinUnreal` en esa operación, y `operaciones` lista lo que se le pidió.
  - `Panel(sesion, carpeta, ventana=None)`:
    - `estado() -> dict`.
    - `lanzar(nombre, funcion) -> bool`: `False` si ya hay una operación.
    - `cambiar_escena(datos) -> list`: avisos.
    - `cambiar_moto(datos) -> None`.
    - `preguntar(datos) -> None`.
    - `ir_a(datos) -> None`.
  - `crear_servidor(panel, puerto=8765) -> ThreadingHTTPServer`, enlazado solo a `127.0.0.1`.
  - Rutas:

| Método | Ruta | Cuerpo | Respuesta |
|---|---|---|---|
| GET | `/` | | `pipeline/panel/index.html` |
| GET | `/api/estado` | | Ver abajo |
| GET | `/api/mapa` | | `lote` y puestos con `id, rect, cx, cy, modulo, camaras` (cuántas lo ven) |
| GET | `/api/rondas` | | `listar_rondas` |
| GET | `/api/rondas/<id>` | | `ronda.json` |
| GET | `/rondas/<id>/<archivo>` | | Imagen, solo de la lista de `guardar_ronda` |
| POST | `/api/escena` | `{nueva?, hora?, clima?, ocupacion?}` | 202 con `avisos` |
| POST | `/api/moto` | Un cambio de la tarea 4 | 202 |
| POST | `/api/vista` | `{vista}` | 202 |
| POST | `/api/preguntar` | `{puestos}` | 202 |
| POST | `/api/ventana` | `{tamano}` | 200 |
| POST | `/api/terminar` | | 200 |

  - `/api/estado` devuelve: `unreal` (`"conectando"`, `"listo"` o `"sin_conexion"`), `mensaje`, `ocupado`, `paso`, `error`, `avisos`, `pedido`, `opciones` (`climas`, `hora_min`, `hora_max`), `verdad` (340 valores), `manuales`, `motos_pasillo` y `ultima_ronda`.
  - Errores: `ErrorEscena` y JSON roto dan 400 con `{"error": mensaje}`. Una operación en curso da 409.

- [ ] **Step 1: Escribir las pruebas que fallan**

Con el servidor real en un puerto libre y `urllib.request`:

```python
class PruebasPanel(unittest.TestCase):
    def test_estado_inicial(self):
        e = get("/api/estado")
        self.assertEqual(len(e["verdad"]), 340)
        self.assertEqual(e["pedido"]["semilla"], 1001)
        self.assertEqual(e["opciones"]["hora_min"], "05:30")

    def test_entradas_invalidas(self):
        for ruta, cuerpo in (("/api/escena", {"hora": "25:00"}), ("/api/escena", {"ocupacion": 1.5}),
                             ("/api/moto", {"tipo": "poner", "puesto": 0, "colocacion": "bien"}),
                             ("/api/moto", {"tipo": "poner", "puesto": "abc", "colocacion": "bien"}),
                             ("/api/vista", {"vista": "puesto:999"}), ("/api/moto", b"{roto")):
            with self.subTest(ruta=ruta, cuerpo=cuerpo):
                codigo, datos = post(ruta, cuerpo)
                self.assertEqual(codigo, 400)
                self.assertTrue(datos["error"])
        self.assertEqual(sesion.operaciones, [])       # nada llegó a Unreal

    def test_doble_clic_en_preguntar(self):
        self.assertEqual(post("/api/preguntar", {"puestos": [124]})[0], 202)
        self.assertEqual(post("/api/preguntar", {"puestos": [124]})[0], 409)
        esperar_libre()
        self.assertEqual(sesion.operaciones.count("preguntar"), 1)

    def test_nueva_escena_y_ocupacion_borran_lo_manual(self):
        post("/api/moto", {"tipo": "poner", "puesto": 124, "colocacion": "bien"}); esperar_libre()
        _, r = post("/api/escena", {"ocupacion": 0.5}); esperar_libre()
        self.assertTrue(r["avisos"])
        self.assertEqual(get("/api/estado")["manuales"], [])

    def test_hora_conserva_lo_manual(self):
        ...
        self.assertEqual(get("/api/estado")["manuales"], [124])

    def test_nueva_escena_siempre_cambia_de_semilla(self):
        post("/api/escena", {"nueva": True}); esperar_libre()
        post("/api/escena", {"nueva": True}); esperar_libre()     # sin haber preguntado
        self.assertEqual(get("/api/estado")["pedido"]["semilla"], 1003)

    def test_unreal_cae(self):
        sesion.fallar_en = "preguntar"
        post("/api/preguntar", {"puestos": []}); esperar_libre()
        e = get("/api/estado")
        self.assertEqual(e["unreal"], "sin_conexion")
        self.assertTrue(e["error"])

    def test_no_sirve_archivos_fuera_de_la_ronda(self):
        self.assertEqual(codigo(f"/rondas/{id}/../../../CLAUDE.md"), 404)
        self.assertEqual(codigo(f"/rondas/{id}/ronda.json"), 404)
```

- [ ] **Step 2: Comprobar que fallan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasPanel -v`
Expected: FAIL con `No module named 'panel_demo'`

- [ ] **Step 3: Implementar**

- Las operaciones corren en un hilo. `lanzar` usa un candado sin esperar.
- `Sesion.avance` actualiza `paso`.
- La validación ocurre antes de lanzar el hilo, en el mismo hilo de la solicitud.
- La semilla nueva es `max(siguiente_semilla(carpeta), pedido.semilla + 1)`: una escena aplicada sin preguntar no deja ronda guardada.
- `/api/estado` se calcula con `armar_plan`, sin Unreal, así el mapa funciona también en modo historial.
- `<id>` debe cumplir `^\d{8}-\d{6}_s\d+$` y `<archivo>` debe estar en la lista fija.
- `main` acepta `--falsa`, que usa `SesionFalsa`, y `--puerto`.
- `/api/terminar` llama `sesion.cerrar()` y apaga el servidor.

- [ ] **Step 4: Comprobar que pasan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasPanel -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add pipeline/panel_demo.py pipeline/sesion_falsa.py pipeline/test_demo.py
git commit -m "Demo: servidor local del panel"
```

---

### Task 9: La página

**Files:**
- Create: `pipeline/panel/index.html`

**Interfaces:**
- Consumes: las rutas de la tarea 8.
- Produces: la página, sin archivos adicionales ni nada de internet.

Requisitos que el diseño fija:

- Mapa en SVG desde `/api/mapa`, con la orientación de `dibujar_mapa`: X a la derecha, Y hacia abajo.
- Colores: libre `#46BE5A`, ocupado `#D73C3C`, sin confirmar `#F0BE00`, fondo `#EBEBEB`.
- Antes de preguntar el mapa usa colores neutros, resalta las motos manuales y dice que es el plan, no lo que dijo el modelo.
- Los tres tamaños de la sección 5.7: mapa pequeño, preparación y resultado.
- Controles: Nueva escena, hora (`05:30` a `22:30`), clima, ocupación, Aplicar escena, número de puesto, colocación, lado, Poner moto, Quitar moto, poner en pasillo con clic fuera de los puestos, vistas general, A, B y C.
- Clic en un puesto: lo selecciona y lleva Unreal allí.
- Al cambiar la ocupación con motos manuales, pide confirmar.
- El resultado muestra lo de la sección 5.6, incluido el texto "imágenes sintéticas; escena nueva, nunca usada para entrenar".
- En el resultado, el mapa marca los puestos con falla.
- Al pasar sobre un puesto se ve cuántas cámaras lo ven.
- El historial muestra la calificación de cada ronda y suma aciertos, fallas y dudas de la sesión.
- Botón Terminar demostración, que llama `/api/terminar`.
- Pie permanente: "imágenes sintéticas, medido solo en simulación".
- Sin Unreal, muestra el mensaje del estado y deja abrir el historial.
- Mientras `ocupado` es verdadero, los botones quedan bloqueados y se ven los pasos.
- Consulta `/api/estado` cada 700 ms, de modo que recargar la página en plena ronda recupera el avance.

- [ ] **Step 1: Implementar la página**

- [ ] **Step 2: Arrancar con la sesión falsa**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/panel_demo.py --falsa`
Expected: el servidor queda en `http://127.0.0.1:8765`

- [ ] **Step 3: Recorrer el guion en un navegador**

Prueba a 1536×864, en los tres tamaños: seleccionar por clic y por número, cambiar hora y clima, poner, quitar, preguntar, ver el resultado, recargar en plena ronda, abrir el historial y provocar un fallo con `fallar_en`.
Expected: los 340 puestos se ven y se pueden elegir, nada queda fuera de pantalla, y el resultado muestra respuesta, verdad y las 3 cámaras.

- [ ] **Step 4: Comprobar que no usa internet**

Revisa las solicitudes de red y la consola del navegador.
Expected: solo solicitudes a `127.0.0.1` y ningún error en consola.

- [ ] **Step 5: Commit**

```bash
git add pipeline/panel/index.html
git commit -m "Demo: página del panel"
```

---

### Task 10: Ventanas y arranque

**Files:**
- Create: `pipeline/ventanas_demo.py`
- Create: `AbrirDemo.bat`
- Modify: `pipeline/panel_demo.py`
- Modify: `pipeline/test_demo.py`

**Interfaces:**
- Consumes: `/api/ventana`, `Sesion.conectar`, `AbrirUnreal.bat`.
- Produces:
  - `tamanos(ancho, alto) -> dict`: `{"mapa": (x, y, w, h), "preparacion": ..., "resultado": ...}`.
  - `abrir_panel(url) -> Popen`: Edge con `--app=<url>` y `--user-data-dir=runs/demo/perfil_edge`.
  - `buscar_ventana(titulo) -> int`.
  - `fijar_encima(hwnd, x, y, w, h) -> None`: `SetWindowPos` con `HWND_TOPMOST`.
  - `vigilar_editor(detener: threading.Event) -> None`: cada 5 s restaura el editor si está minimizado (`IsIconic`, `ShowWindow(h, 4)`) y mantiene `SetThreadExecutionState(0x80000003)`.

- [ ] **Step 1: Escribir la prueba que falla**

```python
class PruebasVentanas(unittest.TestCase):
    def test_tamanos(self):
        t = vd.tamanos(1536, 864)
        self.assertLessEqual(t["preparacion"][2], 1536 * 0.42)
        self.assertEqual(t["preparacion"][0] + t["preparacion"][2], 1536)       # pegado a la derecha
        self.assertGreater(t["resultado"][2], 1536 * 0.9)
        self.assertLess(t["mapa"][2], t["preparacion"][2])
        for x, y, w, h in t.values():
            self.assertLessEqual(y + h, 864)
```

- [ ] **Step 2: Comprobar que falla**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasVentanas -v`
Expected: FAIL con `No module named 'ventanas_demo'`

- [ ] **Step 3: Implementar**

- El proceso se declara consciente de la escala de pantalla antes de medir (`SetProcessDpiAwarenessContext`).
- `panel_demo.py` sin `--falsa`: levanta el servidor, abre el panel, lanza `vigilar_editor` y reintenta `conectar` cada 5 s.
- A los 120 s sin conexión, `mensaje` dice que, si Unreal muestra "Restaurar paquetes", hay que omitirlo.
- Si no aparece Unreal, el panel queda en modo historial.

`AbrirDemo.bat`:

```bat
@echo off
cd /d "%~dp0"
tasklist /fi "imagename eq UnrealEditor.exe" | find /i "UnrealEditor.exe" >nul || call AbrirUnreal.bat
pipeline\.venv\Scripts\python.exe -I -X utf8 pipeline\panel_demo.py
```

- [ ] **Step 4: Comprobar que pasa**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasVentanas -v`
Expected: PASS

- [ ] **Step 5: Comprobar con Unreal desde cero**

Con todo cerrado, doble clic en `AbrirDemo.bat`. Luego: aplicar una escena, poner una moto, preguntar, minimizar Unreal a propósito, cerrar el panel con Terminar demostración. Después abre el panel con Unreal cerrado.
Expected: el panel queda encima, Unreal vuelve solo si se minimiza, la ronda termina, al terminar vuelven la vista normal y los marcadores, y sin Unreal abre el historial.

- [ ] **Step 6: Commit**

```bash
git add pipeline/ventanas_demo.py pipeline/panel_demo.py pipeline/test_demo.py AbrirDemo.bat
git commit -m "Demo: ventanas del panel y arranque con doble clic"
```

---

### Task 11: Deseable, más parámetros de escena

Solo si Camilo lo confirma.

**Files:**
- Modify: `Scripts/motos.py:333-380`
- Modify: `Scripts/personas.py:60-69`
- Modify: `pipeline/demo_escena.py`
- Modify: `pipeline/panel_demo.py`
- Modify: `pipeline/panel/index.html`
- Modify: `pipeline/test_demo.py`

**Interfaces:**
- Produces:
  - `plan_escena(semilla, ocupacion=None, puestos=None, catalogo=None, desorden=True)`: con `False` no llama a `agregar_desorden`.
  - `plan_completo(semilla, ocupacion=None, catalogo=None, desorden=True)`.
  - `Pedido` agrega `personas: bool = True`, `desorden: bool = True` y `hojas: int | None = None` (de 1 a 4 capas, `None` = las de la semilla). Los cambios `poner` aceptan `modelo` y `color`.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
class PruebasOpciones(unittest.TestCase):
    def test_dataset_no_cambia(self):
        self.assertEqual(hash_de_planes(range(1, 21)), HUELLA_ANTES)      # calculada antes de tocar motos.py

    def test_sin_desorden(self):
        a = armar(desorden=False)
        self.assertEqual({m["estado"] for m in a["escena"]["motos"]}, {"puesto"})

    def test_sin_personas(self):
        self.assertEqual(armar(personas=False)["gente"], [])

    def test_hojas(self):
        self.assertEqual(len(armar(hojas=2)["hojas"]), 2)

    def test_modelo_y_color(self):
        m = moto(armar(cambios=[dict(poner(124, "bien"), modelo="pulsar_135_ls", color="rojo")]), 124)
        self.assertEqual((m["modelo"], m["color"]), ("pulsar_135_ls", "rojo"))

    def test_modelo_invalido(self):
        with self.assertRaises(ds.ErrorEscena):
            ds.validar_pedido(ds.Pedido(semilla=1001, cambios=[dict(poner(124, "bien"), modelo="otro")]))
```

- [ ] **Step 2: Comprobar que fallan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasOpciones -v`
Expected: FAIL en todas salvo `test_dataset_no_cambia`

- [ ] **Step 3: Implementar y agregar los controles al panel**

La fecha ya pasa por `Pedido.fecha`: solo falta su control y validarla con `date.fromisoformat`.

- [ ] **Step 4: Comprobar que pasan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasOpciones -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add Scripts/motos.py Scripts/personas.py pipeline/demo_escena.py pipeline/panel_demo.py pipeline/panel/index.html pipeline/test_demo.py
git commit -m "Demo: más parámetros de escena"
```

---

### Task 12: Deseable, cámara apagada y comparar rondas

Solo si Camilo lo confirma.

**Files:**
- Modify: `pipeline/demo_ronda.py`
- Modify: `pipeline/panel_demo.py`
- Modify: `pipeline/panel/index.html`
- Modify: `pipeline/test_demo.py`

**Interfaces:**
- Produces:
  - `releer(lectura, vistas, pesos, apagadas) -> dict`: `lectura` nueva sin esas cámaras, sin capturar ni correr YOLO, más la clave `cubiertos` (arreglo de 340). Requiere guardar `detecciones.npz` en la carpeta de la ronda.
  - `comparar_rondas(a, b) -> list`: `{puesto, antes, despues}` de los puestos que cambiaron.
  - Rutas `POST /api/releer` con `{ronda, apagadas}`, y `GET /api/comparar/<a>/<b>`, que rechaza rondas de semillas distintas.

- [ ] **Step 1: Escribir las pruebas que fallan**

```python
class PruebasReleer(unittest.TestCase):
    def test_puestos_sin_camara(self):
        for apagada, sin_camara in (("A", 25), ("B", 32), ("C", 0)):
            r = dr.releer(lectura, vistas, pesos, [apagada])
            self.assertEqual(int((~r["cubiertos"]).sum()), sin_camara)
            self.assertNotIn("libre", set(r["estados"][~r["cubiertos"]].tolist()))

    def test_todas_encendidas_no_cambia(self):
        np.testing.assert_allclose(dr.releer(lectura, vistas, pesos, [])["prob"], lectura["prob"])

    def test_comparar(self):
        self.assertEqual(dr.comparar_rondas(a, b), [dict(puesto=124, antes="libre", despues="ocupado")])
```

- [ ] **Step 2: Comprobar que fallan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasReleer -v`
Expected: FAIL con `module 'demo_ronda' has no attribute 'releer'`

- [ ] **Step 3: Implementar y agregar los controles al panel**

`releer` suma solo los rasgos de las cámaras encendidas y calcula `luz_puestos` y `motos_fuera` con ellas. La lista de vistas siempre conserva el orden A, B, C.

- [ ] **Step 4: Comprobar que pasan**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py PruebasReleer -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add pipeline/demo_ronda.py pipeline/panel_demo.py pipeline/panel/index.html pipeline/test_demo.py
git commit -m "Demo: apagar una cámara y comparar rondas"
```

---

### Task 13: Comprobación final y entrega

**Files:**
- Modify: `pipeline/verificar_demo.py`
- Create: `docs/GUIA_DEMO.md`
- Modify: `CLAUDE.md`
- Modify: `docs/TRASPASO.md`

**Interfaces:**
- Consumes: todo lo anterior.
- Produces: subcomandos `rondas --rondas 30` e `integridad`. `equivalencia` y `seguidas` pasan a usar `Sesion`.

- [ ] **Step 1: Ampliar `verificar_demo.py`**

- `rondas`: `random.Random(2026)`, semillas desde la 5001, y por ronda sortea hora, uno de los 5 climas, ocupación entre 0,05, 0,5 y 0,9, y colocación entre las 4, más una ronda de cada 6 en el pasillo.
- `integridad`: compara los SHA-256 con `runs/demo/huellas.json`, y `runs/puestos/evaluacion_val.json` con `runs/demo/linea_base_val.json`.

- [ ] **Step 2: Correr todas las pruebas sin Unreal**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/test_demo.py`
Expected: `OK`

- [ ] **Step 3: Repetir la equivalencia con el código final**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/verificar_demo.py equivalencia --semillas 10`
Expected: diferencia de 1 punto de acierto o menos.

- [ ] **Step 4: 30 rondas seguidas**

Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/verificar_demo.py rondas --rondas 30`
Expected: `30 de 30 rondas`

- [ ] **Step 5: Comprobar que nada entrenado cambió**

Corre `pipeline/evaluar_puestos.py --conjunto val` y después:
Run: `pipeline/.venv/Scripts/python.exe -I -X utf8 pipeline/verificar_demo.py integridad`
Expected: `Huellas iguales. Validación igual.`

- [ ] **Step 6: Comprobar que la captura del dataset sigue igual**

Repite el paso 8 de la tarea 1, con otra carpeta de salida.
Expected: el mismo criterio de ese paso.

- [ ] **Step 7: Escribir la guía**

`docs/GUIA_DEMO.md`, de una página, para quien no sabe Unreal:
- Antes de empezar: cerrar programas pesados, conectar Chrome Remote Desktop con la opción de ajustar el escritorio apagada y, después, doble clic en `AbrirDemo.bat`.
- Qué hacer si sale "Restaurar paquetes".
- El guion recomendado de la sección 6 del diseño.
- Qué no hacer: minimizar Unreal, mover la vista con el ratón durante una ronda.
- Qué hacer si algo falla: la tabla de la sección 5.8.
- Al terminar: Terminar demostración, y al cerrar Unreal no guardar el nivel.

- [ ] **Step 8: Grabar el video de respaldo**

Graba con la herramienta que elija Camilo una ronda bien puesta, una torcida y una sobre la línea, según el guion. Si se va a publicar, debe llevar los créditos de `docs/CREDITOS.md`.
Expected: Camilo aprueba el video.

- [ ] **Step 9: Ensayar por Chrome Remote Desktop**

Camilo hace la demostración completa por Chrome Remote Desktop, desde la red y el equipo de ese día, con alguien viendo.
Expected: esa persona ve Unreal y el panel, y Camilo completa el guion sin ayuda.

- [ ] **Step 10: Actualizar la documentación**

- `CLAUDE.md`: fila de `AbrirDemo.bat`, sección de la demostración y fila de `pipeline/`.
- `docs/TRASPASO.md`: fase 8.
- Resultados de los pasos 3 y 4 en la sección 7 del diseño.

- [ ] **Step 11: Commit**

```bash
git add pipeline/verificar_demo.py docs/GUIA_DEMO.md CLAUDE.md docs/TRASPASO.md docs/superpowers/specs/2026-11-02-demo-entrega-final-design.md
git commit -m "Demo: comprobación final, guía y documentación"
```
