# Preparar el asistente de voz del parqueadero en este PC

Instrucciones para Claude Code. Hay que dejar funcionando **solo el asistente de voz** (`asistente_voz/`) del proyecto
ParqueaderoMotos en este PC, que es el portátil de la sustentación. Es la cuarta entrega del curso (procesamiento de
lenguaje natural): se le pregunta al parqueadero por voz o por escrito y responde hablando, con el plano del lote.

Debe funcionar **sin internet** el día de la clase, porque en la ciudad hay cortes de luz y de conexión. Internet solo
se usa ahora, para instalar.

## Reglas

- Responde en español y explica cada paso en pocas palabras.
- **No hace falta nada más del proyecto:** ni Unreal, ni GPU, ni `pipeline/`, ni el dataset, ni la Release de
  respaldo completa. No instales nada de eso.
- Si al abrir el repo aparece el servidor MCP `unreal-mcp` (viene en `.mcp.json`), ignóralo: aquí no se usa. El
  `CLAUDE.md` de la raíz describe todo el proyecto; para esta tarea solo importa su sección «Asistente de voz».
- Puedes instalar con winget lo de la lista del paso 1, que ya está autorizado. Pregunta antes de instalar cualquier
  otra cosa.
- No borres nada fuera de la carpeta del proyecto.
- No hagas commit ni push: esto es solo instalar y probar.
- El inicio de sesión en GitHub lo hace el usuario. Tú no escribas contraseñas ni códigos.

## Datos

- Repositorio (privado): `https://github.com/aveiaAvellanada/ParqueaderoMotos`, rama **`fase-8-demo`**. El código del
  asistente todavía no está en `main`.
- Carpeta de destino, `$RAIZ`:
  - Si ya existe `"$([Environment]::GetFolderPath('MyDocuments'))\ParqueaderoMotos"` con el repo clonado, usa esa.
  - Si no, usa `$env:USERPROFILE\ParqueaderoMotos`, que queda fuera de Documentos para que OneDrive no sincronice el
    entorno de Python.
- Lo que se instala: Python 3.11 y, en `asistente_voz/.venv`, vosk 0.3.45, sounddevice 0.5.6, spaCy 3.8.18 con
  `es_core_news_sm`, comtypes 1.5.0 y Pillow 13.0.0. También el modelo de voz `vosk-model-small-es-0.42` (~40 MB, en
  `asistente_voz/modelos/`). En total ocupa unos 450 MB.

## Pasos

### 1. Revisar e instalar lo que falte

Comprueba qué hay con `winver` (o `[Environment]::OSVersion`), `py -3.11 --version`, `git --version` y
`gh --version`. Instala solo lo que falte:

```powershell
winget install --id Python.Python.3.11 --exact --accept-source-agreements --accept-package-agreements
winget install --id Git.Git --exact --accept-source-agreements --accept-package-agreements
winget install --id GitHub.cli --exact --accept-source-agreements --accept-package-agreements
```

Después de instalar hay que abrir una terminal nueva para que los comandos aparezcan en el PATH. Si la tuya no los ve,
llámalos por su ruta (`C:\Program Files\GitHub CLI\gh.exe`, `C:\Program Files\Git\cmd\git.exe`) o pide al usuario que
reinicie Claude Code.

### 2. Iniciar sesión en GitHub (lo hace el usuario)

Si `gh auth status` dice que no hay sesión, pídele al usuario que abra una terminal y corra lo siguiente, con la
cuenta que tiene acceso al repositorio:

```powershell
gh auth login --web --git-protocol https
gh auth setup-git
```

Espera a que te diga que terminó y comprueba con `gh auth status`.

### 3. Bajar solo `asistente_voz`

Si `$RAIZ` ya es un clon del repo, no vuelvas a clonar. Primero mira `git status`: si hay cambios sin commit,
pregunta qué hacer. Luego:

```powershell
git -C $RAIZ fetch origin
git -C $RAIZ checkout fase-8-demo
git -C $RAIZ pull --ff-only
```

Si no existe, haz un clon parcial. Se probó: tarda unos segundos y pesa unos 35 MB, solo `asistente_voz/` y los
archivos sueltos de la raíz.

```powershell
Set-Location $env:USERPROFILE
gh repo clone aveiaAvellanada/ParqueaderoMotos ParqueaderoMotos -- --filter=blob:none --no-checkout --branch fase-8-demo
Set-Location ParqueaderoMotos
git sparse-checkout set --cone asistente_voz
git checkout fase-8-demo
```

Deben quedar `asistente_voz\app.py`, `asistente_voz\Instalar.bat` y `asistente_voz\datos\lecturas\1301.json`.

### 4. Instalar el asistente

