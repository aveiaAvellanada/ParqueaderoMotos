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
| `AbrirAsistenteSimulador.bat` | Abre el asistente de voz conectado al simulador: Unreal si hace falta, `panel_demo.py --sin-ventana` y `asistente_voz/app.py --simulador` | sí |
| `RestaurarRespaldo.ps1` | En un clon nuevo, baja y extrae la Release `respaldo-2026-11-26` (todo lo que no va en git; sección "Respaldo en GitHub") | sí |
| `.mcp.json` | Conexión de Claude Code al MCP de Unreal (`unreal-mcp`) | sí |
| `.claude/settings.json` | Activa el plugin `unreal-engine-skills-for-claude-code@claude-plugins-official` | sí |
| `Scripts/` | Construcción y verificación del nivel a través del MCP (`generar_*.py`, `verificar_*.py`, `captura_cenital.py`); `layout_parqueadero.py` es el apéndice A de la especificación | sí |
| `docs/` | `ESPECIFICACION_PARQUEADERO_UNREAL.md` (fuente de verdad del proyecto) y `capturas/` de cada fase | sí |
| `pipeline/` | Scripts de Python (captura, conversión a formato YOLO, entrenamiento, puestos libres, demostración) | sí |
| `pipeline/.venv/` | Entorno virtual de Python 3.11 (versiones exactas en `pipeline/requirements_congelado.txt`) | no |
| `dataset/` | Dataset sintético generado | no (solo `.gitkeep`) |
| `fotos_reales/` | Sin uso (el 2026-11-01 no iba a haber material real; el video real llegó después a `grabacionesReales/`) | no (solo `.gitkeep`) |
| `grabacionesReales/` | Video de las cámaras reales 1 y 3 (sección "Cámaras reales") | no (está en la Release `respaldo-2026-11-26`; tampoco está en `.gitignore`: no agregarlo) |
| `parkinglot.dxf` (y `parkinglot.dxf~`) | Plano del lote en DXF (2026-10-30); ningún script lo lee | no (está en la Release `respaldo-2026-11-26`; no agregarlo) |
| `runs/`, `weights/` | Salidas de entrenamiento y pesos de Ultralytics | no |
| `personas/` | Zips de los modelos de personas (Sketchfab) | no |
| `Balance_grabaciones_reales.pdf`, `Modelo_grabaciones_reales.pdf`, `Ocupacion_sin_modelo.pdf` | Informes en PDF para el profesor y el equipo (2026-11-11 y 2026-11-12) | sí |
| `Guia_estudio_sustentacion.pdf` | Guía de estudio del equipo para la sustentación (2026-11-12): todo el proyecto explicado fácil, resultados, límites, lo que dijo el profesor, preguntas probables y cifras | sí |
| `asistente_voz/` | Cuarta entrega (procesamiento de lenguaje natural, 2026-11-26): asistente de voz sin internet ni Unreal (sección "Asistente de voz") | sí, salvo `.venv/`, `modelos/` y `registro/` |
| `Entrega_3/`, `Entrega_4/` | Lo que se entregó en la tercera y la cuarta entrega: informe, manual (cuarta) y zip de scripts (sección "Cuarta entrega: documentos") | sí |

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
- El editor no puede estar minimizado: el SlateInspector no ve ninguna ventana y `capturar_dataset.py` se detiene. `pipeline/vigilar_editor.ps1 <registro>`, lanzado junto a la generación, lo restaura si se minimiza y mantiene despierto el equipo. Con `-Proceso verificar_demo.py` vigila mientras corre otro script (por defecto, `capturar_dataset.py`).
- Si el editor abre con el cuadro "Restaurar paquetes", queda detenido aunque el puerto 8000 esté abierto: hay que omitir la restauración a mano.
- Reflectores: SpotLight de 5000 lm con fotocelda (`clima.py` los enciende con el sol a menos de 3°).
- `vista_superior.py [prefijo]`: plano superior (Norte arriba) armado con capturas cenitales desde 150 m con el visor a FOV 10° (casi ortográfico), con cuadrícula en metros, lote, caseta, postes y árboles numerados; deja la escena y el FOV (94°) como estaban.
- Vista de juego sin tocar el visor: `ShowFlag.Editor 0`, `ShowFlag.Game 1` y `ShowFlag.Grid 0` por la consola del editor (`pipeline/visor.py: vista_juego`); al terminar, volver a 2.
- Las ventanas flotantes del editor (p. ej. "Registro de mensajes", que se abre sola tras importar) tapan la barra del visor y los ajustes por menú fallan: cerrarlas (`SlateInspector Windows close`).

## Captura y anotación (pipeline/, fase 5)

- Una vez: `Scripts/generar_mascaras.py` (stencil por moto, `M_MascaraMotos`, `Postproceso_Mascara`). Después `pipeline/capturar_dataset.py <salida> --escenas N [--semilla-inicial S] [--mascaras]` → `images/`, `labels/` (YOLO), `meta/` (JSON), `mascaras/`. Verificación: `pipeline/dibujar_cajas.py <salida> [--descartadas]` → `revision/` (cajas dibujadas con OpenCV desde los `.txt` YOLO, hojas de 4).
- `anotacion.py`: cámara, proyección de los vértices del mesh (cache `geometria.npz` junto a cada OBJ de `Recursos/motos_obj/`), filtro de visibilidad con la máscara. `visor.py`: ajustes del visor por la interfaz (SlateInspector; nombres de menú en español).
- `aspecto_camara.py`: lo que le hace una cámara real a la imagen (lente gran angular con distorsión fija por cámara, tono y color pobres, viñeta, ruido, definición reducida, gotas con lluvia, fecha y hora, compresión). Desde el 2026-11-11 está medido contra el video real (sección "Simulador igual al lote real"). `anotacion.anotar` calcula las cajas con esa misma distorsión; las máscaras guardadas no la tienen.
- El visor debe estar en vista de juego, porcentaje de pantalla 100 y en tiempo real, con el FOV de cada cámara (desde el 2026-11-11 cada una tiene el suyo, `ajustar_fov`; cambiarlo cuesta ~3 s, así que las que lo comparten se capturan juntas); `capturar_dataset.py` lo comprueba y lo ajusta al empezar en los menús de la barra del visor (si otra ventana flotante la tapa, solo avisa: esos ajustes se quedan puestos mientras el editor siga abierto). La imagen se captura con antialiasing y la máscara sin él (`ShowFlag.AntiAliasing` por la consola del editor). Detalle en la sección 10.1 de la especificación.
- Unas 3 escenas por minuto (3 imágenes por escena). No hace falta que el editor tenga el foco ("Usar menos CPU en segundo plano" está desactivado), pero no debe estar minimizado ni tocarse el visor mientras captura.

