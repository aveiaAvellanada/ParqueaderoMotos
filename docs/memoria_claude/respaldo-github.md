---
name: respaldo-github
description: "Release respaldo-2026-11-26 en GitHub (antes respaldo-2026-11-12) con todo lo que no va en git en .tar.zst, y RestaurarRespaldo.ps1 para otro equipo"
metadata:
  node_type: memory
  type: reference
  originSessionId: e8c8d741-9acb-4479-baaf-07f63b3610f4
  modified: 2026-11-27T02:28:44.590Z
---

**Respaldos pedidos por Camilo**
- 2026-11-12: lo pidió "con todo, incluso imágenes", porque iba a seguir desde otra PC.
- 2026-11-26: lo pidió de nuevo ("comprime este proyecto y súbelo completo a un repo"). Eligió el mismo repo privado, que fuera todo menos los entornos y las cachés, y que solo lo vea el equipo, así que se dejan `CLAUDE.md` y la memoria.

**Qué hay en GitHub**
- En `aveiaAvellanada/ParqueaderoMotos`, que es privado.
- El código va en la rama `fase-8-demo`.
- Lo que no va en git está en la Release `respaldo-2026-11-26`: 13 archivos `.tar.zst` con `SHA256SUMS.txt`.
- La Release vieja, `respaldo-2026-11-12`, está en `.tar` sin comprimir. `RestaurarRespaldo.ps1 -Tag respaldo-2026-11-12` la sigue bajando.

**Qué trae la Release `respaldo-2026-11-26`**
- `grabacionesReales/` y el DXF.
- Los assets importados de Unreal.
- `Recursos/` y los zips de Sketchfab.
- Todo `dataset/` y `runs/`.
- `weights/` y `.superpowers/`.
- El modelo de voz y el registro de `asistente_voz/`.

**Qué no trae**
- Los `.venv`.
- Las cachés de Unreal.
- El perfil de Edge de la demo.
- `.claude/settings.local.json`.

`docs/memoria_claude/` es una copia de esta memoria.

**How to apply:** cada Release es una foto de ese día. Si cambian `dataset/`, `runs/` o los assets:
1. Rearmar el archivo del grupo afectado con el `tar` de Windows y `--zstd`.
2. Subirlo con `gh release upload respaldo-2026-11-26 <archivo> --clobber`.
3. Rehacer `SHA256SUMS.txt`.

Los videos y el DXF siguen fuera de git y del `.gitignore`: solo están en las Releases. Ver [[sin-fotos-reales]], [[dataset-primera-tanda]] y [[cuarta-entrega-asistente-voz]].
