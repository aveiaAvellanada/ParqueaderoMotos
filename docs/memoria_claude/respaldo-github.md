---
name: respaldo-github
description: Release respaldo-2026-11-12 en GitHub con todo lo que no va en git (~8 GB en .tar) y RestaurarRespaldo.ps1 para otro equipo; pedido el 2026-11-12 para seguir desde otra PC
metadata:
  node_type: memory
  type: reference
  originSessionId: ce68f9e0-e15a-4155-8841-0eaca7f3f5e4
  modified: 2026-11-12T22:36:45.296Z
---

El 2026-11-12 Camilo pidió subir "con todo, incluso imágenes", porque iba a seguir desde otra PC, y pasar la sesión a la nube.

Lo que no va en git quedó en la Release `respaldo-2026-11-12` de `aveiaAvellanada/ParqueaderoMotos`, en archivos `.tar` con `SHA256SUMS.txt`. Ahí están:
- `grabacionesReales/` y el DXF;
- los assets importados de Unreal;
- `Recursos/` y los zips de Sketchfab;
- todo `dataset/` y `runs/`.

En un clon nuevo, `RestaurarRespaldo.ps1` (en la raíz) los baja, comprueba las sumas y los extrae. No se subieron:
- `pipeline/.venv` (versiones en `pipeline/requirements_congelado.txt`);
- las cachés de Unreal;
- el perfil de Edge de la demo.

`docs/memoria_claude/` es una copia de esta memoria.

**How to apply:** es una foto del 2026-11-12. Si cambian `dataset/`, `runs/` o los assets, la Release no se actualiza sola: rearmar el `.tar` afectado y subirlo con `gh release upload respaldo-2026-11-12 <tar> --clobber`, y rehacer `SHA256SUMS.txt`. Los videos y el DXF siguen fuera de git y del `.gitignore`; solo están en la Release. Ver [[sin-fotos-reales]] y [[dataset-primera-tanda]].