## Entrenamiento (pipeline/)

- `pipeline/entrenar.py [--nombre prueba] [--epocas 40] [--imgsz 960] [--batch 4]`: YOLO26s preentrenado sobre `dataset/motos_yolo`; al terminar evalúa el conjunto de prueba por franja y lluvia (`--solo-evaluar <pesos>` repite solo eso). Salida en `runs/motos/<nombre>/`: `weights/best.pt`, gráficas y `evaluacion.json`. Lanzarlo con la salida en `dataset/entreno_<nombre>_log.txt` para verlo en vivo con `pipeline/progreso.py --entreno <nombre>`.
- Con el editor abierto y el tiempo real del visor apagado caben `--imgsz 960 --batch 4`: la GPU va a 62-69 °C, 1,2 min por época con 705 imágenes. No usar el editor mientras tanto: la VRAM queda casi llena. Al terminar una captura hay que apagar ese tiempo real a mano (`visor._poner_casilla(u, 2, "Visor en tiempo real", False)`) porque la GPU sigue al 97 % sin capturar; `capturar_dataset.py` lo reactiva al empezar.
- `pipeline/cadena_final.ps1 [-Escenas 1000] [-Epocas 40] [-Imgsz 1280] [-Camaras A,C]`: cadena sin supervisión (captura con `vigilar_editor.ps1`, armado, cierre forzado del editor y entrenamiento `final` con batch 3, o 2 si falla). `capturar_dataset.py` salta las escenas hechas, así que relanzarla continúa donde iba; los pasos quedan en `dataset/cadena_log.txt` y las temperaturas de la GPU en `dataset/crudo_temperaturas.txt`. Avance: `progreso.py --total 2000 --despues final` (escenas × cámaras). Desde el 2026-11-11 el dataset es solo de las cámaras A y C, las del lote real (`capturar_dataset.py` y `armar_dataset.py` usan `--camaras A C` por defecto); el de 3 cámaras y su modelo quedaron en `dataset/v1_3camaras` y `runs/motos/final_v1_3camaras`. Tras el cierre forzado, el editor puede abrir con "Restaurar paquetes": omitirlo. `pipeline/cerrar_al_terminar.ps1`, lanzado aparte, espera a que acabe la cadena (bien o mal) y cierra todo lo de Unreal y el avance en vivo, para que la GPU no siga cargada; con `-Apagar` además apaga el equipo 15 minutos después (se cancela con `shutdown /a`). Con `-Relanzar N`, si la cadena se detiene porque la captura no terminó, la vuelve a lanzar con los mismos argumentos hasta N veces antes de cerrar. La cadena solo da 3 intentos a la captura: el 2026-11-11 se gastaron 2 en el mismo fallo de la interfaz (el campo del FOV que tardaba en aparecer; ahora `visor._escribir_en_campo` lo espera y, si no sale, lanza `ErrorVisor` y la captura repite la escena).
- Prueba del 2026-11-01 (1002 imágenes, 40 épocas, datos sintéticos): mAP50 0,973 y mAP50-95 0,761 en prueba. Día 0,979, transición 0,979, noche 0,947. Las pérdidas se concentran en las motos lejanas de noche (recall del 86 % entre 24 y 40 px) y en la fila apretada del fondo. Unos 40-55 % de los falsos positivos caen sobre motos que existen pero se descartaron a propósito.
- Modelo final del 2026-11-12 (cámaras A y C, simulador igual al lote real): `runs/motos/final/weights/best.pt`. 2000 imágenes de 1000 escenas, semillas 1-1000: train 1398, val 402, test 200, con 186 006 motos. 40 épocas a `--imgsz 1280 --batch 3` en 1 h 34 min. La captura tardó 7 h 50 min y se cayó dos veces por el campo del FOV. En prueba (200 imágenes sintéticas del simulador nuevo): mAP50 0,990, mAP50-95 0,897, precisión 0,961, recall 0,964. mAP50 / mAP50-95: día 0,991 / 0,902, transición 0,990 / 0,893, lluvia 0,987 / 0,870, noche 0,988 / 0,887, cámara A 0,991 / 0,891, C 0,988 / 0,904. No es comparable uno a uno con el anterior: el conjunto de prueba es de otro simulador. En el video real (los 146 cuadros de prueba de las 13:00, contra las etiquetas de los maestros; `runs/reales/reales_v1/prueba_modelos_2026-11-12.json`): mAP50 0,823, mAP50-95 0,626, precisión 0,939, recall 0,752. El de 3 cámaras sacaba ahí 0,478, el adaptado `reales_v1`, 0,947, y `reales_v2` (adaptado desde este modelo), 0,931.
- Modelo anterior, del 2026-11-02, hoy en `runs/motos/final_v1_3camaras` (3000 imágenes de 1000 escenas, semillas 1-1000; 40 épocas a `--imgsz 1280 --batch 3`, 2 h, 3 min por época, GPU a 72 °C como máximo). En prueba (300 imágenes sintéticas): mAP50 0,987, mAP50-95 0,843, precisión 0,955, recall 0,954. mAP50 / mAP50-95: día 0,990 / 0,855, transición 0,989 / 0,846, lluvia 0,982 / 0,813, noche 0,980 / 0,811, cámara A 0,984 / 0,812, B 0,992 / 0,864, C 0,984 / 0,849. Detalle en `runs/motos/final_v1_3camaras/evaluacion.json`.
- Copia en GitHub: Release `modelo-final-v1` con `best.pt` y `motos_yolo.tar` (`dataset/motos_yolo` sin los `.cache`, hecho con `tar -cf dataset/motos_yolo.tar --exclude='*.cache' -C dataset motos_yolo`). Para recuperarlos: `gh release download modelo-final-v1 --repo aveiaAvellanada/ParqueaderoMotos --dir descarga` y `tar -xf descarga/motos_yolo.tar -C dataset`. `dataset/crudo` no está en esa Release: tiene las mismas imágenes con otra estructura (sí está en `respaldo-2026-11-12`).
- La GPU tiene objetivo de 83 °C (`nvidia-smi -q -d TEMPERATURE`). La captura la lleva a 76-87 °C y por encima del objetivo baja un poco la frecuencia: 10,6 min acumulados de `SW Thermal Slowdown` en `nvidia-smi -q -d PERFORMANCE` tras la captura de las 3000 imágenes, 0 de `HW Thermal Slowdown`.

