# ParqueaderoMotos: documento de traspaso

> Escrito el 2026-11-01 para continuar el trabajo desde otra cuenta de Claude Code. Léelo completo antes de tocar
> nada. Complementa (no reemplaza) a `CLAUDE.md` (instrucciones permanentes del proyecto) y a
> `docs/ESPECIFICACION_PARQUEADERO_UNREAL.md` (la especificación: fuente de verdad, con todas las decisiones en la
> sección 10.1). Si algo de aquí contradice al código, manda el código: verifica antes de afirmar.

---

## 1. Qué es el proyecto

Camilo (estudiante, Inteligencia Computacional 2, universidad en **Florencia, Caquetá, Colombia**) necesita un
detector **YOLO** de motos para las 3 cámaras de seguridad del parqueadero de motos de su universidad. No tiene
acceso a los videos reales, así que el proyecto genera **imágenes sintéticas ya etiquetadas** con
**Unreal Engine 5.8**: una réplica del parqueadero (340 puestos, caseta, 3 postes con cámara, árboles, vegetación),
motos reales en posiciones aleatorias, hora y clima amazónicos, y captura desde las cámaras con cajas YOLO
automáticas. El profesor exige OpenCV (se usa para verificar las cajas).

- Responder siempre en **español**. Camilo escribe rápido y con errores de tipeo; interpreta la intención.
- Convenciones: no borrar nada fuera de la carpeta del proyecto; preguntar antes de instalar programas nuevos;
  nombres en español; todo regenerable con scripts en `Scripts/` y `pipeline/`; verificar con números, no solo a ojo.
- Cada fase se cerraba con: capturas en `docs/capturas/`, nivel guardado, commit (cuando Camilo lo pide) y reporte corto.

## 2. Estado actual (2026-11-02)

| Fase (sección 9 de la especificación) | Estado | Commit |
|---|---|---|
| 0. Nivel y base | hecha | `51e8e4f` |
| 1. Lote (greybox, 340 puestos) | hecha | `d54eeae`, `f0d7cd0` |
| 2. Entorno y cámaras | hecha y **luego rehecha** con los datos de Camilo (ver 6) | `0c523a9`, `4610d16`, `cec1cc2` |
| 3. Motos (pool de 340, poblado por semilla) | hecha; luego modelos reales | `ae714f9`, `b531923` |
| Materiales realistas (foto del lote) | hecho | `b41e31b` |
| 4. Cielo, clima y hora | hecha | `16dd4ca` |
| 5. Captura y anotación automática | hecha (51 imágenes revisadas) | `4f692b8` |
| Entorno de Camilo (caseta, postes, 12 árboles, vegetación) | hecho | `cec1cc2` |
| Realismo (charcos, manchas, fondo) | hecho | `e0f98ad` |
| Personas, motos en desorden, flechas, entrada, hojas por todo el lote | hecho (2026-11-01) | `77be69a` |
| 6. Dataset completo y modelo final | hecha (2026-11-02): 3000 imágenes y `runs/motos/final/weights/best.pt` | `6d2b294`, `726d291` |
| 7. Puestos libres con las 3 cámaras | hecha (2026-11-02): `pipeline/puestos.py`, `pipeline/vigilar_puestos.py`, `pipeline/evaluar_puestos.py` | rama `fase-7-puestos-libres` |
| 8. Demostración de la entrega final | construida (2026-11-02), falta la comprobación final y lo que pide Chrome Remote Desktop: `AbrirDemo.bat`, `pipeline/panel_demo.py`, `docs/GUIA_DEMO.md`; pendientes en `.superpowers/sdd/2026-11-02-demo-entrega-final/progress.md` | rama `fase-8-demo` |

### Fase 7: puestos libres

Camilo aclaró el 2026-11-02 que el objetivo del trabajo no es solo detectar motos: es saber en todo momento cuántos
puestos hay libres, dónde están y cuántas motos hay. Método, comandos, resultados y límites en la sección "Puestos
libres" de `CLAUDE.md`. Decisiones tomadas por el camino:

- Las cajas del dataset son amodales (malla completa recortada a la imagen), así que la moto se compara con la caja
  que ocuparía parada en el puesto, y no con la huella en el piso.
- El dataset mueve cada cámara hasta 1° (`JITTER_GRADOS`, rms 0,57°), lo que a 40 m son más de 70 cm: por eso cada
  lectura se alinea con las detecciones. El error que queda es de 0,11-0,14° rms.
- La ponderación se aprendió con 201 escenas de validación. Las escenas de prueba se usaron solo para medir. La regla de
  oscuridad nació de mirar hojas de prueba, aunque su umbral se eligió solo en validación: **el conjunto de prueba se
  midió dos veces**, y la segunda no es del todo independiente. La regla no toca el acierto obligado a decidir
  (96,34 %): subió de 87 % a 98 % las escenas con la cuenta real dentro del rango, de 98,14 % a 98,53 % el acierto
  cuando dice libre, y de 5,61 % a 6,75 % los puestos sin confirmar.
- `scipy` no está instalado: la regresión logística (IRLS) y la asignación voraz están hechas con numpy.
- `predict` con una lista de rutas agota la VRAM: hay que pasarle la carpeta (`evaluar_puestos.detectar`).

### Fase 6: estado al cerrar la sesión

- Dataset terminado el 2026-11-02: `dataset/crudo` tiene 1000 escenas (semillas 1-1000), 3000 imágenes y 341.661
  cajas; 1725 de día, 915 de noche y 360 en la transición. `dataset/motos_yolo` tiene train 2097, val 603 y test 300,
  repartidas por escena: ninguna escena aparece en dos conjuntos. Revisión numérica de las 3000: 0 ilegibles, 0 sin
  etiqueta, 0 duplicadas y 0 cajas fuera de rango. La captura terminó sin errores ni reintentos.
