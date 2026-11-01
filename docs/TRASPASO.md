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

## 2. Estado actual (2026-11-01)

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
| **6. Dataset completo** | **EN CURSO** | — |

### Fase 6: lo que estaba pasando al cerrar la sesión

- Se lanzó en segundo plano la generación de **334 escenas = 1002 imágenes** (meta inicial de la especificación):
  ```
  pipeline\.venv\Scripts\python.exe -I -X utf8 pipeline\capturar_dataset.py dataset\crudo --escenas 334 --semilla-inicial 1
  ```
  Log: `dataset/crudo_log.txt` (una línea por escena). Salida: `dataset/crudo/{images,labels,meta}`.
  Cada escena ≈ 25-35 s con el editor visible (mucho más si está minimizado).
- **Si se cortó** (cierre del editor, de la sesión, etc.): volver a correr el mismo comando. El script **salta las
  escenas que ya tienen sus 3 `meta/*.json`**, así que continúa donde quedó. Revisar el final del log para ver si
  hubo un error.
- Ya escrito y probado (con las 51 imágenes de la fase 5), **sin commit todavía**: `pipeline/armar_dataset.py`.
  Cuando termine la generación:
  ```
  pipeline\.venv\Scripts\python.exe -I -X utf8 pipeline\dibujar_cajas.py dataset\crudo --n 60 --descartadas
  pipeline\.venv\Scripts\python.exe -I -X utf8 pipeline\armar_dataset.py dataset\crudo dataset\motos_yolo
  ```
  Luego: revisar a ojo una muestra de `dataset/crudo/revision/` (cajas verdes = anotadas, rojas = descartadas),
  comprobar que Ultralytics lee el dataset (p. ej. `from ultralytics.data.utils import check_det_dataset;
  check_det_dataset("dataset/motos_yolo/data.yaml")`), y hacer commit de `armar_dataset.py` y de este documento
  (el dataset en sí no va en git).
- **Tamaño final pendiente de Camilo**: la especificación sugiere 3000-5000 imágenes. Para ampliar, seguir con
  `--semilla-inicial 335 --escenas N` sobre la misma carpeta `dataset/crudo` y volver a correr `armar_dataset.py`.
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
  `Calcomanias`, `Fondo`.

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

## 8. Hora, clima e iluminación

- `sol.py`: posición del sol NOAA para 1,61° N, −75,61° W, UTC−5. Horario 6:15-17:45, día del año al azar.
- `clima.py`: `plan_clima(semilla)` (determinista) y `aplicar_clima(u, plan)`. Climas y pesos: despejado 25 %,
  parcialmente nublado 30 %, nublado 25 %, lluvia ligera 12 %, lluvia fuerte 8 %. Niebla matutina (30 % antes de
  8:30), piso mojado sin lluvia (25 % en nublados), charcos, reflectores. Nublado = atmósfera blanquecina + sol
  atenuado (las nubes simples no cierran el cielo). Exposición automática EV100 6-16 en `Postproceso_Global`.
- Lluvia: Niagara `NS_Lluvia` (GPU, hasta 100 000 gotas/s) con desvanecido cerca del lente.

## 9. Captura y anotación (cómo funciona `pipeline/capturar_dataset.py`)

Por escena (semilla N): pobla motos (`plan_escena(N)`), aplica clima (`plan_clima(N)`), y por cada cámara A, B, C
con su pose ±1°:
1. **Imagen**: captura del visor (vista de juego, antialiasing, exposición ±0,3 EV), recorte exacto 16:9 a FOV 90°
   (el visor está a FOV 94° porque mide 1523 × 808), 1280 × 720, luego desenfoque leve, ruido y JPEG 60-92.
2. **Máscara**: misma vista con `Postproceso_Mascara` (material `M_MascaraMotos`: rojo = stencil de la moto
   visible, verde = de la más cercana sin contar escenario) y **sin** antialiasing. Se valida que no haya
   superposiciones del editor ni stencils mezclados.
3. **Etiquetas** (`pipeline/anotacion.py`): vértices reales de la malla de cada moto proyectados con la cámara →
   caja recortada al borde; fracción visible con la máscara; se anota si se ve ≥ 30 % y la caja ≥ 12 × 12 px.