## Puestos libres (pipeline/, fase 7)

Este es el objetivo final del trabajo: saber en todo momento cuántos puestos hay libres, dónde están y cuántas motos hay, juntando las cámaras. No hace falta el editor, ni reentrenar, ni generar imágenes.

- Desde el 2026-11-11 se juntan solo A y C (`pu.CAMARAS_LOTE`, las reales 1 y 3); `vistas_fijas` usa esas por defecto. Ven 278 de los 364 puestos, los mismos que en el lote real. Los otros 86 (fila sencilla Norte, Doble_1 y 8 de Doble_2) quedan `sin_camara`: `clasificar(prob, luz, vistos(vistas))` no los da ni libres ni ocupados, `informe` los cuenta aparte, y `evaluar_puestos.py` los deja fuera del ajuste y de los aciertos (las cuentas reales de libres y motos son las de los puestos vistos). Las motos fuera de puesto también: solo cuentan las que alguna cámara ve (`Vista.ve_en_piso`, el punto a 60 cm del piso dentro de la imagen). Las demás quedan en `fuera_sin_camara`.
- `pesos_puestos.json` se volvió a aprender el 2026-11-12 con A y C y el modelo nuevo (`evaluar_puestos.py --ajustar`, 201 escenas de validación). El de 3 cámaras quedó en `runs/puestos/v1_3camaras/pesos_puestos.json`, junto con sus detecciones, evaluaciones y hojas. Las detecciones guardadas (`runs/puestos/detecciones_*.npz`) llevan la huella de los pesos de YOLO y se rehacen solas si cambian.
- Resultado del 2026-11-12 con A y C en las 100 escenas de prueba (imágenes sintéticas del simulador nuevo, 278 puestos vistos; detalle en `runs/puestos/evaluacion_test.json`):
  - Obligado a decidir, acierta el 95,55 %. Con los tres estados deja 7,87 % sin confirmar; cuando dice libre acierta el 98,05 % y cuando dice ocupado el 98,20 %.
  - Error medio de `libres_estimados` 4,2 puestos (p90 9,0). La cuenta real queda dentro del rango en el 94 % de las escenas. Error medio de `motos` 3,7.
  - Por grupo, decidiendo en todos: día 95,50 %, transición 95,06 %, noche 95,82 %, lluvia 94,91 %, casi vacío 99,11 %, casi lleno 95,73 % (ahí, cuando dice libre, acierta el 91,59 %).
  - Motos fuera de puesto: de las 223 que ve alguna cámara encuentra 98 (44 %); de las 104 que dice, acierta 98 (94 %). Otras 189 quedan donde no ve ninguna cámara.
  - Puestos con más fallos: 111, 112, 126, 127 y 98. En validación: 96,48 %, 6,55 % sin confirmar, libre 98,35 %, ocupado 98,32 %.
- Lo de abajo es de las 3 cámaras, con el modelo y el simulador anteriores; no es comparable uno a uno.

- `pipeline/puestos.py`: cada puesto se proyecta a cada cámara con la calibración de `CAMARAS` y los `LENTES` de `aspecto_camara.py` (caja esperada de una moto parada en él). Antes de leer, cada cámara corrige su pequeño giro con las detecciones (`Vista.alinear`, búsqueda de pitch y yaw que más hace coincidir detecciones y cajas esperadas): sin esto el acierto cae de 96,3 % a 90,6 %. Cada cámara aporta rasgos (coincidencia, confianza, tapado, luz); una regresión logística los suma entre cámaras y una segunda la corrige con la ocupación del lote y de los vecinos (`pesos_puestos.json`, en git).
- Tres estados: `libre` (prob ≤ 0,2 y hay luz), `ocupado` (prob ≥ 0,8) y `sin_confirmar`. Un puesto sin luz (`LUZ_LIBRE` = 15 en la mejor cámara) nunca se da por libre: la cuenta real de libres queda entre `libres` y `libres + sin_confirmar`. Estimaciones de `informe`: `libres_estimados` = `libres + sin_confirmar / 2`; `motos` = `ocupados + motos_fuera_de_puesto` + la probabilidad sumada de los puestos sin confirmar.
- `pipeline/vigilar_puestos.py <A> <C> [--cada 2] [--salida runs/puestos/vivo] [--camaras A C]`: video o `rtsp://` de cada cámara del simulador (para las reales, `vigilar_reales.py`). Deja `estado.json` (conteos y, por puesto, zona, coordenadas en metros y estado) y `mapa.png`. Cuesta ~0,27 s por lectura con las 3 cámaras. `Seguimiento` toma la mediana de 5 lecturas: un cambio se ve a la tercera (4 s con `--cada 2`) y dos lecturas equivocadas no cambian nada.
- `pipeline/evaluar_puestos.py --conjunto val|test [--hojas N] [--camaras A C]`: mide contra el plan de cada escena (`--ajustar` vuelve a aprender los pesos en val). Salida en `runs/puestos/`: `evaluacion_<conjunto>.json` y `hojas/`. La verdad es `personas.plan_completo(semilla)`: la moto ocupa su puesto si su estado es `puesto` o `mal_puesta`.
- Resultado del 2026-11-02 en las 100 escenas de prueba (imágenes sintéticas, fotos sueltas): obligado a decidir en los 340 puestos (prob ≥ 0,5) acierta el 96,34 %; con los tres estados deja 6,75 % sin confirmar, y cuando dice libre acierta el 98,53 % y cuando dice ocupado el 98,34 %. Error medio de `libres_estimados` 4,2 puestos (p90 9,0); la cuenta real queda dentro del rango en el 98 % de las escenas; error medio de `motos` 4,3. Por grupo, decidiendo en todos: día 97,33 %, transición 96,27 %, noche 94,55 % (11,87 % sin confirmar, error 6,8), lluvia 95,67 %, casi lleno 96,97 % (cuando dice libre, 96,36 %). Detalle en `runs/puestos/evaluacion_test.json`.
- Límites: solo encuentra ~52 % de las motos fuera de puesto (209 de 405), y las que dice las acierta el 92 %. Los puestos 306-314 y 338-340 son los peores: los ve poco y mal una sola cámara. En video de verdad no se ha medido, y `rtsp://` no se ha probado con una cámara (no hay ninguna). Para usarlo con otras cámaras hay que calibrar `CAMARAS` y `LENTES` con al menos una imagen de cada una.