- Modelo final: `runs/motos/final/weights/best.pt`. Métricas en la sección "Entrenamiento" de `CLAUDE.md` y en
  `runs/motos/final/evaluacion.json`. Miden imágenes sintéticas, no las cámaras reales.
- `best.pt` y el dataset no van en git: hay una copia en la Release `modelo-final-v1` de GitHub, descargada y
  comparada por SHA-256 el 2026-11-02. Comandos para recuperarla en la sección "Entrenamiento" de `CLAUDE.md`.
- 41 de las 3000 imágenes (1,4 %) quedaron muy oscuras (brillo medio < 55): 37 de día, todas con lluvia o nublado.
  Son tardes cerradas en las que el sol sigue a más de 3° y los reflectores no encienden (p. ej. `e00740_B`, 17:39
  con lluvia fuerte). Se dejaron en el dataset.
- El generador **salta las escenas que ya existen**, así que **después de cualquier cambio del entorno hay que
  borrar `dataset/crudo`** antes de volver a generar.
- Para generar (con el editor abierto, **visible y no minimizado**; ~25-35 s por escena de 3 imágenes):
  ```
  pipeline\.venv\Scripts\python.exe -I -X utf8 pipeline\capturar_dataset.py dataset\crudo --escenas 334 --semilla-inicial 1 > dataset\crudo_log.txt 2>&1
  ```
  (334 escenas = 1002 imágenes, la meta inicial de la especificación; correrlo en segundo plano). Si se corta, el
  mismo comando sigue donde quedó.
- Al terminar:
  ```
  pipeline\.venv\Scripts\python.exe -I -X utf8 pipeline\dibujar_cajas.py dataset\crudo --n 60 --descartadas
  pipeline\.venv\Scripts\python.exe -I -X utf8 pipeline\armar_dataset.py dataset\crudo dataset\motos_yolo
  ```
  Revisar a ojo una muestra de `dataset/crudo/revision/` (verde = anotada, roja = descartada) y comprobar que
  Ultralytics lee el dataset (`from ultralytics.data.utils import check_det_dataset;
  check_det_dataset("dataset/motos_yolo/data.yaml")`). `armar_dataset.py` ya está en git (commit `f3bbe8d`).
- Si se interrumpe la generación a la fuerza, el editor puede quedar con la vista de juego forzada, el antialiasing
  forzado, `Postproceso_Mascara` encendido o los planos azules de los puestos ocultos: restaurar con
  `visor.vista_juego(u, False)`, `visor.consola(u, "ShowFlag.AntiAliasing 2")`, `bEnabled: False` en
  `Postproceso_Mascara` y `capturar_vistas.marcadores_visibles(u, True)`.
- Junto a la generación, correr también `pipeline\vigilar_editor.ps1 dataset\crudo_restauraciones.txt`: mantiene
  despierto el equipo y restaura Unreal si se minimiza, anotando la hora. Las escenas de esas horas hay que revisarlas.
  Al restaurar, la ventana deja de estar maximizada y el visor queda más chico (1293 × 720): no afecta las cajas.
- **Tamaño final (Camilo, 2026-11-01)**: 1002 imágenes (semillas 1-334) y otras 1998 sobre la misma carpeta, con
  `pipeline/cadena_final.ps1`. Para ampliar, seguir desde la semilla 1001 y volver a correr `armar_dataset.py`.
- Archivos sueltos que **no son nuestros** y nunca se han commiteado: `parkinglot.dxf` y `parkinglot.dxf~`
  (de Camilo). No borrarlos ni commitearlos sin preguntar.

## 3. Equipo y herramientas

- Windows 11 Pro, RTX 4060 8 GB (driver 610.88, CUDA hasta 13.3), Ryzen 5 3600, **16 GB de RAM**. No tener el
  editor de Unreal y un entrenamiento YOLO pesado a la vez.
- Unreal Engine 5.8.4 en `C:\Program Files\Epic Games\UE_5.8`. Proyecto Blueprint (sin C++).
- Python 3.11 en `pipeline\.venv` (torch 2.15+cu132, ultralytics 8.4.193, opencv 5.0). Ejecutar siempre con
  `pipeline\.venv\Scripts\python.exe -I -X utf8 <script>` (`-I` aísla; `-X utf8` para los acentos).
- Shell: hay PowerShell y Git Bash. El filtro de seguridad de PowerShell de Claude Code confunde código o mensajes
  con `*` o rutas con `/` con Remove-Item: para commits usar `git commit -F archivo.txt`; para código, archivos .py.
- Firma de commits: terminar el mensaje con `Co-Authored-By: Claude ... <noreply@anthropic.com>` según el recordatorio
  de la sesión. Hacer commit solo cuando Camilo lo pide.

## 4. Conexión con Unreal (MCP) — leer con cuidado

### 4.1 Cómo conectarse (paso a paso, para la cuenta nueva)

Todo ya está configurado en el proyecto; la cuenta de Claude Code no cambia nada de esto. Piezas:

| Pieza | Dónde | Qué hace |
|---|---|---|
| Plugin `ModelContextProtocol` (experimental, viene con UE 5.8) | `C:\Program Files\Epic Games\UE_5.8\Engine\Plugins\Experimental\ModelContextProtocol`; activado en `ParqueaderoMotos.uproject` junto con `AllToolsets` | El editor levanta un servidor MCP por HTTP |
| Auto Start Server | Preferencias del editor → Model Context Protocol; se guarda en `Saved/Config/WindowsEditor/EditorPerProjectUserSettings.ini` (`bAutoStartServer=True`, por usuario de Windows, no va en git) | El servidor arranca solo al abrir el proyecto |
| `AbrirUnreal.bat` | raíz del proyecto | Abre el proyecto con `-ModelContextProtocolStartServer` (arranca el servidor aunque el ajuste anterior se pierda) |
| `.mcp.json` | raíz del proyecto | Le dice a Claude Code que hay un servidor `unreal-mcp` en `http://127.0.0.1:8000/mcp` (tipo `http`) |
| `.claude/settings.json` | proyecto | Activa el plugin de Claude Code `unreal-engine-skills-for-claude-code@claude-plugins-official` (skill `unreal-mcp`) |

Contenido de `.mcp.json` (si se borra, recrearlo así; **no** usar `ModelContextProtocol.GenerateClientConfig`):
```json
{"mcpServers":{"unreal-mcp":{"type":"http","url":"http://127.0.0.1:8000/mcp"}}}
```

Pasos:
1. **Abrir Unreal primero**: doble clic en `AbrirUnreal.bat` (o abrir `ParqueaderoMotos.uproject`). Esperar a que el
   editor cargue el nivel `Parqueadero` (1-2 min). Si sale el selector de proyectos ("Unreal Engine 5.8"), elegir
   ParqueaderoMotos: en el selector no hay servidor.
2. **Comprobar el servidor** (opcional): en `Saved/Logs/ParqueaderoMotos.log` debe aparecer
   `LogModelContextProtocol: Starting MCP server on port 8000`; o en PowerShell
   `Get-NetTCPConnection -LocalPort 8000 -State Listen`. Si no arrancó: en la consola del editor (barra inferior,
   campo "Cmd") escribir `ModelContextProtocol.StartServer`.
3. **Abrir Claude Code en la carpeta** `C:\Users\camil\Documents\ParqueaderoMotos` (después del paso 1). La primera
   vez, Claude Code pregunta si se confía en el servidor `unreal-mcp` del `.mcp.json` del proyecto: aceptar. Puede
   pedir también instalar/activar el plugin de `.claude/settings.json`: aceptar.
4. **Verificar**: escribir `/mcp` en Claude Code; `unreal-mcp` debe salir *connected* (herramientas
   `list_toolsets`, `describe_toolset`, `call_tool`: el servidor funciona en modo de búsqueda de herramientas, con
   55 toolsets). Si sale *failed* (porque Claude Code se abrió antes que Unreal o Unreal se reinició), reconectarlo
   desde ese mismo menú `/mcp` (Reconnect). Claude no puede reconectarlo por su cuenta: lo hace la persona.
5. **Prueba rápida sin depender de `/mcp`** (los scripts no usan la conexión de Claude Code, hablan HTTP directo):
   ```
   pipeline\.venv\Scripts\python.exe -I -X utf8 -c "import sys; sys.path.insert(0,'Scripts'); from unreal_mcp import Unreal, SCENE; print(Unreal().herramienta(SCENE, 'get_current_level'))"
   ```
   Debe imprimir `/Game/Mapas/Parqueadero`.

Protocolo HTTP (lo que hace `Scripts/unreal_mcp.py`, por si hay que depurar): POST JSON-RPC a
`http://127.0.0.1:8000/mcp` → `initialize` → la respuesta trae la cabecera `Mcp-Session-Id` → enviar
`notifications/initialized` con esa cabecera → `tools/call` con `name: "call_tool"` y argumentos
`{"toolset_name": "<Toolset>", "tool_name": "<herramienta>", "arguments": {...}}`, p. ej. toolset
`editor_toolset.toolsets.scene.SceneTools`, herramienta `get_current_level` (ver `herramienta()` en el script; la
respuesta trae el resultado en `content[0].text` como JSON con `returnValue`). El
servidor solo escucha en 127.0.0.1 (misma máquina). Para otro puerto: `-ModelContextProtocolPort=N` al abrir el
editor y cambiar el puerto en `.mcp.json` y en `URL` de `Scripts/unreal_mcp.py`.

Si se clona el proyecto en otra máquina: instalar UE 5.8 desde el Epic Launcher, activar "Auto Start Server" (o usar
`AbrirUnreal.bat`), crear el venv de Python (`CLAUDE.md`, sección Python) y descargar los recursos fuera de git
(sección 10).

### 4.2 Reglas y particularidades de la conexión

- Servidor MCP del plugin **ModelContextProtocol** (experimental) en `http://127.0.0.1:8000/mcp`, configurado en
  `.mcp.json` como `unreal-mcp`. "Auto Start Server" está activado (por usuario, en `Saved/Config/...`).
  `AbrirUnreal.bat` abre el proyecto con el servidor. **No** ejecutar `ModelContextProtocol.GenerateClientConfig`
  (reescribe `.mcp.json`).
- El editor debe estar abierto **antes** de iniciar Claude Code; si no, `unreal-mcp` sale desconectado y **solo
  Camilo** puede reconectarlo con `/mcp`. Mientras tanto los scripts funcionan igual: **todos los scripts hablan con
  el editor por HTTP directo** con `Scripts/unreal_mcp.py` (clase `Unreal`: `herramienta(toolset, nombre, **args)`,
  `lote([...])` que agrupa llamadas en `ProgrammaticToolset.execute_tool_script`, `capturar(...)`,
  `actores_en_carpeta`, `borrar_carpeta`, `guardar_y_recargar`, `crear_ism`, `matriz`, `transform`).
