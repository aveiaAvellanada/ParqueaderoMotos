# ParqueaderoMotos

Simulación de un parqueadero de motos en Unreal Engine 5.8 para generar **datos sintéticos** (imágenes + etiquetas) y entrenar un detector **YOLO**. Proyecto universitario de visión computacional.

## Equipo

Windows 11 Pro · RTX 4060 8 GB (driver 610.88, CUDA hasta 13.3) · Ryzen 5 3600 · 16 GB RAM.
Con 8 GB de VRAM y 16 GB de RAM, evita tener el editor de Unreal y un entrenamiento de YOLO pesado corriendo a la vez; usa batch pequeño si hace falta.

## Estructura

| Ruta | Qué es | ¿En git? |
|---|---|---|
| `ParqueaderoMotos.uproject` | Proyecto Blueprint en blanco (plantilla TP_BlankBP), asociado a UE 5.8 | sí |
| `Config/`, `Content/` | Configuración y assets de Unreal | sí |
| `AbrirUnreal.bat` | Abre el editor con el servidor MCP activo (no bloquea la consola) | sí |
| `AbrirDemo.bat` | Abre la demostración: Unreal si hace falta y el panel encima (`docs/GUIA_DEMO.md`) | sí |
| `.mcp.json` | Conexión de Claude Code al MCP de Unreal (`unreal-mcp`) | sí |
| `.claude/settings.json` | Activa el plugin `unreal-engine-skills-for-claude-code@claude-plugins-official` | sí |
| `Scripts/` | Construcción y verificación del nivel a través del MCP (`generar_*.py`, `verificar_*.py`, `captura_cenital.py`); `layout_parqueadero.py` es el apéndice A de la especificación | sí |
| `docs/` | `ESPECIFICACION_PARQUEADERO_UNREAL.md` (fuente de verdad del proyecto) y `capturas/` de cada fase | sí |
| `pipeline/` | Scripts de Python (captura, conversión a formato YOLO, entrenamiento, puestos libres, demostración) | sí |
| `pipeline/.venv/` | Entorno virtual de Python 3.11 | no |
| `dataset/` | Dataset sintético generado | no (solo `.gitkeep`) |
| `fotos_reales/` | Sin uso: no habrá fotos reales, se evalúa solo con datos sintéticos (decisión de Camilo, 2026-11-01) | no (solo `.gitkeep`) |
| `runs/`, `weights/` | Salidas de entrenamiento y pesos de Ultralytics | no |
| `personas/` | Zips de los modelos de personas (Sketchfab) | no |

Nada de datos ni del pipeline va dentro de `Content/`.

## Unreal Engine

- Motor: `C:\Program Files\Epic Games\UE_5.8` (5.8.4, instalado desde el launcher).
- Plugins del proyecto: `ModelContextProtocol` (Unreal MCP, experimental) y `AllToolsets` (agrupa todos los toolsets que expone el MCP), más `ModelingToolsEditorMode` de la plantilla.
- Mapa principal: `/Game/Mapas/Parqueadero` (`Content/Mapas/Parqueadero.umap`), creado desde la plantilla básica `Template_Default`, sin World Partition. Es el `EditorStartupMap` y el `GameDefaultMap` en `Config/DefaultEngine.ini`.
- Proyecto solo Blueprint: no necesita Visual Studio. Si en algún momento se añade C++, hará falta VS 2022 con el workload de C++.

## Conexión MCP