## Demostración (pipeline/, fase 8)

Unreal maximizado en vista de juego y un panel local encima, visto por Chrome Remote Desktop: el profesor pide hora, clima, ocupación y dónde poner una moto, y el modelo responde con las cámaras A y C (desde el 2026-11-11; antes, las 3). No reentrena nada ni toca `best.pt` ni `pesos_puestos.json`.

- Dos cámaras (2026-11-11): `demo_ronda.CAMARAS` = `pu.CAMARAS_LOTE`. La página toma las cámaras de `/api/mapa` (botones de la vista y miniaturas), atenúa en el plan los 86 puestos que no ve ninguna y avisa al elegir uno; el modelo responde "Ninguna cámara lo ve" y ese puesto no se califica (`calificacion` `sin_camara`). Las cuentas del lote y "En los N puestos que ven las cámaras" son solo de los vistos; la fila "Sin cámara" dice cuántos libres había ahí.
- La demostración usa `runs/motos/final/weights/best.pt`, el modelo de A y C entrenado el 2026-11-12, con `pesos_puestos.json` aprendido de nuevo ese día. La línea base de `integridad` se fijó después (`verificar_demo.py fijar`). `test_demo.py` pasa entero: 121 pruebas, sin ninguna saltada (la de la verdad de validación ya usa el plano actual: 260 invadidos, 1961 propias).
- Comprobación con Unreal del 2026-11-12 (`factibilidad.json`: `equivalencia_final`, `rondas`, `pasillos`):
  - Equivalencia: 0,54 puntos, pasa.
  - Rondas: 30 de 30, pero a 39,9 s de media (máximo 52,3; 4 pasan de 45 s y 29 de 30 s), contra 14,3 s el 2026-11-02. En los 25 puestos elegidos hubo 16 aciertos, 3 fallas, 3 dudas y 3 sin cámara.
  - La causa probable de la lentitud es el supermuestreo al 200 % durante toda la sesión, más la GPU a 85 °C con freno térmico y los cambios de FOV. No está medido: la prueba de 200 % contra 100 % falló porque el editor había quedado en inmersivo.
  - Moto en un pasillo: solo se encuentra en los pasillos y = 1628 y 2264 (4 de 4), y en ninguno de los otros cinco (0 de 10).
- `sesion_falsa.py` y `test_demo.py` leen una escena de validación con sus detecciones guardadas: las de `runs/puestos` si son del modelo de ahora; si no, las de `dataset/v1_3camaras/motos_yolo` con `runs/puestos/v1_3camaras` (de ellas usan A y C). Diseño y resultados: `docs/superpowers/specs/2026-11-02-demo-entrega-final-design.md`. Uso: `docs/GUIA_DEMO.md`.

- `AbrirDemo.bat` corre `pipeline/panel_demo.py`: servidor en `127.0.0.1:8765` (solo este equipo), Edge en modo app (`ventanas_demo.py`, perfil en `runs/demo/perfil_edge`), reintento de conexión cada 5 s (conectado, solo mira que el puerto 8000 siga abierto: así nota que Unreal se cerró sin llamarlo, porque un cuadro modal lo dejaría esperando) y vigilancia del editor. `panel_demo.py --falsa` sirve la página sin Unreal ni GPU, con `sesion_falsa.py`.
- `demo_escena.py`: el pedido del profesor sobre la semilla, las motos a mano y la verdad por puesto (ocupado, invadido o libre, con una moto de referencia de 195×65 cm). `demo_ronda.py`: `Sesion`, una ronda de punta a punta y lo que guarda en `runs/demo/<fecha>_s<semilla>/`. También por línea de comandos (`demo_ronda.py --semilla N --hora HH:MM --clima ... --poner P:COLOCACION:LADO`). `pipeline/panel/index.html` no carga nada de internet.
- `verificar_demo.py`: `tiempos`, `ventana`, `equivalencia`, `seguidas`, `rondas` (hora, clima, ocupación y colocación sorteados desde la semilla 5001, en `runs/demo/comprobacion/`), `pasillos` (una moto en cada pasillo, por turnos) e `integridad`. Anota en `runs/demo/factibilidad.json`.
- Comprobación del 2026-11-02, sin sesión remota: equivalencia 0,15 puntos, 30 de 30 rondas (14,3 s de media), pesos y validación sin cambios. Una moto en un pasillo solo se encuentra en los cuatro del medio (puestos 51 a 242): 8 de 8, frente a 0 de 6 en los otros tres. Allí YOLO la ve, pero mide menos de `ALTO_FUERA` y `motos_fuera` la descarta. Lo que falta medir con la conexión remota está en la sección 7 del diseño.
- Modo inmersivo (`INMERSIVO` en `demo_ronda.py`): esconde la consola "Cmd" que usan `preparar_visor` y `restaurar_visor`, así que se entra después de prepararlos y se sale antes de restaurar. Se entra con F11, y se sale con la casilla del extremo derecho de la barra del visor (`visor.inmersivo`). El visor queda en 1920×980 y necesita FOV 104 (`ajustar_fov`); la imagen sigue recortada a 98°. Por lo mismo, el supermuestreo (`SUPERMUESTREO`, porcentaje de pantalla 200) se pone en `conectar` antes de entrar y se quita en `cerrar` después de salir: `capturar_escena` llama a `capturar_imagenes(..., supermuestreo=False)`, porque en inmersivo no hay consola para cambiarlo por toma.
- Un cuadro modal del editor ("Restaurar paquetes", "Guardar contenido") detiene el MCP: cada llamada espera `TIMEOUT_UNREAL` (120 s). El panel avisa a los 2 minutos y se conecta solo cuando el cuadro se cierra.
- `Sesion.cerrar` reintenta una vez si falla la interfaz (`visor.ErrorVisor`: con la GPU cargada los menús tardan). Si aun así no puede dejar el editor como estaba, lo avisa por stderr: hay que revisar a mano el modo inmersivo, el porcentaje de pantalla y el tiempo real del visor. El 2026-11-12 el editor quedó en inmersivo, al 200 % y en tiempo real sin ningún aviso. `verificar_demo.py` (`abrir` / `cerrar`) pone y quita el supermuestreo igual que `Sesion`.
- Al cerrar el editor siempre pide "Guardar contenido": las escenas ensucian el nivel y los `MI_*`. Hay que elegir **No guardar**; `Content/` no debe cambiar.
- Con la demostración abierta el visor va en tiempo real: GPU al 97 %, 82 °C. Terminar demostración lo apaga.