- Si el editor se abre desde el Launcher sin elegir proyecto, queda en el selector ("Unreal Engine 5.8") y no hay
  servidor. Comprobar: `Saved/Logs/ParqueaderoMotos.log` debe decir `Starting MCP server on port 8000`.
- Si el editor anterior no cerró bien, al abrir sale el cuadro **"Restaurar paquetes"** y lo detiene: el puerto 8000
  ya está abierto pero las llamadas se quedan esperando (hasta 15 min, el `timeout` de `Unreal`). Ventana con ese
  título en `Get-Process UnrealEditor`. Lo que suele ofrecer son los `MI_*` que `clima.py` cambia en cada escena, así
  que se omite la restauración (solo Camilo puede hacer clic ahí).
- **Python del editor bloqueado**: activar su ejecución remota fue bloqueado por el modo automático de Claude Code
  ("Create RCE Surface"). No intentar sortearlo. Todo se hace con las herramientas del MCP; lo que el MCP no expone se
  hace por la interfaz con el **SlateInspectorToolset** (`pipeline/visor.py`).
- **Editor minimizado = todo muy lento** (y la exposición/Niagara no avanzan): puede estar detrás de otras ventanas
  pero no minimizado. Comprobar con PowerShell (`IsIconic` de user32 sobre `Get-Process UnrealEditor`).
- La ventana flotante **"Registro de mensajes"** se abre sola tras importar mallas y tapa la barra del visor
  (fallan los ajustes por menú): cerrarla con SlateInspector `Windows(action="close", index=N)` (el resultado de
  `Windows(list)` es un string JSON).
- Las capturas usan `EditorAppToolset.CaptureViewport` (devuelve ~2 MB de base64): **capturar siempre desde un
  script que guarde el PNG**, nunca con la herramienta nativa en el contexto.

### Particularidades del MCP descubiertas (memoria de la cuenta anterior)

- `SceneTools.find_actors` exige `name`, `tag` y `collision_channels` aunque vacíos.
- El editor está en español: menús y descripciones localizados (los scripts buscan textos como "Perspectiva",
  "Iluminación", "Campo de visión", "Porcentaje de pantalla", "Antialiasing").
- No hay "Guardar nivel como": se duplica una plantilla de `/Engine/Maps/Templates/` y se carga.
- Ajustes de proyecto/editor: `ConfigSettingsToolset.SetSectionProperties` / `GetSectionPropertyValues`.
- ISM: `add_component` InstancedStaticMeshComponent, escribir `PerInstanceSMData` **dos veces** y guardar +
  recargar el nivel para que se dibuje (`crear_ism` + `guardar_y_recargar`).
- `remove_component` falla con el Billboard de un Actor: ocultar con `bVisible: false`.
- `merge_actors` antepone "SM_" al nombre del asset.
- Mover un actor en una llamada: `set_properties` del componente raíz con `RelativeLocation`/`RelativeRotation`.
- Importación: `TextureTools.import_file` (PNG entra como TC_EditorIcon: fijar `CompressionSettings`,
  `MipGenSettings`, `SRGB`); `StaticMeshTools.import_file` solo FBX/OBJ (no glTF, no sobrescribe: borrar antes). El
  OBJ debe ir ya con Z arriba (el importador solo invierte Y) y con `.mtl` para tener un slot por material.
- `ComponentMask` trae R y G activados por defecto: fijar los cuatro canales.
- Pines del nodo If de material: `A`, `B`, `A > B`, `A == B`, `A < B`.
- Nubes volumétricas: cambiar parámetros del MI no se ve hasta reasignar el material del componente.
- Niagara: referencias `{system, emitterName, scriptName, moduleName, rendererIndex, inputNameStack}`; valores con
  struct (`/Script/Niagara.NiagaraFloat`…); `Component.SetVariable` con `{name: "X" (sin "User."), type, value}`;
  `GetStackIssues` falla mientras compila (reintentar).
- SlateInspector: `Observe("")`, `Snapshot`, `Click(ref)`, `Hover`, `PressKey`, `Type(ref, text, submit)`; los menús
  emergentes son otra "window" sin título; campo numérico: clic, Ctrl+A, Type con submit y clic en la etiqueta
  (Escape revierte). Hay que repetir `Observe("")` con el menú ya abierto.
- Variables `ShowFlag.*` escritas en la **consola del editor** (campo "Cmd" con SlateInspector) afectan al visor:
  `ShowFlag.Editor 0` + `ShowFlag.Game 1` + `ShowFlag.Grid 0` = vista de juego sin depender del foco;
  `ShowFlag.AntiAliasing 0/1`; 2 = sin forzar. `SearchCVars` no ve esos cambios: se confirman en el log.
- Postproceso "Replacing the Tonemapper": el antialiasing temporal (TSR) mezcla los bordes aun al 100 % → las
  máscaras se capturan sin antialiasing.
- "Usar menos CPU en segundo plano" (`bThrottleCPUWhenNotForeground`) está **desactivado** a propósito.
- SpotLight: fijar primero `IntensityUnits: "Lumens"` y `Mobility`, luego en otra llamada `Intensity`, etc.
- Colisión de un StaticMeshComponent: `{"BodyInstance": {"collisionProfileName": "NoCollision", "collisionEnabled":
  "NoCollision"}}`.
- Algunos glTF usan `KHR_materials_pbrSpecularGlossiness` (textura en `diffuseTexture`): ya soportado.
- DecalActor: componentes `NewDecalComponent`, `Sprite`, `ArrowComponent0`. El Sprite y la flecha se ven en el
  visor de trabajo como "papelitos": se ocultan (Camilo los confundió con hojas).