- "Auto Start Server" está activado (Preferencias del editor → Model Context Protocol), así que el servidor arranca también si abres el editor desde el Launcher. Se guarda en `Saved/Config/WindowsEditor/EditorPerProjectUserSettings.ini` (`[/Script/ModelContextProtocolEngine.ModelContextProtocolSettings]` → `bAutoStartServer=True`), que es por usuario y no va en git: en un clon nuevo hay que volver a activarlo, o usar `AbrirUnreal.bat` (pasa `-ModelContextProtocolStartServer`), o escribir `ModelContextProtocol.StartServer` en la consola del editor.
- Servidor: `http://127.0.0.1:8000/mcp`. Para usar otro puerto, añade `-ModelContextProtocolPort=N` y actualiza `.mcp.json`.
- Comprobación: en `Saved/Logs/ParqueaderoMotos.log` debe aparecer `LogModelContextProtocol: Starting MCP server on port 8000`.
- El editor debe estar abierto **antes** de iniciar Claude Code en esta carpeta; si no, `unreal-mcp` aparece desconectado en `/mcp` (reconecta desde ahí).
- Aviso del propio plugin: lo que se envía al LLM por este canal es "Licensed Technology" según la EULA de UE (sección 6(e)).
- No ejecutes `ModelContextProtocol.GenerateClientConfig`: reescribe `.mcp.json`.

## Construcción del nivel (Scripts/)