## Cámaras reales (pipeline/, desde 2026-11-10)

El aviso final (en la entrada de la universidad, para los estudiantes en moto) sale de las cámaras reales, no del simulador. Por ahora las grabaciones llegan por correo; después será en vivo, una imagen cada 10 s.

- Grabaciones en `grabacionesReales/`: `cam1 (1..3).mp4` y `cam3 (1..3).mp4`, del 2026-11-09 a las 07:00, 10:00 y 13:00, HEVC 2560×1440. La cámara real 1 equivale a la sintética A y la 3 a la C; no hay cámara 2. Hay que leerlas de corrido: saltar con seek da cuadros dañados. Entre el 11 y el 29 % de los cuadros salen grises o sin color.
- Detector: `etiquetar_reales.py` (tres modelos maestros que se cruzan, sin etiquetar a mano; `dataset/reales_auto/`) → `entrenar_reales.py` → `runs/reales/reales_v1/weights/best.pt`. Saca mAP50 0,947 en los clips de las 13:00, pero contra las etiquetas de los maestros, no contra una verdad revisada. Partió del modelo sintético de 3 cámaras (el que hoy está en `final_v1_3camaras`).
  - `reales_v2` (2026-11-12, `entrenar_reales.py --nombre reales_v2`, 32 min con Unreal abierto): lo mismo partiendo del modelo sintético nuevo (`runs/motos/final`) y con 300 sintéticas del dataset nuevo. En la misma prueba: mAP50 0,931, mAP50-95 0,731, precisión 0,969, recall 0,874 (`reales_v1`: 0,947 / 0,730 / 0,945 / 0,884). Prácticamente empatados; con 2 clips y etiquetas de los maestros no se sabe cuál es mejor. `vigilar_reales.py` sigue usando `reales_v1` por defecto, y los puestos reales no se han medido con `reales_v2`.
- Calibración: `calibrar_reales.py [--camara cam1] [--sin-guardar]` lee `correspondencias_reales.json` y escribe `camaras_reales.json` más `runs/reales/calibracion/control_<cámara>.jpg`. El JSON de entrada lleva los topes numerados y las filas, leídos a mano en un fondo. Corre en 1,5 min.
  - Modelo de 11 parámetros: posición, giro, FOV, k1, k2 y el centro óptico corrido `cx`, `cy`. Es el mismo de `puestos_reales.LenteReal`.
  - También usa las líneas Norte-Sur de los puestos (LSD). Sin ellas cam3 quedaba girada unos 10°.
  - Error: cam1 2,0 px, cam3 1,4 px. Las dos cámaras coinciden en el piso con 15 cm de mediana.
  - `oclusion` (techo de la caseta en cam1), `parecida` y `notas` se escriben a mano y el script las conserva.
  - Si una cámara se mueve, hay que volver a leer los topes en un fondo nuevo.
- `puestos_reales.py`: plano real de 364 puestos (26 por lado en las filas dobles, más las sencillas) y `VistaReal`, una `puestos.Vista` con la cámara real.
  - Decide con una regla explícita y no con `pesos_puestos.json`: esos pesos, aprendidos en imágenes sintéticas, daban 38 ocupados con el lote lleno.
  - Cada cámara vota moto, algo encima, vacío o no sabe. Ocupado si alguna ve moto. Libre si alguna lo ve vacío, con luz y sin nada encima, y ninguna ve algo encima. Si no, `sin_confirmar`.
  - Se ven 278 puestos. Los otros 86 (fila sencilla Norte, Doble_1 y 8 de Doble_2) quedan `sin_camara`.
- `vigilar_reales.py "<cam1>" "<cam3>" --hora1 HH:MM:SS --hora3 HH:MM:SS [--cada 10] [--salida runs/puestos/reales/<nombre>] [--hojas] [--con-pesos]`:
  - Las horas son las que imprime cada cámara en su primer cuadro; con ellas se sincronizan.
  - Salta los cuadros dañados: grises, o con la saturación por debajo de la mitad de la reciente.
  - Deja `estado.json`, `lecturas.jsonl`, `mapa.png`, las vistas y, con `--hojas`, una hoja por lectura.
  - `motos` cuenta las seguras; `motos_max` suma además las de los puestos sin confirmar.

## Ocupación sin modelo (pipeline/, 2026-11-12)

Propuesta del profesor en la clase del 2026-11-12: con procesamiento de imagen puro (OpenCV), ver el piso desde arriba, marcar los puestos una vez y mirar si encima de cada uno hay algo que no estaba con el lote limpio, sin reconocer motos. Debía funcionar con pocas motos (13:00), mostrar por qué se desbarata con muchas (10:00) y dejar ver ideas para resolverlo. Informe: `Ocupacion_sin_modelo.pdf` en la raíz.

- `pipeline/ocupacion_clasica.py [--horas 3 2] [--limpio 1] [--video] [--cada 10] [--juntar]`: ~1 min con `--video`. Sin editor; sin `--juntar`, tampoco GPU ni modelos.
- Pasos:
  - Lienzo sin distorsión.
  - Vista desde arriba con la homografía del piso (`Rectificador`: `Vista.piso_a_imagen` por la escala; 4 cm/px, 660×1132, Norte arriba).
  - Lote limpio: la mediana de las 07:00 (`runs/reales/calibracion/fondo_cam*_1.png`). Tenía motos en 88, 92, 339 y 341.
  - `algo_encima`: el gris dividido por su versión borrosa (σ 12 px). Cuenta lo que cambió más de 0,25 respecto al limpio y además se aparta más de 0,20 de su entorno; después, morfología y fuera las manchas de menos de 40 px.
  - Por puesto, el interior sin 10 cm a los lados ni 15 cm en las puntas: 0,4 o más es ocupado y 0,15 o menos, libre. Una cámara opina si ve al menos el 80 % del interior; entre cámaras cuenta el mínimo.