## 5. Sistema de coordenadas y geometría

- Unidades cm. Origen = esquina noroeste del lote, a nivel del piso. **+X = Este, +Y = Sur, +Z arriba.**
  Yaw 0 = Este, 90 = Sur, 180 = Oeste, −90 = Norte. Camilo confirmó en Google Maps que el lado angosto cercano a la
  caseta es el Norte y que la caseta queda al Oeste (el sol se pone detrás de ella).
- Lote 2640 × 4528 cm, 340 puestos de 90 × 200 cm en módulos (apéndice A de la especificación =
  `Scripts/layout_parqueadero.py`, fuente de verdad del layout): 218 líneas, 196 topes.
- Mapa: `/Game/Mapas/Parqueadero` (sin World Partition), mapa de inicio del editor y del juego.
- Carpetas del Outliner: `Parqueadero` (piso, líneas, topes, planos azules de los puestos = marcadores solo de
  editor), `Entorno` (Terreno, Caseta, Vigilancia, Arboles), `Motos` (340 `Moto_###`), `Clima`, `Vegetacion`,
  `Calcomanias`, `Fondo`, `Flechas`, `Entrada`, `Hojas` y `Personas` (16 `Persona_##`).

## 6. El entorno (como lo pidió Camilo el 2026-11-01)

Camilo marcó sobre `docs/capturas/vista_superior.png` la caseta, los postes y los árboles
(`docs/referencias/plano_arboles_postes_camilo.webp`) y dio medidas. Datos en `Scripts/entorno_parqueadero.py`.

- **Caseta** (`generar_caseta.py`): paredes 4 m (O-E) × 5 m (N-S) desde (−1, 13) m → x −5…−1 m, y 13…18 m.
  Como la foto `docs/referencias/caseta_foto.webp`: techo de lámina ondulada a dos aguas (cumbrera N-S, alero
  largo al Este), placa de concreto. Alturas estimadas: alero 3,0 m, cumbrera 3,8 m. Caras Norte y Oeste = foto
  rectificada (persianas, grafiti, mural del tigrillo); Este y Sur = pintura crema con zócalo.
- **Postes** (Ø 20 cm): 1 (A) en (−1, 12) m de 10 m; 2 (B) en (−1, 31) m de 12 m; 3 (C) en (28,07, 11,88) m de
  10 m. Desde la punta: 3 m abajo un **reflector LED 50 W** (SpotLight 5000 lm, 6000 K, conos 40/60°, sombras,
  inclinado 35° hacia abajo y perpendicular al borde del lote — asumido), 1,5 m más abajo la **cámara**.
  Reflectores con fotocelda: `clima.py` los enciende si el sol está a menos de 3° (casi nunca en 6:15-17:45).
- **Cámaras** (CineCamera, FOV horizontal 90°, 16:9, lente 25 cm delante del poste). Poses de
  `cobertura_camaras.py` → `Scripts/datos/camaras_ajustadas.json`: A yaw 43,8° / pitch −29°, B −39,5° / −36°,
  C 158,1° / −25°; entre las tres cubren los 340 puestos.
- **12 árboles** (`arboles_mallas.py` + `importar_arboles.py`), modelos "Jabami Anime Tree v1-v5" de Sketchfab
  (zips en `trees/`): una malla propia por árbol escalada por tramos para que alto, altura de primeras ramas y radio
  de copa sean exactos. Árboles 1 y 3: 12 m, radio 4 m; 2: 8 m, radio 3 m, **podado del lado del poste 2**; ramas a
  3,5 m en los tres; árboles 4-12: alturas distintas 6-12 m (semilla), ramas a 3 m. Tinte a verde natural (los
  modelos eran verde menta). Si cambian las cámaras, rehacer `arboles_mallas.py` e `importar_arboles.py` (los
  radios de 4-12 se recortan para no tocar lentes/reflectores).
- **Franja de 0 a 3 m alrededor del lote** (`generar_vegetacion.py`): piso de bosque `forrest_ground_01` (Poly
  Haven) mezclado en `M_Terreno` con borde irregular, y 180 plantas (paquete tropical CC-BY: palmas, bananos,
  helechos, monsteras; arbustos, juncos, arbolito de Sketchfab) en manchas naturales, sin tapar ningún puesto
  visto por una cámara. Modelos en `eco/` → `descomprimir_eco.py` → `eco_mallas.py` → `importar_eco.py`.