- Se ejecutan desde el venv con el editor abierto (`pipeline\.venv\Scripts\python.exe -I Scripts\<script>.py`). Orden: `generar_parqueadero.py` → `verificar_parqueadero.py` → entorno (ver abajo) → `generar_motos.py` → `poblar_motos.py --semilla N [--ocupacion f]` → `verificar_motos.py --semilla N [--ocupacion f]` → `captura_cenital.py` / `capturar_vistas.py` (con `--sin-marcadores` para ocultar los planos de los puestos). Los `generar_*` son idempotentes (borran y recrean su carpeta del Outliner: `Parqueadero`, `Entorno` o `Motos`).
- Con el editor minimizado los scripts van mucho más lentos (Unreal reduce su actividad en segundo plano).
- Materiales realistas (antes de `generar_parqueadero.py`): `descargar_recursos.py` (texturas CC0 a `Recursos/`) → `generar_textura_concreto.py` (concreto sintetizado desde la foto) → `calibrar_colores.py` → `generar_materiales.py [--reimportar]`.
- Hora y clima (fase 4): `generar_clima.py` (una vez: domo oculto, `MI_Nubes`, sombras de nubes, exposición EV100) → `generar_lluvia.py` (una vez: `NS_Lluvia` + actor `Lluvia`) → por escena `clima.py --semilla N [--hora HH:MM] [--clima ...] [--fecha AAAA-MM-DD]` (o `plan_clima` + `aplicar_clima` desde Python). `capturas_clima.py` hace la hoja de horas y climas. El sol sale de `sol.py` (NOAA, Florencia).
- Motos reales: los zips de Sketchfab están en `motos_glTF/` (fuera de git). `descomprimir_motos.py` → `importar_motos.py [carpeta ...]` (glTF → OBJ normalizado con `gltf_a_obj.py`, porque `StaticMeshTools.import_file` solo acepta FBX/OBJ; materiales `M_MotoPBR`, Nanite, créditos en `docs/CREDITOS.md`) → `revisar_modelos.py` (hoja de orientación; el frente se fija en `YAW_MODELO` de `motos.py`). Lista de modelos, largos y pesos: `MODELOS` en `motos.py`.
- Supuestos y decisiones de construcción: sección 10.1 de `docs/ESPECIFICACION_PARQUEADERO_UNREAL.md`.
- Hablan con el editor por el mismo servidor MCP (`Scripts/unreal_mcp.py`); los lotes se agrupan con `ProgrammaticToolset.execute_tool_script`. No usan el Python del editor: activar su ejecución remota fue bloqueado por el modo automático de Claude Code (2026-10-30).
- Los `InstancedStaticMeshComponent` se cargan escribiendo `PerInstanceSMData` dos veces y solo se redibujan tras guardar y recargar el nivel (`guardar_y_recargar`).
- Las capturas del visor usan el postproceso del nivel (`Postproceso_Global`, fase 4).
- Entorno (caseta, postes y árboles marcados por Camilo el 2026-11-01; datos en `entorno_parqueadero.py`): `descomprimir_arboles.py` (zips de `trees/` → `Recursos/arboles/`) → `generar_caseta.py` (texturas desde `docs/referencias/caseta_foto.webp`, malla, `SM_Caseta`) → `arboles_mallas.py` (una malla por árbol con su alto, ramas, radio y poda; sin editor) → `importar_arboles.py` → `cobertura_camaras.py` (ajusta las cámaras, escribe `Scripts/datos/camaras_ajustadas.json`) → `generar_entorno.py` (terreno, caseta, postes con cámara y reflector de 50 W, árboles) → `verificar_entorno.py`. Los radios de copa de los árboles 4–12 dependen de dónde quedan los lentes: si cambian las cámaras, volver a correr `arboles_mallas.py` e `importar_arboles.py`.
- Franja de vegetación (0 a 3 m alrededor del lote): `descomprimir_eco.py` (zips de `eco/` → `Recursos/eco/`) → `eco_mallas.py` (una malla por planta, sin editor) → `importar_eco.py` (plantas y texturas del piso; usa los materiales de `importar_arboles.py`) → `generar_vegetacion.py` (`M_Terreno` en el Terreno y 180 plantas en ISM, carpeta "Vegetacion", plan en `Scripts/datos/vegetacion.json`). Va después de `generar_entorno.py` y de `cobertura_camaras.py` (evita tapar lo que ven las cámaras).
- Realismo: charcos en `generar_materiales.py` (parámetro `Charcos`, lo maneja `clima.py`) → `generar_calcomanias.py` (aceite y huellas; carpeta "Calcomanias") → `generar_fondo.py` (pasto y árboles lejanos; carpeta "Fondo"). Las tres van después de `generar_vegetacion.py`.
- Flechas y carretera: `generar_flechas.py` (16 flechas por la derecha, carpeta "Flechas") → `generar_entrada.py` (ramal de asfalto entre el árbol 1 y la esquina noroeste que sale en T a una vía Norte-Sur, carpeta "Entrada"; medidas en `ENTRADA` y `CARRETERA` de `entorno_parqueadero.py`). Si cambian, rehacer `generar_vegetacion.py` y `generar_fondo.py`.
- Hojas: `generar_hojas.py` (mallas 3D en 6 capas, carpeta "Hojas"). Cada escena muestra de 1 a 4 capas (`capas_hojas`); `capturar_dataset.py` las aplica con `poblar_hojas`.
- Personas: `descomprimir_personas.py` (zips de `personas/` → `Recursos/personas/`) → `personas_mallas.py [--hoja salida.png]` (34 mallas con pose, sin editor) → `importar_personas.py` → `generar_personas.py` (pool de 16 `Persona_##`, carpeta "Personas"). `importar_personas.py` borra el pool, así que `generar_personas.py` va siempre después. Por escena: `personas.plan_personas` + `poblar_personas.py`. No se anotan: en la máscara son escenario.
- Desorden de motos: `agregar_desorden` en `motos.py` (mal puestas, en pasillos, circulando, empujadas; campo `estado`). `verificar_motos.py --semilla N` exige que el nivel tenga poblada esa misma semilla (`poblar_motos.py --semilla N`).
- Pata lateral y color: cada moto lleva `inclinacion` (7-12° a su izquierda, girando sobre las ruedas; `colocacion` en `poblar_motos.py`, `personas.plan_completo` endereza las que alguien sostiene) y `color`. El color va por Custom Primitive Data en `M_MotoPBR`, que solo repinta las zonas saturadas; `colores_motos.py` rehace ese material y mide `LuzPintura` por instancia: correrlo una vez después de `importar_motos.py`.
- Franjas (`plan_clima`, campo `franja`): día 6:15-17:45 (~60 %), transición (amanecer 5:30-6:15 y atardecer 17:45-18:45, ~12 %, más peso del que les toca por duración porque son las horas más difíciles) y noche 18:45-22:30 (~28 %). En la transición la luz direccional sigue siendo el sol hasta −10°: la atmósfera corta su luz directa bajo el horizonte y queda el resplandor. De noche pasa a ser una luna tenue. Cada franja tiene su rango de exposición, y la cámara aplica balance automático en la transición. Las motos que quedan en la oscuridad se descartan (`LUZ_MIN` en `anotacion.py`).
- El editor no puede estar minimizado: el SlateInspector no ve ninguna ventana y `capturar_dataset.py` se detiene. `pipeline/vigilar_editor.ps1 <registro>`, lanzado junto a la generación, lo restaura si se minimiza y mantiene despierto el equipo.
- Si el editor abre con el cuadro "Restaurar paquetes", queda detenido aunque el puerto 8000 esté abierto: hay que omitir la restauración a mano.
- Reflectores: SpotLight de 5000 lm con fotocelda (`clima.py` los enciende con el sol a menos de 3°).
- `vista_superior.py [prefijo]`: plano superior (Norte arriba) armado con capturas cenitales desde 150 m con el visor a FOV 10° (casi ortográfico), con cuadrícula en metros, lote, caseta, postes y árboles numerados; deja la escena y el FOV (94°) como estaban.
- Vista de juego sin tocar el visor: `ShowFlag.Editor 0`, `ShowFlag.Game 1` y `ShowFlag.Grid 0` por la consola del editor (`pipeline/visor.py: vista_juego`); al terminar, volver a 2.
- Las ventanas flotantes del editor (p. ej. "Registro de mensajes", que se abre sola tras importar) tapan la barra del visor y los ajustes por menú fallan: cerrarlas (`SlateInspector Windows close`).

