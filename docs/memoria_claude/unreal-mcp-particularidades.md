---
name: unreal-mcp-particularidades
description: "Particularidades del MCP de Unreal en ParqueaderoMotos (find_actors, editor en español, reconexión, cliente HTTP directo)"
metadata:
  node_type: memory
  type: reference
  originSessionId: ce68f9e0-e15a-4155-8841-0eaca7f3f5e4
  modified: 2026-11-01T22:56:59.395Z
---

Comprobado el 2026-10-29 con UE 5.8.4:

- `SceneTools.find_actors` exige `name`, `tag` y `collision_channels` aunque se quieran vacíos: `{"name":"","tag":"","collision_channels":[]}`. Con `{}` devuelve isError.
- El editor está en español: las descripciones de toolsets y esquemas vienen localizadas (pueden verse con caracteres rotos en la consola de PowerShell; usar `PYTHONIOENCODING=utf-8`).
- Si Claude Code arrancó con el editor cerrado, `unreal-mcp` queda "failed" y la herramienta de reconexión de la app no lo reconecta (es un servidor de proyecto): el usuario debe usar `/mcp`. Mientras tanto se puede hablar por HTTP directo a `http://127.0.0.1:8000/mcp` (initialize → notifications/initialized → tools/call con cabecera `Mcp-Session-Id`).
- La configuración del servidor se lee en vivo con `ObjectTools.get_properties` sobre `/Script/ModelContextProtocolEngine.Default__ModelContextProtocolSettings`.
- No hay herramienta "Guardar nivel como". Para crear un mapa: `AssetTools.duplicate` de una plantilla de `/Engine/Maps/Templates/` a `/Game/...`, luego `save_assets` y `SceneTools.load_level`. `load_level` con el nivel temporal sucio volvió sin error (2026-10-30). No está confirmado si el editor mostró un diálogo de guardar: avisar al usuario antes, por si aparece.
- Los ajustes del proyecto se cambian con `ConfigSettingsToolset.SetSectionProperties` (contenedor "Project", categoría "Project", sección "Maps" para los mapas): escribe en `Config/Default*.ini` y mantiene el editor sincronizado.
- Si el editor se abre desde el Launcher sin elegir proyecto, se queda en el selector (Project Browser, ventana "Unreal Engine 5.8") y no hay servidor MCP.
- Tras un cierre anormal, el editor abre con el cuadro modal "Restaurar paquetes": el puerto 8000 ya escucha pero las llamadas se quedan colgadas hasta que el usuario lo cierra. Se distingue por el título de la ventana en `Get-Process UnrealEditor`; lo que ofrece está en `Saved/Autosaves/PackageRestoreData.json` (UTF-16).
- Las refs de ventana del SlateInspector (`w1`, `w2`...) cambian de una sesión del editor a otra: buscar la ventana por su título (`visor._ventana`), no fijar `w1`.
- El modo automático de Claude Code bloquea activar la ejecución remota de Python del editor (`bRemoteExecution`, "Create RCE Surface"). No hay forma de ejecutar Python del editor por MCP: `ProgrammaticToolset.execute_tool_script` solo encadena herramientas (módulos json/math/re/...). Para lotes grandes se usa ese sandbox desde `Scripts/unreal_mcp.py`.
- ISM: `ActorTools.add_component` con `/Script/Engine.InstancedStaticMeshComponent`, luego `set_properties` de `PerInstanceSMData` (matrices `xPlane..wPlane`) DOS veces (la primera dimensiona el array y deja identidades) y guardar + `load_level` para que se redibuje.
- `ActorTools.remove_component` falla con el `BillboardComponent` de un Actor creado por `add_to_scene_from_class`; se oculta con `bVisible: false`.
- `EditorAppToolset.CaptureViewport` exige `annotations` completo y devuelve ~2 MB de base64 en texto: capturar siempre desde un script que guarde el PNG (nunca con la herramienta nativa en el contexto). Usa el tamaño actual del visor del editor (cambia si el usuario redimensiona) y FOV horizontal 90.
- `SceneTools.merge_actors` antepone "SM_" al nombre del asset de `output_path` (pasar la ruta sin ese prefijo). El pivote del mesh resultante queda en el primer actor.
- Mover un actor con una sola llamada: `ObjectTools.set_properties` sobre su componente raíz con `RelativeLocation`/`RelativeRotation` (más `bVisible`, `OverrideMaterials`); actualiza la transformación y los bounds al instante.
- Con el editor minimizado, Unreal reduce su actividad y los lotes por MCP van mucho más lentos (minutos en vez de segundos); no está colgado.
- Importación por MCP: `TextureTools.import_file` (imágenes; los PNG entran como `TC_EditorIcon` sin mipmaps: fijar `CompressionSettings`/`MipGenSettings`) y `StaticMeshTools.import_file` (solo FBX/OBJ, no glTF; no sobrescribe: borrar antes). El importador de OBJ no pasa Y-arriba a Z-arriba: solo invierte Y; hay que escribir el OBJ ya en Z arriba (ver `Scripts/gltf_a_obj.py`). Sin `.mtl` junta todo en un slot.
- `ComponentMask` trae R y G activados por defecto: fijar siempre los cuatro canales al crearlo por `set_properties`.
- Con `python -I`, `PYTHONIOENCODING` se ignora: usar `-X utf8` para imprimir acentos/emojis.
- Nubes volumétricas: cambiar parámetros del MI de nubes no se ve hasta reasignar el material del VolumetricCloudComponent (poner otro y volver a poner el MI).
- Niagara por MCP: referencias `{system, emitterName, scriptName, moduleName, rendererIndex, inputNameStack}`; valores `{"struct": {"refPath": "/Script/Niagara.NiagaraFloat"}, "value": {"value": x}}`; enlazar a variable con `NiagaraExt_StackInputData_Linked` (`linkedVariable: {name: "User.X", type}`); `Component.SetVariable` usa `{name: "X" (sin "User."), type, value}`. `GetStackIssues` falla mientras compila: reintentar.
- SlateInspectorToolset sirve para lo que el MCP no expone (FOV, porcentaje de pantalla, menú Mostrar del visor): `Observe("")`, `Snapshot`, `Click(ref)`, `Hover`, `PressKey`, `Type(ref, text, submit)`. Los menús emergentes son otra "window" en el Snapshot de ref ""; `Windows(list)` siempre trae una ventana oculta de más. En un campo numérico: clic (entra en edición), Ctrl+A, Type con submit y luego clic en la etiqueta (Escape revierte el valor). Ver `pipeline/visor.py`.
- Variables `ShowFlag.*` por la consola del editor (campo "Cmd", con SlateInspector `Click` + `Type` submit) afectan también a los visores del editor: `ShowFlag.Editor 0` + `ShowFlag.Game 1` emulan la vista de juego sin darle foco al visor; 2 = sin forzar. `SearchCVars` no ve esos cambios: confirmar en `Saved/Logs/ParqueaderoMotos.log` (`ShowFlag.X = "v"`). La vista de juego (G) no se conserva al reiniciar el editor.
- Ventanas flotantes del editor (Explorador de contenido, Registro de mensajes) encima del visor bloquean los clics del SlateInspector sobre la barra del visor (los clics se resuelven por posición en pantalla).
- `ShowFlag.Editor 0` no quita la cuadrícula del piso: también `ShowFlag.Grid 0`.
- La ventana flotante "Registro de mensajes" se abre sola tras importar mallas (avisos de FBX/OBJ) y tapa la barra del visor: cerrarla con SlateInspector `Windows(action="close", index=N)` (el resultado de `Windows(list)` es un string JSON).
- SpotLight por MCP: `add_to_scene_from_class /Script/Engine.SpotLight`; en su LightComponent fijar primero `IntensityUnits: "Lumens"` (y `Mobility`) y en otra llamada `Intensity`, `Temperature`, conos, etc.
- `set_properties` de colisión en un StaticMeshComponent: `{"BodyInstance": {"collisionProfileName": "NoCollision", "collisionEnabled": "NoCollision"}}` (no sueltos).
- Algunos glTF de Sketchfab usan `KHR_materials_pbrSpecularGlossiness` (textura en `diffuseTexture`); `gltf_a_obj.describir_materiales` ya lo lee.
- Un material de postproceso "Replacing the Tonemapper" sale mezclado en los bordes por el antialiasing temporal (TSR), aun al 100 % de pantalla: para máscaras exactas apagar Antialiasing en el menú Mostrar del visor.
- Con "Usar menos CPU en segundo plano" activo y el editor sin foco, el visor deja de estar en tiempo real (la exposición y Niagara no avanzan): se desactiva con ConfigSettings Editor/General/EditorPerformanceSettings `bThrottleCPUWhenNotForeground`.
- `EditorAppToolset.CaptureViewport` devuelve PNG al tamaño físico del visor y `cameraFOV`; `SearchCVars` solo lee variables de consola (no hay herramienta para fijarlas).
- El filtro de seguridad del PowerShell de Claude Code a veces confunde código o mensajes de commit en línea con `Remove-Item` (por `*`, rutas con `/`): usar archivos (`git commit -F`, scripts .py).