- **Realismo** (commit `e0f98ad`):
  - Charcos: parámetro `Charcos` en `M_Concreto` y `M_PinturaLinea` (relieve fractal fijo `T_Charcos`); `clima.py`
    lo sube con la lluvia.
  - `generar_calcomanias.py`: 174 manchas de aceite, 28 huellas de llantas, 80 parches de hojas (decals). Las motos
    tienen `bReceivesDecals = false`.
  - `generar_fondo.py`: pasto (#58623A) más allá de la franja y 145 árboles/plantas grandes entre 12 y 45 m del lote.
- **Entrada, flechas y hojas** (pedido del 2026-11-01, foto `docs/referencias/flechas_pasillo.webp`):
  - Entrada: Camilo la ubicó "entre los primeros 2 slots junto a la caseta [...] después del árbol a la esquina", es
    decir por el borde oeste, de la esquina noroeste al árbol 1: y de 0 a 7,4 m (`ENTRADA` en `entorno_parqueadero.py`).
    `generar_entrada.py`: carretera de asfalto como `docs/referencias/carretera.webp` (línea ámbar en cada orilla,
    blanca discontinua al centro): ramal de 14 m que desemboca en T en una vía Norte-Sur de 250 m (asumida, para que
    lleve a alguna parte), con esquinas curvas y línea de pare. `M_Asfalto` es sintético (`generar_textura_asfalto`) y
    tiene humedad y charcos. Carpeta "Entrada". Solo la ve la cámara C. Vegetación y fondo la dejan libre con
    `en_entrada()`.
  - Flechas: `generar_flechas.py`, 16 flechas blancas (dos por pasillo y dos en la franja oeste) con `MI_PinturaBlanca`
    (hija de `M_PinturaLinea`: mismo desgaste, humedad y charcos; está en las listas de `clima.py`). Se circula por la
    derecha: Este por el lado Sur, Oeste por el Norte, Sur por el Oeste, Norte por el Este.
  - Hojas: primero eran calcomanías bajo las copas (8 de 80 parches caían en el lote, por eso Camilo no las veía) y
    luego calcomanías por todo el lote, pero planas y demasiado anaranjadas. Ahora son **mallas 3D**
    (`generar_hojas.py`): cada hoja curvada y doblada, con su sombra real según el sol y `M_HojaSeca` (se moja). Hay 6
    capas de unas 1300 hojas (actores `Hojas_N`, carpeta "Hojas"), y `capas_hojas(semilla)` hace ver de 1 a 4 en cada
    escena, así que no todas tienen las mismas. Más densas bajo las copas, en manchas y contra los topes.
    `generar_calcomanias.py` ya no pone hojas: quedan 174 de aceite y 33 de huellas.
- `verificar_entorno.py` comprueba caseta, postes, cámaras, reflectores y árboles (debe dar "TODO OK").
- `vista_superior.py`: plano superior casi ortográfico (FOV 10° desde 150 m) con cuadrícula en metros, para que
  Camilo marque cosas nuevas. **Así se acordó el flujo para agregar cosas del entorno**: Camilo marca sobre ese plano
  y da medidas; se leen las marcas comparando su imagen con la original (diferencia de píxeles).

## 7. Motos

- 11 modelos reales de Sketchfab (zips en `motos_glTF/`, fuera de git): AKT TT DS 200, Pulsar 135, Naked 125cc,
  DT 125, NXR Bros, Derbi DS-50, 2 scooters, YZF-R3, MOTO, scooter de domicilios, "Motorbike with decals"
  (licencia estándar). `gltf_a_obj.py` los convierte a OBJ normalizado al largo real; `importar_motos.py` los importa
  (materiales `M_MotoPBR`, Nanite). Frente de cada modelo en `YAW_MODELO` (`motos.py`), pesos en `MODELOS`.
- Pool de 340 actores `Moto_###` (uno por puesto, tag `moto`, Custom Depth stencil por moto). `motos.plan_escena(
  semilla, ocupacion)` decide ocupación (mezcla con casi vacíos y casi llenos), modelo, ruido ±5 cm/±5°, 10-15 %
  invertidas; `poblar_motos.py` lo aplica (las vacías quedan ocultas en el centro de su puesto).
- **Desorden** (`agregar_desorden` en `motos.py`): cada moto tiene `estado`. Del 3 al 10 % de las de puesto quedan
  `mal_puesta` (`desorden`: torcida, afuera hacia el pasillo, sobre_linea), sin chocar con la vecina ni con el tope, y
  salen de 0 a 4 `pasillo` (parqueadas en mitad del pasillo), 0 a 3 `circulando` (con piloto, por su carril) y 0 a 1
  `empujada`. Estas usan actores 86-255, cuyo stencil no se repite. `verificar_motos.py` solo exige respetar las líneas
  a las de `estado == "puesto"` y debe correrse con el nivel poblado con esa misma semilla.
- **Pata lateral:** las motos parqueadas van recostadas 7-12° a su izquierda, girando sobre la línea de las ruedas
  (`colocacion` en `poblar_motos.py`; `anotacion.al_mundo` usa la misma rotación). Quedan derechas las que se mueven,
  las que alguien sostiene (`personas.plan_completo`), la mitad de los scooters y el 5 % del resto (soporte central).
  La pata en sí no se dibujó aparte: se ve la que traiga cada modelo.
- **Color:** `plan_escena` sortea `color` (30 % conserva el de fábrica). Llega por Custom Primitive Data
  (`datos_color`) a `M_MotoPBR`, que solo cambia lo saturado y no casi negro, con el relieve de `LuzPintura`
  (`colores_motos.py`). Las motos negras o grises de fábrica casi no cambian, porque no tienen pintura de color.

## 7.1 Personas

- 6 modelos de Sketchfab (zips en `personas/`, fuera de git): Nathan y Sophia con esqueleto (mismo rig de 89 huesos),
  Mei caminando, y Adrian, Jason y Ryan de pie. `personas_mallas.py` (sin editor) hornea **34 mallas estáticas**:
  transfiere la caminata de Nathan a Sophia y las esperas de Sophia a Nathan, y arma con cinemática inversa montado,
  horcajadas, bajándose, empujando, sentado de lado y celular. Con `--hoja salida.png` deja una hoja de revisión.
  Los que van en moto llevan casco. `importar_personas.py` las pasa a `/Game/Personas`.
- `generar_personas.py` crea el pool de 16 `Persona_##` ocultos (móviles, sin colisión, sin Custom Depth).
  `personas.plan_personas(semilla, escena)` decide quién hay (media de 7 por escena, hasta 16) y
  `poblar_personas.py` lo aplica; `capturar_dataset.py` lo hace en cada escena y guarda la lista en `meta/*.json`.
- **No se anotan**: el detector es solo de motos. En la máscara son escenario, así que tapan motos como un árbol.
  Para agregar la clase persona haría falta darles stencil propio (ver sección 11).
- Si cambian los puestos o las motos, revisar `ASIENTO` (altura de asiento medida por modelo) en `personas.py`.

## 8. Hora, clima e iluminación

- `sol.py`: posición del sol NOAA para 1,61° N, −75,61° W, UTC−5. Horario 6:15-17:45, día del año al azar.
- **Franjas** (campo `franja`): día 6:15-17:45 (~60 %), transición (amanecer 5:30-6:15 y atardecer 17:45-18:45, ~12 %)
  y noche 18:45-22:30 (~28 %). Camilo pidió la transición porque las cámaras reales la graban con su mala luz, y es lo
  más difícil para un detector; por eso pesa más que su duración. Fuera quedan 22:30-5:30.
- **Transición:** la luz direccional sigue siendo el sol hasta −10°. Bajo el horizonte la atmósfera corta su luz directa
  (comprobado: no ilumina desde abajo) y queda el resplandor. Reflectores desde 3° de sol. EV100 de −2 a 14.
- **Noche** (Camilo: "la universidad también es de noche"): reflectores encendidos y la luz direccional pasa a ser una
  luna tenue (0,02-0,3 lux), porque de ella dependen la luz ambiente, el cielo y la niebla. EV100 de −3 a 7. Sin modo
  infrarrojo: de las cámaras reales solo se sabe que hay reflectores. Las motos con brillo medio menor a 14 de 255 se
  descartan.
- `clima.py`: `plan_clima(semilla)` (determinista) y `aplicar_clima(u, plan)`. Climas y pesos: despejado 25 %,
  parcialmente nublado 30 %, nublado 25 %, lluvia ligera 12 %, lluvia fuerte 8 %. Niebla matutina (30 % antes de
  8:30), piso mojado sin lluvia (25 % en nublados), charcos, reflectores. Nublado = atmósfera blanquecina + sol
  atenuado (las nubes simples no cierran el cielo). Exposición automática EV100 6-16 en `Postproceso_Global`.
- Lluvia: Niagara `NS_Lluvia` (GPU, hasta 100 000 gotas/s) con desvanecido cerca del lente.

## 9. Captura y anotación (cómo funciona `pipeline/capturar_dataset.py`)

Por escena (semilla N): pobla motos y personas (`plan_completo(N)`), las capas de hojas y el clima (`plan_clima(N)`),
y por cada cámara A, B, C con su pose ±1°:
1. **Imagen**: captura del visor (vista de juego, antialiasing, exposición ±0,3 EV), recorte exacto 16:9 a FOV 98°
   (el visor está a FOV 102° porque mide 1523 × 808), 1280 × 720, luego `aspecto_camara.degradar`: distorsión de
   barril fija por cámara (que deja la imagen en ~90°), balance, saturación y tono pobres, viñeta, lente sucio, gotas
   con lluvia, ruido (mayor de noche), definición reducida, enfoque digital, fecha y hora y dos pasadas de compresión.
2. **Máscara**: misma vista con `Postproceso_Mascara` (material `M_MascaraMotos`: rojo = stencil de la moto
   visible, verde = de la más cercana sin contar escenario) y **sin** antialiasing. Se valida que no haya
   superposiciones del editor ni stencils mezclados.
3. **Etiquetas** (`pipeline/anotacion.py`): vértices reales de la malla de cada moto proyectados con la cámara →
   caja recortada al borde; fracción visible con la máscara; se anota si se ve ≥ 30 % y la caja ≥ 12 × 12 px.
Salida: `images/*.jpg`, `labels/*.txt` (YOLO `0 cx cy w h`), `meta/*.json` (todo: pose, clima, motos anotadas y
descartadas con motivo), `--mascaras` guarda también las máscaras. `visor.py` deja el visor listo (vista de juego,
FOV, 100 % de pantalla, tiempo real) al empezar. Verificación: `dibujar_cajas.py` (OpenCV, desde los .txt).
Resultados de prueba: 6208 motos en 51 imágenes revisadas una por una; 0 errores. Con personas y desorden (21
imágenes, semillas 501-504, 507, 539, 554): 2210 motos anotadas, coincidencia silueta-máscara de mediana 1,000 y mínimo
0,991. Se revisó una muestra de esas imágenes, no todas una por una. Con la carretera y las hojas 3D se repitió con
12 imágenes (semillas 502, 507, 539, 554). Con pata lateral, color, noche y cámara (12 imágenes, semillas 603, 607, 610,
625): 1522 motos anotadas, mínimo 0,988, 45 descartadas por oscuras y 216 por verse poco. Con la transición (15 imágenes,
semillas 704, 727, 751, 759, 763): mínimo 0,991 y como mucho 0,6 % de píxeles quemados.

## 10. Orden completo para regenerar todo desde cero

Con el editor abierto en `/Game/Mapas/Parqueadero` (ver `CLAUDE.md` para detalles):
1. Materiales: `descargar_recursos.py` → `generar_textura_concreto.py` → `calibrar_colores.py` → `generar_materiales.py`
2. Lote: `generar_parqueadero.py` → `verificar_parqueadero.py`
3. Entorno: `descomprimir_arboles.py` → `generar_caseta.py` → `arboles_mallas.py` → `importar_arboles.py` →
   `cobertura_camaras.py` → `generar_entorno.py` → `verificar_entorno.py`
4. Motos: `descomprimir_motos.py` → `importar_motos.py` → `generar_motos.py` → `poblar_motos.py --semilla 42` →
   `verificar_motos.py --semilla 42`
5. Clima: `generar_clima.py` → `generar_lluvia.py`
6. Vegetación y realismo: `descomprimir_eco.py` → `eco_mallas.py` → `importar_eco.py` → `generar_vegetacion.py` →
   `generar_calcomanias.py` → `generar_fondo.py`
7. Anotación: `generar_mascaras.py` (stencil por moto; rehacer si se rehace el pool de motos)
8. Señalización, carretera y hojas: `generar_flechas.py` → `generar_entrada.py` (usa `MI_PinturaBlanca` de flechas) →
   `generar_hojas.py`. Vegetación, calcomanías y fondo solo dependen de las medidas de `entorno_parqueadero.py`, no de
   estos actores
9. Personas: `descomprimir_personas.py` → `personas_mallas.py` → `importar_personas.py` → `generar_personas.py`
10. Dataset: `pipeline/capturar_dataset.py` → `pipeline/dibujar_cajas.py` → `pipeline/armar_dataset.py`
11. Modelo y puestos (sin el editor): `pipeline/entrenar.py` → `pipeline/evaluar_puestos.py --ajustar` →
    `pipeline/evaluar_puestos.py --conjunto test --hojas 6`. Si cambian las cámaras o el lente, cambiar `CAMARAS` en
    `puestos.py` y volver a ajustar

Fuera de git (se regeneran o los tiene Camilo): `Recursos/`, `motos_glTF/`, `trees/`, `eco/`, `personas/`,
`Content/Motos/*/`, `Content/Arboles/`, `Content/Eco/`, `Content/Personas/`, `dataset/*`, `pipeline/.venv/`. Los modelos
con licencia estándar de Sketchfab no se redistribuyen (créditos y licencias en `docs/CREDITOS.md`; los CC-BY exigen
citar al autor; Adrian y Jason son CC-BY-NC-SA: sin uso comercial y compartir igual).

## 11. Cómo extender (lo que Camilo dijo que hará después)

### Agregar objetos nuevos (cascos sueltos, carros, bicicletas...)
- Las personas ya están (sección 7.1) y son el patrón a seguir: mallas estáticas, **pool** de actores ocultos, plan por
  semilla sin el editor, `poblar_*` llamado desde `capturar_dataset.py` y la lista guardada en `meta/*.json`. Modelos
  esqueléticos: no se importan por este MCP (solo FBX/OBJ estático vía `StaticMeshTools.import_file`), hay que hornear
  cada pose como en `personas_mallas.py`.
- **Si se quiere una clase nueva** (`1 = persona`): hay que darles stencil propio (el stencil es de 8 bits: 1-255 ya
  los usan las motos repetidos por `stencil()` en `generar_mascaras.py`; habría que reservar un rango) y extender
  `anotacion.py`, `data.yaml` y `armar_dataset.py`. Las personas no deben recibir el stencil de moto.
- Comprobar siempre que nada nuevo fijo tape puestos desde las cámaras sin querer (ver la prueba de rayos en
  `generar_vegetacion.py`: `tapados_por_troncos` de `cobertura_camaras.py`).

### Muestras más grandes
- `capturar_dataset.py dataset\crudo --escenas N --semilla-inicial S` continúa sin repetir (salta las hechas).
  ~25-35 s por escena de 3 imágenes. 1000 imágenes ≈ 2,5-3 h; 3000 ≈ 8 h. Editor visible, no tocar el visor.
- Luego `armar_dataset.py dataset\crudo dataset\motos_yolo` rehace la separación 70/20/10 por escena (estratificada
  por clima, determinista).

### Otros cambios posibles ya conversados
- Más vegetación más allá de 3 m, carros, bicicletas, basura, cables entre postes.
- Juntas y grietas del concreto: la foto de los pasillos las muestra cada pocos metros y el piso aún no las tiene.
- Reflectores por luz real y no solo por la altura del sol, para las tardes muy cerradas de lluvia. Charcos: con
  lluvia se ven como manchas oscuras grandes.
- No habrá validación con fotos reales: Camilo confirmó el 2026-11-01 que no es posible. Las métricas miden el
  desempeño en imágenes sintéticas, no en las cámaras reales.

## 12. Pendientes y riesgos conocidos

- Todo se midió en imágenes sintéticas. En las cámaras reales hace falta al menos una imagen de cada una para calibrar
  `CAMARAS` y `LENTES`: la autoalineación corrige hasta ±1°, no una calibración hecha sin verlas.
- `pipeline/vigilar_puestos.py` se probó con videos armados a partir de escenas fijas y con la rama en vivo leyendo un
  archivo, no con una cámara `rtsp://` ni con video real con motos moviéndose.
- Supuestos sin confirmar: dirección de los reflectores, alturas de la caseta, radios de copa de los árboles 4-12, la
  vía Norte-Sur a la que sale la carretera (posición y sentido), tamaño de las flechas (estimado de la foto), si la
  franja oeste también lleva flechas (se les pusieron), si las cámaras reales pasan a infrarrojo de noche, y los
  parámetros del aspecto de cámara (inventados a falta de un cuadro real para calibrarlos).
- La cámara A ve el alero de la caseta en su esquina inferior derecha (el poste 1 está a 1 m de la caseta).
- Capturas con el editor minimizado salen con exposición desajustada; si se ven raras, repetir con el editor visible.
- Ver `docs/ESPECIFICACION_PARQUEADERO_UNREAL.md` sección 10.1 para todas las decisiones con su porqué.