## Captura y anotación (pipeline/, fase 5)

- Una vez: `Scripts/generar_mascaras.py` (stencil por moto, `M_MascaraMotos`, `Postproceso_Mascara`). Después `pipeline/capturar_dataset.py <salida> --escenas N [--semilla-inicial S] [--mascaras]` → `images/`, `labels/` (YOLO), `meta/` (JSON), `mascaras/`. Verificación: `pipeline/dibujar_cajas.py <salida> [--descartadas]` → `revision/` (cajas dibujadas con OpenCV desde los `.txt` YOLO, hojas de 4).
- `anotacion.py`: cámara, proyección de los vértices del mesh (cache `geometria.npz` junto a cada OBJ de `Recursos/motos_obj/`), filtro de visibilidad con la máscara. `visor.py`: ajustes del visor por la interfaz (SlateInspector; nombres de menú en español).
- `aspecto_camara.py`: lo que le hace una cámara real a la imagen (lente gran angular con distorsión fija por cámara, tono y color pobres, viñeta, ruido, definición reducida, gotas con lluvia, fecha y hora, compresión). `anotacion.anotar` calcula las cajas con esa misma distorsión; las máscaras guardadas no la tienen.
- El visor debe estar en vista de juego, FOV 102° (lo necesario para recortar 16:9 a los 98° que se capturan; el lente los deja en ~90°), porcentaje de pantalla 100 y en tiempo real; `capturar_dataset.py` lo comprueba y lo ajusta al empezar en los menús de la barra del visor (si otra ventana flotante la tapa, solo avisa: esos ajustes se quedan puestos mientras el editor siga abierto). La imagen se captura con antialiasing y la máscara sin él (`ShowFlag.AntiAliasing` por la consola del editor). Detalle en la sección 10.1 de la especificación.
- Unas 3 escenas por minuto (3 imágenes por escena). No hace falta que el editor tenga el foco ("Usar menos CPU en segundo plano" está desactivado), pero no debe estar minimizado ni tocarse el visor mientras captura.

## Entrenamiento (pipeline/)