- Sombra de perspectiva (`sombras`, `leer_camara`): los puestos se recorren del más cercano a la cámara al más lejano. Cada ocupado tapa en el piso lo que proyecta una moto típica (`pu.MOTO` devuelta al piso con la homografía, agrandada 4 px). Un puesto con menos de la mitad fuera de esas sombras queda `tapado` para esa cámara, y si lo está en todas, sin confirmar.
- Resultado contra el detector (`runs/puestos/reales/clip*/estado.json`, que no es verdad revisada):
  - 13:00: 21 ocupados (el detector, 18) y 196 libres (200); coinciden en 187 de 188. Sin las sombras daba 41 ocupados: con las cámaras a 5,6 m y motos de 1,1 a 1,2 m, cada moto se acuesta sobre 2 o 3 puestos.
  - 10:00: 67 ocupados (102), 92 libres (95) y 115 sin confirmar, de ellos 105 tapados en las dos cámaras. Sin sombras, 173 ocupados.
  - En cuadros sueltos del video: 19-27 ocupados a las 13:00 y 65-72 a las 10:00.
- Ve 274 puestos (el detector, 278): si la cámara ve menos del 80 % del interior, queda sin cámara.
- Junto con el detector (`--juntar`: `Detector`, con sus propias vistas, corre `reales_v1` y la regla de `puestos_reales` sobre las mismas imágenes; `juntar`):
  - Regla: el sin modelo solo confirma libres. Libre si él dice libre y el detector no ve moto; si el detector ve moto, sin confirmar; lo demás, lo que diga el detector.
  - El detector deja en duda los vecinos de una moto, porque en una cámara la moto se monta en la caja del puesto. El sin modelo ve el piso limpio en la otra cámara.
  - Sobre la mediana: a las 13:00, de 202 libres / 59 sin confirmar a 225 / 36; a las 10:00, de 94 / 78 a 103 / 70. En cuadros sueltos del video, los sin confirmar bajan de 54-62 a 34-40 (13:00) y de 78-94 a 70-79 (10:00).
  - Revisado a ojo (`runs/clasica/revision_juntar/revision.json`): los 32 que pasan a libre lo están. De los 24 que solo el sin modelo daba ocupados, 5 lo estaban, 13 estaban libres y 6 son dudosos: por eso no da ocupados.
- Salidas: `runs/clasica/<HHMM>/` (`estado.json`, con las lecturas del video en `video` y, con `--juntar`, `detector` y `juntos` por puesto; `pasos.jpg`, `mapas.jpg` y `juntos.jpg`), `runs/clasica/resumen.json` y las figuras del informe en `runs/clasica/ejemplos/`.

## Simulador igual al lote real (Scripts/ y pipeline/, 2026-11-11)

Las cámaras A y C del simulador son las reales 1 y 3. El lote, el piso, la pintura, los topes, la caseta, el fondo y el procesado de la cámara se midieron en el video del 2026-11-09, en los mismos puntos del video y del render ya degradado. La B no existe en el lote real: usa la óptica de la 1 y la apunta `cobertura_camaras.py`. **El dataset (`dataset/motos_yolo`) y el modelo final son de antes de estos cambios: para aprovecharlos hay que capturar un dataset nuevo, reentrenar y volver a medir los puestos.**

- Cámaras: `pipeline/modelo_camara.py` es el modelo común (`anotacion.Camara` con el centro óptico corrido y k1, k2, el de `calibrar_reales.py`): `mc.modelo(cam)`, `mc.pose_real("cam1")`. `entorno_parqueadero.py` pone los lentes de A y C donde están los reales (`camaras_reales.json`, también el roll); el poste de la 1 va aparte (`POSTE_REAL`, brazo de ~1,6 m). `capturar_dataset.py` lleva la toma al lienzo (`ModeloCamara.a_lienzo`) y `aspecto_camara` le pone el lente real.
- Plano (`layout_parqueadero.py`): 26 puestos por lado en las filas dobles, de borde a borde (364, como `puestos_reales.py`). Pintura amarilla en Doble_5, Doble_6 y Sencillo_S, blanco hueso en el lado Norte de Doble_3 y blanca en el resto.
- Caseta medida en el video (`entorno_parqueadero.CASETA`; techo con aristas vivas en `generar_caseta.py`). El árbol 8 se corrió 6 m al Este: tapaba la cámara 3 y en el video no hay ningún árbol ahí.
- Topes (`generar_parqueadero.py`): `ALTO_TOPE` 10 cm, perfil `TOPE_PERFIL` con un costado casi vertical, la arista viva `TOPE_ARISTAS` y el lomo redondeado. El tope es blanco entero (`generar_materiales.py`: `TOPE_LADOS_ESCALA` = `TOPE_EXTREMOS_ESCALA` = 1,15 y `TOPE_TINTE_SUPERIOR` 1,85): los costados oscuros del video son sombra, no concreto.
- Piso: `generar_textura_concreto.py` usa el reparto por escalas del video. `piso_lote.py` (sin editor) escribe `Scripts/datos/piso_lote.png` (`T_PisoLote`): el tono por zonas de `MI_Concreto`.
- Pintura: los colores de `PINTURA` en `generar_materiales.py`. `desgaste_lineas.py` (sin editor) escribe `Scripts/datos/desgaste_lineas.png` (`T_DesgasteLote`) para las 188 líneas y las 4 flechas que ven las cámaras:
  - R es el umbral de desgaste, G la fuerza / 2, B el (tono + 1) / 2 y A dónde se midió.
  - La fuerza sale de `--render <carpeta>\degradada_{cam}_1300.jpg`: un render degradado de las 13:00 con el lote vacío, hecho con el mapa actual. Se repite hasta que no cambia; quedó en p50 1,00.
  - Las flechas se miden contra `Scripts/datos/flechas_enteras.json` (`--flechas-enteras`, con un render de las flechas sin desgaste).
  - `--tono` corrige el color línea por línea. Está apagado: lo que sobra es ruido.
- Flechas (`generar_flechas.py`): silueta medida (`PUNTOS`) y `MI_Flecha` con el mapa. Las manchas de aceite quedan en el 22 % de los puestos (`generar_calcomanias.PROB_ACEITE`).
- Fondo:
  - `generar_fondo_real.py`: un muro con la imagen del fondo real de cada cámara, proyectada desde su lente. Solo se muestra mientras se captura esa cámara.
  - `sombras_este.py` escribe `Scripts/datos/sombras_este.json`: árboles invisibles al Este que dan la sombra de la mañana. Los pone `generar_fondo.py`.
