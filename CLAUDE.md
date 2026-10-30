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
| `.mcp.json` | Conexión de Claude Code al MCP de Unreal (`unreal-mcp`) | sí |
| `.claude/settings.json` | Activa el plugin `unreal-engine-skills-for-claude-code@claude-plugins-official` | sí |
| `pipeline/` | Scripts de Python (captura, conversión a formato YOLO, entrenamiento) | sí |
| `pipeline/.venv/` | Entorno virtual de Python 3.11 | no |
| `dataset/` | Dataset sintético generado | no (solo `.gitkeep`) |
| `fotos_reales/` | Fotos reales para validar | no (solo `.gitkeep`) |

Nada de datos ni del pipeline va dentro de `Content/`.

## Unreal Engine

- Motor: `C:\Program Files\Epic Games\UE_5.8` (5.8.4, instalado desde el launcher).
- Plugins del proyecto: `ModelContextProtocol` (Unreal MCP, experimental) y `AllToolsets` (agrupa todos los toolsets que expone el MCP), más `ModelingToolsEditorMode` de la plantilla.
- Proyecto solo Blueprint: no necesita Visual Studio. Si en algún momento se añade C++, hará falta VS 2022 con el workload de C++.

## Conexión MCP

- Abre siempre el editor con `AbrirUnreal.bat`, que pasa el flag `-ModelContextProtocolStartServer`. Si lo abres desde el launcher, el servidor **no** arranca; en ese caso escribe en la consola del editor `ModelContextProtocol.StartServer`.
- Servidor: `http://127.0.0.1:8000/mcp`. Para usar otro puerto, añade `-ModelContextProtocolPort=N` y actualiza `.mcp.json`.
- Comprobación: en `Saved/Logs/ParqueaderoMotos.log` debe aparecer `LogModelContextProtocol: Starting MCP server on port 8000`.
- El editor debe estar abierto **antes** de iniciar Claude Code en esta carpeta; si no, `unreal-mcp` aparece desconectado en `/mcp` (reconecta desde ahí).
- Aviso del propio plugin: lo que se envía al LLM por este canal es "Licensed Technology" según la EULA de UE (sección 6(e)).
- No ejecutes `ModelContextProtocol.GenerateClientConfig`: reescribe `.mcp.json`.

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