- `pipeline/entrenar.py [--nombre prueba] [--epocas 40] [--imgsz 960] [--batch 4]`: YOLO26s preentrenado sobre `dataset/motos_yolo`; al terminar evalúa el conjunto de prueba por franja y lluvia (`--solo-evaluar <pesos>` repite solo eso). Salida en `runs/motos/<nombre>/`: `weights/best.pt`, gráficas y `evaluacion.json`. Lanzarlo con la salida en `dataset/entreno_<nombre>_log.txt` para verlo en vivo con `pipeline/progreso.py --entreno <nombre>`.
- Con el editor abierto y el tiempo real del visor apagado caben `--imgsz 960 --batch 4`: la GPU va a 62-69 °C, 1,2 min por época con 705 imágenes. No usar el editor mientras tanto: la VRAM queda casi llena. Al terminar una captura hay que apagar ese tiempo real a mano (`visor._poner_casilla(u, 2, "Visor en tiempo real", False)`) porque la GPU sigue al 97 % sin capturar; `capturar_dataset.py` lo reactiva al empezar.
- `pipeline/cadena_final.ps1 [-Escenas 1000] [-Epocas 40] [-Imgsz 1280]`: cadena sin supervisión (captura con `vigilar_editor.ps1`, armado, cierre forzado del editor y entrenamiento `final` con batch 3, o 2 si falla). `capturar_dataset.py` salta las escenas hechas, así que relanzarla continúa donde iba; los pasos quedan en `dataset/cadena_log.txt` y las temperaturas de la GPU en `dataset/crudo_temperaturas.txt`. Avance: `progreso.py --total 3000 --despues final`. Tras el cierre forzado, el editor puede abrir con "Restaurar paquetes": omitirlo. `pipeline/cerrar_al_terminar.ps1`, lanzado aparte, espera a que acabe la cadena (bien o mal) y cierra todo lo de Unreal y el avance en vivo, para que la GPU no siga cargada; con `-Apagar` además apaga el equipo 15 minutos después (se cancela con `shutdown /a`).
- Prueba del 2026-11-01 (1002 imágenes, 40 épocas, datos sintéticos): mAP50 0,973 y mAP50-95 0,761 en prueba. Día 0,979, transición 0,979, noche 0,947. Las pérdidas se concentran en las motos lejanas de noche (recall del 86 % entre 24 y 40 px) y en la fila apretada del fondo. Unos 40-55 % de los falsos positivos caen sobre motos que existen pero se descartaron a propósito.
- Modelo final del 2026-11-02: `runs/motos/final/weights/best.pt` (3000 imágenes de 1000 escenas, semillas 1-1000; 40 épocas a `--imgsz 1280 --batch 3`, 2 h, 3 min por época, GPU a 72 °C como máximo). En prueba (300 imágenes sintéticas): mAP50 0,987, mAP50-95 0,843, precisión 0,955, recall 0,954. mAP50 / mAP50-95: día 0,990 / 0,855, transición 0,989 / 0,846, lluvia 0,982 / 0,813, noche 0,980 / 0,811, cámara A 0,984 / 0,812, B 0,992 / 0,864, C 0,984 / 0,849. Detalle en `runs/motos/final/evaluacion.json`.
- Copia en GitHub: Release `modelo-final-v1` con `best.pt` y `motos_yolo.tar` (`dataset/motos_yolo` sin los `.cache`, hecho con `tar -cf dataset/motos_yolo.tar --exclude='*.cache' -C dataset motos_yolo`). Para recuperarlos: `gh release download modelo-final-v1 --repo aveiaAvellanada/ParqueaderoMotos --dir descarga` y `tar -xf descarga/motos_yolo.tar -C dataset`. `dataset/crudo` no está en la Release: tiene las mismas imágenes con otra estructura.
- La GPU tiene objetivo de 83 °C (`nvidia-smi -q -d TEMPERATURE`). La captura la lleva a 76-87 °C y por encima del objetivo baja un poco la frecuencia: 10,6 min acumulados de `SW Thermal Slowdown` en `nvidia-smi -q -d PERFORMANCE` tras la captura de las 3000 imágenes, 0 de `HW Thermal Slowdown`.

## Puestos libres (pipeline/, fase 7)

Este es el objetivo final del trabajo: saber en todo momento cuántos puestos hay libres, dónde están y cuántas motos hay, juntando las 3 cámaras. No hace falta el editor, ni reentrenar, ni generar imágenes.