- Clima (`clima.py`): sin curva fílmica (`CURVA_TONO` 0) y sin bloom, viñeta ni destello (`OPTICA_UNREAL`). Con cielo despejado la luz del cielo es azul (`LUZ_CIELO_AZUL`). Con lluvia se mojan también las líneas (`LINEAS_LOTE`).
- Cámara (`aspecto_camara.py`):
  - El lente de `modelo_camara`.
  - Balance automático de mundo gris que no cuenta lo saturado y claro (`CROMA_MAX`, `CROMA_MAX_LUZ`). Así la sombra azul de la mañana sí cuenta.
  - `BALANCE` por cámara y enfoque digital.
  - El color desenfocado: `CROMA_SIGMA`, 1,5 px en A y B y 2,5 px en C. La cámara 3 le quita más color a lo fino.
  - JPEG 4:4:4.
- Orden para rehacerlo: `piso_lote.py` y `desgaste_lineas.py` (sin editor) → `generar_materiales.py` → `generar_parqueadero.py` → `verificar_parqueadero.py` → `generar_flechas.py` → `generar_calcomanias.py`. Si cambian las cámaras: `generar_fondo_real.py`, y `sombras_este.py` + `generar_fondo.py`.
- Resultado con el lote vacío, en las mismas líneas y el mismo piso del video:
  - A las 13:00: la croma (R - B) / G de la pintura menos el piso queda a ±0,06 en cada cámara y pintura, el piso a ±0,02 y el cuadro en R/B 0,906 / 0,978 contra 0,916 / 0,989.
  - A las 07:00: el piso al sol da R/B 1,53 / 1,45 contra 1,65 / 1,27, y la sombra B/R 2,65 contra 1,73 / 4,95 (cada cámara real balancea distinto a esa hora). Las líneas al sol salen más frías que en el video (+0,3 de croma).
  - De noche no hay video para comparar.
- Para probar un cambio de aspecto sin capturar un dataset: una toma cruda, ya en el lienzo, pasada por `aspecto_camara.degradar`. Los bytes del JPEG se guardan tal cual: `cv2.imwrite` les pone 4:2:0 y les quita el color a las líneas finas (eso descalibró la amarilla un tiempo).

## Asistente de voz (asistente_voz/, cuarta entrega, 2026-11-26)

Cuarta y última entrega del curso: procesamiento de lenguaje natural sobre el mismo proyecto. Se pregunta por voz o escrito y responde hablando, con el plano del lote desde arriba. Debe correr en un portátil medio y sin internet (en la ciudad hay cortes de luz y de conexión): no usa Unreal, ni GPU, ni el simulador. Diseño: `docs/superpowers/specs/2026-11-26-asistente-voz-design.md`; uso e instalación: `asistente_voz/LEEME.md`.

- Entorno propio `asistente_voz/.venv` (Python 3.11) con `Instalar.bat`: vosk 0.3.45 (modelo `vosk-model-small-es-0.42` en `modelos/`), sounddevice 0.5.6, spaCy 3.8.18 + `es_core_news_sm` 3.8.0, comtypes 1.5.0 (SAPI; la voz es Helena, es-ES), Pillow 13.0.0, Tkinter. `Iniciar.bat` abre `app.py` con `pythonw`.
- Datos: `datos/puestos.json` (geometría de `layout_parqueadero`) y `datos/lecturas/{0701,1001,1301}.json` (los `estado.json` de `runs/puestos/reales/clip1..3`, rotulados 07:01, 10:01 y 13:01). Los saca `exportar_datos.py`, que es lo único que necesita el resto del proyecto.
- Entradas (`lote.ENTRADAS`, en m): la 1 en el borde Oeste (x 0), en el pasillo 4 (y 21,54 a 23,74); la 2 en el borde Este (x 26,40), de y 36,46 a 40,62 (de borde de abajo del pasillo 6 al de arriba del pasillo 7: el bloque Doble 6). Recomendar = el puesto `libre` más cercano en línea recta a la abertura; nunca uno sin confirmar (dice cuántos de esos quedan más cerca). A las 13:01 da el 157 por la 1 y el 312 por la 2.
- `lenguaje.py`: tokens, palabras de parada y lemas con spaCy; entidades antes de quitar las de parada (spaCy marca como de parada «dónde», «cuántos» y los números); conceptos por sinónimos y comienzos de palabra (los lemas de spaCy fallan en «estaciono» o «recomiéndame»); intención por puntajes (`REGLAS`, `UMBRAL` 2, desempate por el orden de `INTENCIONES`). «un/una/uno» solo son número tras `CONTEXTO_UNO`. Horas: 1-6 sin «de la mañana» son de la tarde; sin lectura a esa hora se usa la más cercana y se dice.
- `voz.py`: el reconocedor se limita a 584 palabras (`voz.vocabulario()`: las del modelo, leídas de la tabla de símbolos de `graph/Gr.fst`, que coinciden sin tildes con las de `lenguaje.palabras_conocidas`, sin variantes falsas como «lá» o «pór»). Con eso, 20 de 20 frases dichas por SAPI a un WAV salen igual que escritas; sin limitar, «hay cupo» salía «hay chupa». SAPI habla asíncrono y una respuesta corta la anterior.
- Conversación continua (casilla en la ventana): el audio entra a Vosk sin parar y el fin de frase lo marca su silencio. Mientras el asistente habla y 0,6 s después se descarta el micrófono (no se oye a sí mismo); la barra espaciadora lo calla. Lo que no llega al `UMBRAL` no se contesta, solo se muestra.
- 11 intenciones (`INTENCIONES`: puesto, recomendar, llegada, salida, clima, explicar, zona, motos, cupo, hora, ayuda) más `desconocida`.
- Pruebas: `asistente_voz\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"` desde `asistente_voz` (57 pruebas, ~11 s; `test_simulador.py` usa la ronda guardada `tests/datos/ronda_s5009.json` y un servidor de prueba; sin `modelos/` se saltan 6 de `test_voz.py`). `evaluar.py` repite la evaluación con 40 frases nuevas, escritas y dichas por SAPI, y escribe `evaluacion.json` (2026-11-30: intención correcta 36 de 40 escritas y 34 de 40 habladas; 14 transcripciones exactas). Cada pregunta real queda en `registro/preguntas.txt`.
- Modo simulador (2026-11-30, diseño en `docs/superpowers/specs/2026-11-30-asistente-simulador-design.md`): el asistente como módulo del simulador. `AbrirAsistenteSimulador.bat` abre Unreal si hace falta, `pipeline/panel_demo.py --sin-ventana` (el servidor de la demostración sin la ventana de Edge) y `app.py --simulador`.
  - `simulador.py` es un cliente del servidor (solo `urllib`, el entorno del asistente no necesita torch ni el MCP). Cada operación del panel es asíncrona: espera a que `operacion` quede vacía, reintenta si responde 409 y convierte `ronda.json` en una `lote.Lectura`.
  - En esa `Lectura`, `motos` son las seguras (ocupados más fuera de puesto) y `motos_max` suma los sin confirmar, como en las cámaras reales. La verdad del simulador va en `escena` y solo se muestra en gris (`respuestas.nota_verdad`).
  - Intenciones nuevas en `lenguaje.py`: `llegada` («ya parqueé», «llegó una moto al 120») y `salida` («se fue la moto del 120»). Van después de `puesto` y `recomendar` en el desempate. Sin simulador, responden que solo funcionan con él.
  - Llegada: el puesto es el dicho, el elegido en el plano (clic, `lote.puesto_en`) o el último recomendado (si fueron dos, pregunta cuál). Se rechaza si la verdad del simulador (`/api/estado` → `verdad`) lo da ocupado o invadido. Después: `/api/moto` poner, `/api/vista` `puesto:N`, `/api/preguntar`. Lo que dice sale de `respuestas.tras_llegada`, según cómo lo vio el modelo.
  - Una pregunta con hora («¿hay cupo a las 7 de la noche?») pone la escena a esa hora (05:30-22:30) y vuelve a mirar. Las horas ahora llevan minutos (`Consulta.minutos`, «y media», «y cuarto», «7:45»).
  - La ventana va a la derecha y encima de Unreal (casilla «Encima de Unreal»). Las cámaras se capturan con `CaptureViewport`, así que taparlas no afecta. Al cerrarla llama a `/api/terminar` (deja el editor como estaba y apaga el servidor). No se puede usar a la vez que `AbrirDemo.bat`: es el mismo servidor y el mismo puerto.
  - En este modo la ventana es más angosta: «Conversación continua» va en una segunda fila de casillas, y la conversación y «Cómo lo entendí» son más bajas, para que quepan la verdad del simulador y el botón «Preguntar».
  - Tiempos medidos el 2026-11-30: preguntas con la lectura vigente ~2 s; llegada, salida o cambio de clima 31-50 s; primera lectura ~1 min con el editor abierto (casi 6 min si además abre Unreal).