Salida: `images/*.jpg`, `labels/*.txt` (YOLO `0 cx cy w h`), `meta/*.json` (todo: pose, clima, motos anotadas y
descartadas con motivo), `--mascaras` guarda también las máscaras. `visor.py` deja el visor listo (vista de juego,
FOV, 100 % de pantalla, tiempo real) al empezar. Verificación: `dibujar_cajas.py` (OpenCV, desde los .txt).
Resultados de prueba: 6208 motos en 51 imágenes revisadas una por una; 0 errores.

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
8. Dataset: `pipeline/capturar_dataset.py` → `pipeline/dibujar_cajas.py` → `pipeline/armar_dataset.py`

Fuera de git (se regeneran o los tiene Camilo): `Recursos/`, `motos_glTF/`, `trees/`, `eco/`, `Content/Motos/*/`,
`Content/Arboles/`, `Content/Eco/`, `dataset/*`, `pipeline/.venv/`. Los modelos con licencia estándar de Sketchfab no
se redistribuyen (créditos y licencias en `docs/CREDITOS.md`; los CC-BY exigen citar al autor).

## 11. Cómo extender (lo que Camilo dijo que hará después)

### Agregar personas (u otros objetos nuevos)
- Conseguir modelos libres (Sketchfab "Downloadable", CC0/CC-BY; o Fab gratis). Personas: preferir modelos
  estáticos en pose (de pie, caminando, sentados); los esqueléticos animados no se pueden importar por este MCP
  (solo FBX/OBJ estático vía `StaticMeshTools.import_file`). Convertir glTF con `gltf_a_obj.py` (o reutilizar
  `eco_mallas.py`/`importar_eco.py` como plantilla: normaliza altura, apoya en Z = 0, crea instancias de material).
- Colocarlas por escena (aleatorio con la semilla) igual que las motos: crear un **pool** de actores ocultos y en
  `capturar_dataset.py` (o un módulo nuevo llamado desde ahí) mostrarlos/moverlos según la semilla, guardando su
  posición en `meta/*.json`. Evitar que caigan dentro de una moto (usar `motos.huella`/`plan_escena`).
- **Importante para las etiquetas**: las personas que tapen motos ya se manejan solas (la máscara solo cuenta
  píxeles donde se ve la moto). Si se quiere una clase nueva (`1 = persona`), hay que darles stencil propio
  (el stencil es de 8 bits: 1-255 ya los usan las motos repetidos por `stencil()` en `generar_mascaras.py`;
  habría que reservar un rango) y extender `anotacion.py`, `data.yaml` y `armar_dataset.py`. Las personas no deben
  recibir el stencil de moto.
- Comprobar siempre que nada nuevo tape puestos desde las cámaras sin querer (ver la prueba de rayos en
  `generar_vegetacion.py`: `tapados_por_troncos` de `cobertura_camaras.py`).

### Muestras más grandes
- `capturar_dataset.py dataset\crudo --escenas N --semilla-inicial S` continúa sin repetir (salta las hechas).
  ~25-35 s por escena de 3 imágenes. 1000 imágenes ≈ 2,5-3 h; 3000 ≈ 8 h. Editor visible, no tocar el visor.
- Luego `armar_dataset.py dataset\crudo dataset\motos_yolo` rehace la separación 70/20/10 por escena (estratificada
  por clima, determinista).

### Otros cambios posibles ya conversados
- Noche: los reflectores ya existen; faltaría ampliar el horario en `clima.py` (`HORA_MIN/HORA_MAX`) y revisar la
  exposición (EV mínimo) y que las capturas nocturnas no salgan negras. Las cámaras reales podrían tener IR (sin
  definir).
- Más vegetación más allá de 3 m, entrada libre en la franja (Camilo no dijo dónde está la entrada), cascos,
  carros, bicicletas, basura, cables entre postes.
- Validar con fotos reales (`fotos_reales/`, vacío hasta ahora).

## 12. Pendientes y riesgos conocidos

- Terminar la fase 6 (sección 2): revisar muestra, armar dataset, commit de `armar_dataset.py` y este documento.
- Decidir el tamaño final con Camilo.
- Supuestos sin confirmar: dirección de los reflectores, alturas de la caseta, radios de copa de los árboles 4-12,
  entrada del parqueadero.
- La cámara A ve el alero de la caseta en su esquina inferior derecha (el poste 1 está a 1 m de la caseta).
- Capturas con el editor minimizado salen con exposición desajustada; si se ven raras, repetir con el editor visible.
- Ver `docs/ESPECIFICACION_PARQUEADERO_UNREAL.md` sección 10.1 para todas las decisiones con su porqué.