- `pipeline/puestos.py`: cada puesto se proyecta a cada cámara con la calibración de `CAMARAS` y los `LENTES` de `aspecto_camara.py` (caja esperada de una moto parada en él). Antes de leer, cada cámara corrige su pequeño giro con las detecciones (`Vista.alinear`, búsqueda de pitch y yaw que más hace coincidir detecciones y cajas esperadas): sin esto el acierto cae de 96,3 % a 90,6 %. Cada cámara aporta rasgos (coincidencia, confianza, tapado, luz); una regresión logística los suma entre cámaras y una segunda la corrige con la ocupación del lote y de los vecinos (`pesos_puestos.json`, en git).
- Tres estados: `libre` (prob ≤ 0,2 y hay luz), `ocupado` (prob ≥ 0,8) y `sin_confirmar`. Un puesto sin luz (`LUZ_LIBRE` = 15 en la mejor cámara) nunca se da por libre: la cuenta real de libres queda entre `libres` y `libres + sin_confirmar`. Estimaciones de `informe`: `libres_estimados` = `libres + sin_confirmar / 2`; `motos` = `ocupados + motos_fuera_de_puesto` + la probabilidad sumada de los puestos sin confirmar.
- `pipeline/vigilar_puestos.py <A> <B> <C> [--cada 2] [--salida runs/puestos/vivo]`: video o `rtsp://` de cada cámara. Deja `estado.json` (conteos y, por puesto, zona, coordenadas en metros y estado) y `mapa.png`. Cuesta ~0,27 s por lectura con las 3 cámaras. `Seguimiento` toma la mediana de 5 lecturas: un cambio se ve a la tercera (4 s con `--cada 2`) y dos lecturas equivocadas no cambian nada.
- `pipeline/evaluar_puestos.py --conjunto val|test [--hojas N]`: mide contra el plan de cada escena (`--ajustar` vuelve a aprender los pesos en val). Salida en `runs/puestos/`: `evaluacion_<conjunto>.json` y `hojas/`. La verdad es `personas.plan_completo(semilla)`: la moto ocupa su puesto si su estado es `puesto` o `mal_puesta`.
- Resultado del 2026-11-02 en las 100 escenas de prueba (imágenes sintéticas, fotos sueltas): obligado a decidir en los 340 puestos (prob ≥ 0,5) acierta el 96,34 %; con los tres estados deja 6,75 % sin confirmar, y cuando dice libre acierta el 98,53 % y cuando dice ocupado el 98,34 %. Error medio de `libres_estimados` 4,2 puestos (p90 9,0); la cuenta real queda dentro del rango en el 98 % de las escenas; error medio de `motos` 4,3. Por grupo, decidiendo en todos: día 97,33 %, transición 96,27 %, noche 94,55 % (11,87 % sin confirmar, error 6,8), lluvia 95,67 %, casi lleno 96,97 % (cuando dice libre, 96,36 %). Detalle en `runs/puestos/evaluacion_test.json`.
- Límites: solo encuentra ~52 % de las motos fuera de puesto (209 de 405), y las que dice las acierta el 92 %. Los puestos 306-314 y 338-340 son los peores: los ve poco y mal una sola cámara. En video de verdad no se ha medido, y `rtsp://` no se ha probado con una cámara (no hay ninguna). Para usarlo con otras cámaras hay que calibrar `CAMARAS` y `LENTES` con al menos una imagen de cada una.

## Demostración (pipeline/, fase 8)

Unreal maximizado en vista de juego y un panel local encima, visto por Chrome Remote Desktop: el profesor pide hora, clima, ocupación y dónde poner una moto, y el modelo responde con las 3 cámaras. No reentrena nada ni toca `best.pt` ni `pesos_puestos.json`. Diseño y resultados: `docs/superpowers/specs/2026-11-02-demo-entrega-final-design.md`. Uso: `docs/GUIA_DEMO.md`.