## Cuarta entrega: documentos (Entrega_4/, 2026-11-30)

- `Informe_cuarta_entrega.docx/.pdf` (41 páginas) y `Manual_de_usuario.docx/.pdf` (20 páginas), con el formato del informe de la tercera entrega (APA, tablas y figuras numeradas). Redactados en impersonal.
- `Informe_cuarta_entrega_simulador.docx/.pdf` (39 páginas, 2026-11-30): la versión final, solo con el modo simulador. No nombra el modo sin internet, dice «dispositivo» y no «portátil», y no enumera los requerimientos de la entrega. El manual de uso va dentro, en 3 páginas, y cubre los scripts de procesamiento, no Unreal.
- `parqueadero-motos-entrega4.zip` (rehecho el 2026-12-01, 133 archivos): los scripts de la tercera entrega con las versiones actuales, más `asistente_voz/` (sin `.venv`, `modelos` ni `registro`; con `Iniciar.bat`) y `AbrirAsistenteSimulador.bat`.
  - Sin ningún `.md` y sin los scripts que solo arman documentos (`generar_pdf_*`, `generar_figuras_*`, `opencv_capturar_pasos.py`).
  - Los créditos van como `docs/CREDITOS.txt`.
  - Solo en la copia empaquetada (el repositorio no cambia):
    - los comentarios que citaban a Camilo («lo que pidió Camilo», «marcados por Camilo») quedan en impersonal;
    - las rutas `.md` del código pasan a `.txt`;
    - las referencias a la especificación no nombran el archivo.
  - El puente MCP con Unreal se deja como está: es el plugin de Epic y ya iba así en la tercera entrega.
  - No llevan `CLAUDE.md`, `AGENTS.md`, `.claude/`, `.codex/`, `docs/memoria_claude/` ni `docs/superpowers/`.

## Respaldo en GitHub (2026-11-26)

Para seguir desde otro equipo, todo lo que no va en git quedó en la Release `respaldo-2026-11-26` del repositorio privado. Son 13 archivos `.tar.zst` (comprimidos con zstd) con `SHA256SUMS.txt`, y la lista está en las notas de la Release. En un clon nuevo se corre `powershell -ExecutionPolicy Bypass -File RestaurarRespaldo.ps1 [-Solo grabaciones_reales,unreal_content,recursos,runs] [-BorrarTars]`: baja a `descarga_respaldo/`, comprueba las sumas y extrae en la raíz. Usa el `tar` de Windows, que abre `.zst` en Windows 11. El respaldo anterior, `respaldo-2026-11-12` (en `.tar` sin comprimir), sigue en GitHub y se baja con `-Tag respaldo-2026-11-12`.

- Trae:
  - `grabacionesReales/` y el DXF;
  - los assets importados de Unreal (`Content/Motos/*/`, `Arboles`, `Eco`, `Personas`): sin ellos el nivel abre con mallas faltantes;
  - `Recursos/` y los zips de Sketchfab;
  - todo `dataset/` (sin `.cache`) y `runs/` (con los pesos de los maestros);
  - `weights/` y `.superpowers/`;
  - el modelo de voz y el registro del asistente (`asistente_voz/modelos`, `asistente_voz/registro`).
- No trae los entornos de Python (`pipeline/.venv` se rehace con los pasos de abajo y `asistente_voz/.venv` con `asistente_voz\Instalar.bat`), las cachés de Unreal (`Intermediate/`, `Saved/`, `DerivedDataCache/`), `runs/demo/perfil_edge` ni `.claude/settings.local.json`. En el equipo nuevo hay que volver a activar "Auto Start Server" del MCP o usar `AbrirUnreal.bat`.
- `docs/memoria_claude/` es una copia de la memoria de Claude Code de este equipo (su README dice dónde ponerla).
- Es una foto del 2026-11-26: lo que cambie después en esas carpetas no se sube solo. Para rehacer un grupo: `tar --zstd -cf <grupo>.tar.zst ...` con el `tar` de Windows, `gh release upload respaldo-2026-11-26 <archivo> --clobber`, y rehacer `SHA256SUMS.txt`.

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