Corre `Instalar.bat` desde su carpeta. Usa `.\` y `< nul`: el `.\` hace falta porque `cmd` no busca programas en la
carpeta actual cuando lo lanza Claude Code, y el `< nul` evita que se quede esperando en el `pause` del final.

```powershell
Set-Location "$RAIZ\asistente_voz"
cmd /c ".\Instalar.bat < nul"
```

Tarda unos minutos y debe terminar con «Listo. Para abrir el asistente usa Iniciar.bat» y código de salida 0.

Si falla la descarga del modelo de voz (el sitio alphacephei.com caído, por ejemplo), sácalo del respaldo de
GitHub. Necesita el `tar` de Windows 11:

```powershell
gh release download respaldo-2026-11-26 --repo aveiaAvellanada/ParqueaderoMotos --pattern asistente_voz.tar.zst --dir "$RAIZ\descarga"
& "$env:SystemRoot\System32\tar.exe" -xf "$RAIZ\descarga\asistente_voz.tar.zst" -C $RAIZ
```

Después vuelve a correr `Instalar.bat`.

### 5. Probar sin hablar

Desde `$RAIZ\asistente_voz`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py"
```

Debe decir `Ran 26 tests` y `OK`.

### 6. Revisar la voz y el micrófono

Comprueba que haya voz en español:

```powershell
.\.venv\Scripts\python.exe -c "import voz; v = voz.Voz(); print(v.nombre, '| en español:', v.en_espanol); v.hablar('Hola, soy el asistente del parqueadero'); import time; time.sleep(4)"
```

- Debe decir `en español: True` y sonar la frase.
- Si dice `False`, falta una voz de escritorio en español. Pídele al usuario que la instale antes de la clase (necesita
  internet), en Configuración → Hora e idioma → Idioma y región → Español → Opciones de idioma → Voz, o en
  Configuración → Hora e idioma → Voz → Agregar voces.
- Luego repite la comprobación.

Ahora el micrófono. Avísale al usuario que, cuando aparezca «Habla…», diga «hay cupo»:

```powershell
.\.venv\Scripts\python.exe -c "import time, voz; o = voz.Oyente(); o.empezar(); print('Habla...'); time.sleep(4); print('Entendí:', repr(o.terminar()))"
```

- Debe imprimir algo como `'hay cupo'`.
- Si sale «No encuentro un micrófono», revisa que esté conectado. Revisa también Configuración → Privacidad y
  seguridad → Micrófono: «Acceso al micrófono» y «Permitir que las aplicaciones de escritorio accedan al micrófono»
  deben estar activados.
- Si sale texto vacío, prueba otra vez, más cerca del micrófono.

### 7. Abrir la ventana y probarla con el usuario

```powershell
Start-Process "$RAIZ\asistente_voz\Iniciar.bat"
```

Se abre maximizada. Para hablar, se mantiene presionado «Mantén para hablar» (o la barra espaciadora). Pídele al
usuario que pruebe estas preguntas y que te diga si la respuesta coincide. La lectura inicial es la de las 13:01.

| Pregunta | Debe responder |
|---|---|
| «¿hay cupo?» | 200 puestos libres, 18 ocupados y 60 sin confirmar, de los 278 que ven las cámaras |
| «¿dónde parqueo si entro por la entrada 2?» | El puesto 312, en la fila doble 6, lado norte, justo al lado de la entrada |
| «¿dónde dejo la moto?» | Los dos puestos: el 157 por la entrada 1 y el 312 por la entrada 2 |
| «¿cómo está el puesto 120?» | Que no lo pudo confirmar (a las 13:01) |
| «¿cómo estaba a las diez?» | Cambia a 10:01: 95 libres, 102 ocupados, 81 sin confirmar, 104 motos |
| «¿y a las ocho?» | Que no hay lectura a las 8 y usa la de las 7: 255 libres |
| «¿qué te puedo preguntar?» | La ayuda |

Por último, pídele que apague el wifi, cierre y vuelva a abrir el asistente, y pruebe una pregunta. Debe funcionar
igual.

### 8. Opcional: acceso directo en el escritorio

Pregúntale al usuario si lo quiere:

```powershell
$a = (New-Object -ComObject WScript.Shell).CreateShortcut("$([Environment]::GetFolderPath('Desktop'))\Asistente del parqueadero.lnk")
$a.TargetPath = "$RAIZ\asistente_voz\Iniciar.bat"
$a.WorkingDirectory = "$RAIZ\asistente_voz"
$a.Save()
```

## Si algo falla

- **`py -3.11` no existe** después de instalar: abre una terminal nueva. El instalador de winget pone el lanzador `py`.
- **Falla `pip install`**: tiene que ser Python 3.11 de 64 bits (spaCy y vosk no tienen paquetes para otras versiones
  aquí). Mira el error completo antes de cambiar versiones, y no cambies las de `requirements.txt` sin preguntar.
- **La ventana abre pero no suena**: revisa el volumen y que esté marcado «Leer respuestas en voz alta».
- **Errores dentro de la ventana**: quedan en `asistente_voz\registro\errores.txt`.
- Uso, archivos y funcionamiento por dentro: `asistente_voz\LEEME.md`.

Al terminar, dile al usuario qué quedó instalado, dónde, qué pruebas pasaron y si falta algo: la voz en español, el
micrófono o el acceso directo.