- `AbrirDemo.bat` corre `pipeline/panel_demo.py`: servidor en `127.0.0.1:8765` (solo este equipo), Edge en modo app (`ventanas_demo.py`, perfil en `runs/demo/perfil_edge`), reintento de conexión cada 5 s (conectado, solo mira que el puerto 8000 siga abierto: así nota que Unreal se cerró sin llamarlo, porque un cuadro modal lo dejaría esperando) y vigilancia del editor. `panel_demo.py --falsa` sirve la página sin Unreal ni GPU, con `sesion_falsa.py`.
- `demo_escena.py`: el pedido del profesor sobre la semilla, las motos a mano y la verdad por puesto (ocupado, invadido o libre, con una moto de referencia de 195×65 cm). `demo_ronda.py`: `Sesion`, una ronda de punta a punta y lo que guarda en `runs/demo/<fecha>_s<semilla>/`. También por línea de comandos (`demo_ronda.py --semilla N --hora HH:MM --clima ... --poner P:COLOCACION:LADO`). `pipeline/panel/index.html` no carga nada de internet.
- `verificar_demo.py`: `tiempos`, `ventana`, `equivalencia`, `seguidas`, `rondas` (hora, clima, ocupación y colocación sorteados desde la semilla 5001, en `runs/demo/comprobacion/`), `pasillos` (una moto en cada pasillo, por turnos) e `integridad`. Anota en `runs/demo/factibilidad.json`.
- Comprobación del 2026-11-02, sin sesión remota: equivalencia 0,15 puntos, 30 de 30 rondas (14,3 s de media), pesos y validación sin cambios. Una moto en un pasillo solo se encuentra en los cuatro del medio (puestos 51 a 242): 8 de 8, frente a 0 de 6 en los otros tres. Allí YOLO la ve, pero mide menos de `ALTO_FUERA` y `motos_fuera` la descarta. Lo que falta medir con la conexión remota está en la sección 7 del diseño.
- Modo inmersivo (`INMERSIVO` en `demo_ronda.py`): esconde la consola "Cmd" que usan `preparar_visor` y `restaurar_visor`, así que se entra después de prepararlos y se sale antes de restaurar. Se entra con F11, y se sale con la casilla del extremo derecho de la barra del visor (`visor.inmersivo`). El visor queda en 1920×980 y necesita FOV 104 (`ajustar_fov`); la imagen sigue recortada a 98°.
- Un cuadro modal del editor ("Restaurar paquetes", "Guardar contenido") detiene el MCP: cada llamada espera `TIMEOUT_UNREAL` (120 s). El panel avisa a los 2 minutos y se conecta solo cuando el cuadro se cierra.
- Al cerrar el editor siempre pide "Guardar contenido": las escenas ensucian el nivel y los `MI_*`. Hay que elegir **No guardar**; `Content/` no debe cambiar.
- Con la demostración abierta el visor va en tiempo real: GPU al 97 %, 82 °C. Terminar demostración lo apaga.

## Python (pipeline/.venv)

- Python 3.11 (`py -3.11`). El Python 3.12 del sistema no se usa aquí.
- Activar: `pipeline\.venv\Scripts\activate` (o llamar directo a `pipeline\.venv\Scripts\python.exe`).
- PyTorch se instaló **primero** desde el índice oficial de CUDA 13.2, y después ultralytics y opencv-python:
  ```
  pip install torch torchvision --index-url https://download.pytorch.org/whl/cu132
  pip install ultralytics opencv-python
  ```
  Si alguna vez reinstalas, conserva ese orden. Si ultralytics se instala antes, trae PyTorch sin GPU. CUDA 13.4 (`cu134`) es más nuevo que lo que soporta el driver actual.
- Versiones instaladas (2026-10-29): Python 3.11.9 · torch 2.15.0+cu132 · torchvision 0.29.2+cu132 · ultralytics 8.4.193 · opencv-python 5.0.0.93.
- Verificación rápida: `pipeline\.venv\Scripts\python.exe -c "import torch; print(torch.cuda.is_available(), torch.cuda.get_device_name(0))"` debe imprimir `True NVIDIA GeForce RTX 4060`.
- Ultralytics guarda su configuración global en `%APPDATA%\Ultralytics\settings.json`. En los scripts pasa siempre rutas explícitas (`dataset/…`, `project=` para las salidas) para no depender de su `datasets_dir` por defecto.

## Convenciones

- Responde en español.
- No borrar nada fuera de esta carpeta.
- Preguntar antes de instalar programas nuevos.
