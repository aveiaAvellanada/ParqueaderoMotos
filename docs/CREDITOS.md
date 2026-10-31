# Créditos y licencias de los recursos externos

Los archivos fuente se descargan a `Recursos/` (fuera de git) con `Scripts/descargar_recursos.py`; en `Content/` solo
están las texturas ya importadas.

## Texturas

| Recurso | Autor | Fuente | Licencia | Uso en el proyecto |
|---|---|---|---|---|
| Concrete Floor Painted | Rob Tuytel | [Poly Haven](https://polyhaven.com/a/concrete_floor_painted) | CC0 | Máscara de desgaste de la pintura amarilla (`T_Desgaste_Pintura`) |
| Concrete046 | ambientCG | [ambientCG](https://ambientcg.com/view?id=Concrete046) | CC0 | Costados de los topes (`T_TopeConcreto_*`) |
| Paint006 | ambientCG | [ambientCG](https://ambientcg.com/view?id=Paint006) | CC0 | Detalle, normal y rugosidad de la pintura (`T_Pintura_*`) |
| Gravel Embedded Concrete | Charlotte Baglioni | [Poly Haven](https://polyhaven.com/a/gravel_embedded_concrete) | CC0 | Descargada y probada; no se usa (su granulado no se parece al concreto real) |

Texturas propias, sacadas de la foto del parqueadero real (`docs/referencias/`):

- `T_Concreto_*`: concreto sintetizado por `Scripts/generar_textura_concreto.py` con el color, la densidad y el tamaño
  de poros medidos en la foto.
- `T_Tope_Foto`: recorte de la foto de un tope (cara superior de los topes).

## Modelos de moto

Modelos de Sketchfab descargados por Camilo (zips en `motos_glTF/`, fuera de git). Los CC-BY 4.0 exigen
citar al autor donde se compartan las imágenes o el modelo:

| Modelo | Autor | Fuente | Licencia |
|---|---|---|---|
| Akt Tt Ds 200 repainted | e-restrepo1114 | [Sketchfab](https://sketchfab.com/3d-models/akt-tt-ds-200-repainted-c32f7b87090d4ce4b10c76e844dc86cd) | CC-BY-4.0 |
| pulsar 135 ls | e-restrepo1114 | [Sketchfab](https://sketchfab.com/3d-models/pulsar-135-ls-36d04d99171e4d59b540c25d8650dbd5) | CC-BY-4.0 |
| MOPED Derbi DS-50 Scooter | Scanamatics | [Sketchfab](https://sketchfab.com/3d-models/moped-derbi-ds-50-scooter-5e3ba0954ffc4a8f853c86cb7fdaa91b) | CC-BY-4.0 |
| Honda NXR Bros 2003 | Anderson Fogaça | [Sketchfab](https://sketchfab.com/3d-models/honda-nxr-bros-2003-2e88ff65e98e4d0c802242bdeccaf28d) | CC-BY-4.0 |
| MOTO | Gianmarco.Caruso1 | [Sketchfab](https://sketchfab.com/3d-models/moto-230929231f8e44db920c9be0bc55456c) | CC-BY-4.0 |
| Motorbike with decals and windshield | Abdo | [Sketchfab](https://sketchfab.com/3d-models/motorbike-with-decals-and-windshield-43dbf0d6087041ab9b8d1f30c0436d5c) | SKETCHFAB Standard |
| 125cc Naked Motorcycle | drydoctoregg | [Sketchfab](https://sketchfab.com/3d-models/125cc-naked-motorcycle-c8c2a4c00c464c99969b1fc7503b14d2) | CC-BY-4.0 |
| Stickers'd scooter | alban | [Sketchfab](https://sketchfab.com/3d-models/stickersd-scooter-d607e800ed5c4ec295fcb159007db6ba) | CC-BY-4.0 |
| Delivery Electric Scooter | Neakster | [Sketchfab](https://sketchfab.com/3d-models/delivery-electric-scooter-65e88714036047dfbab7ef981e670b63) | CC-BY-4.0 |
| yamaha dt 125 repainted | e-restrepo1114 | [Sketchfab](https://sketchfab.com/3d-models/yamaha-dt-125-repainted-b58452d1b65e4db4b7fb3efad59862c3) | CC-BY-4.0 |
| yamaha yzf-r3 2017 | e-restrepo1114 | [Sketchfab](https://sketchfab.com/3d-models/yamaha-yzf-r3-2017-e346487f74504cc780a4aa6b92c5ee24) | CC-BY-4.0 |

Texto de crédito sugerido por Sketchfab: *This work is based on "<título>" (<enlace>) by <autor>, licensed under CC-BY-4.0*.

"Motorbike with decals and windshield" tiene la licencia estándar de Sketchfab (no Creative Commons): se puede
usar y renderizar, pero no redistribuir el modelo. No publicar el repositorio con ese modelo en `Content/`.
