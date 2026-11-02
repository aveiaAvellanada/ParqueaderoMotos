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

## Modelos de personas

Modelos de Sketchfab descargados por Camilo (zips en `personas/`, fuera de git; se descomprimen en
`Recursos/personas/` con `Scripts/descomprimir_personas.py`). `Content/Personas/` no va en git: se regenera con
`Scripts/personas_mallas.py` + `Scripts/importar_personas.py`. Las poses con esqueleto de Nathan y Sophia son
modificaciones propias de esos modelos.

| Modelo | Autor | Fuente | Licencia |
|---|---|---|---|
| Nathan Animated 003 - Walking 3D Man | Renderpeople | [Sketchfab](https://sketchfab.com/3d-models/nathan-animated-003-walking-3d-man-143a2b1ea5eb4385ae90a73657aca3bc) | CC-BY-4.0 |
| Sophia Animated 003 - Animated 3D Woman | Renderpeople | [Sketchfab](https://sketchfab.com/3d-models/sophia-animated-003-animated-3d-woman-dc448c3be0e74f96a55fb475a13433cf) | CC-BY-4.0 |
| Mei Posed 001 - Female Walking Business Model | Renderpeople | [Sketchfab](https://sketchfab.com/3d-models/mei-posed-001-female-walking-business-model-07f308b81bc045c8917104a72ce2ffe4) | CC-BY-4.0 |
| Ryan full body scan | FletchTech | [Sketchfab](https://sketchfab.com/3d-models/ryan-full-body-scan-d0b560123d06492aa7bf9e5361642811) | CC-BY-4.0 |
| ADRIAN A | erkin.yaron | [Sketchfab](https://sketchfab.com/3d-models/adrian-a-b4ea96b507c74f349a94138d2943495c) | CC-BY-NC-SA-4.0 |
| JASON | erkin.yaron | [Sketchfab](https://sketchfab.com/3d-models/jason-3a82cf2f82eb4047891c418652560d41) | CC-BY-NC-SA-4.0 |

Adrian y Jason son CC-BY-NC-SA: sirven para este proyecto universitario, pero no para uso comercial, y lo que se
derive de ellos debe compartirse con la misma licencia. Si el dataset o el modelo se usaran fuera de lo académico,
hay que quitarlos (`ESTATICOS` en `personas_mallas.py`) y regenerar.

## Modelos de árbol

Modelos de Sketchfab descargados por Camilo (zips en `trees/`, fuera de git; se descomprimen en
`Recursos/arboles/` con `Scripts/descomprimir_arboles.py`). Tienen la licencia estándar de Sketchfab (no Creative
Commons): se pueden usar y renderizar, pero no redistribuir los modelos. Por eso `Content/Arboles/` no va en git;
se regenera con `Scripts/arboles_mallas.py` + `Scripts/importar_arboles.py`.

| Modelo | Autor | Fuente | Licencia | Árboles |
|---|---|---|---|---|
| Jabami Anime Tree v1 | JABAMI Production | [Sketchfab](https://sketchfab.com/3d-models/jabami-anime-tree-v1-1f4eef944c85475eb2be3b36be4b6e4d) | SKETCHFAB Standard | 07, 12 |
| Jabami Anime Tree v2 | JABAMI Production | [Sketchfab](https://sketchfab.com/3d-models/jabami-anime-tree-v2-2b04272463c2451690964946210418ef) | SKETCHFAB Standard | 01, 03 |
| Jabami Anime Tree v3 | JABAMI Production | [Sketchfab](https://sketchfab.com/3d-models/jabami-anime-tree-v3-02e0690cb6104098b47bfbbde5c6dd8a) | SKETCHFAB Standard | 02, 04 |
| Jabami Anime Tree v4 | JABAMI Production | [Sketchfab](https://sketchfab.com/3d-models/jabami-anime-tree-v4-ebc528b9103e46358b83d576e5023064) | SKETCHFAB Standard | 05, 08, 09, 10 |
| Jabami Anime Tree v5 | JABAMI Production | [Sketchfab](https://sketchfab.com/3d-models/jabami-anime-tree-v5-c4254f4b7d9a48a6bde87e36a836a6c6) | SKETCHFAB Standard | 06, 11 |

## Vegetación y piso de la franja alrededor del lote

Descargados por Camilo (zips en `eco/`, fuera de git; `Scripts/descomprimir_eco.py` los deja en `Recursos/eco/`).
Los de licencia estándar de Sketchfab se pueden usar y renderizar, no redistribuir: `Content/Eco/` no va en git.
El paquete tropical es CC-BY 4.0: hay que citar al autor donde se compartan las imágenes.

| Modelo | Autor | Fuente | Licencia | Plantas |
|---|---|---|---|---|
| CoNen ( Cattail ) Low Poly | huynhvanthanhhai | [Sketchfab](https://sketchfab.com/3d-models/conen-cattail-low-poly-5445c5347ca24282b8e5b6b13940d7d8) | SKETCHFAB Standard | Juncos |
| Green Bush | assetfactory | [Sketchfab](https://sketchfab.com/3d-models/green-bush-17222d8d3374471cb384281d45c12eda) | SKETCHFAB Standard | Arbusto_Verde |
| Jabami Anime Bush v1 | JABAMI Production | [Sketchfab](https://sketchfab.com/3d-models/jabami-anime-bush-v1-b0847ca35fd947919bc537cef88ff991) | SKETCHFAB Standard | Arbusto_1, Arbusto_2, Arbusto_3, Arbusto_4 |
| Simple Tree | MaxLeburo | [Sketchfab](https://sketchfab.com/3d-models/simple-tree-a3f4e00ecc384140a452abe91021aa0f) | SKETCHFAB Standard | Arbolito |
| Tropical Plants Pack M02P | MozzarellaARC | [Sketchfab](https://sketchfab.com/3d-models/tropical-plants-pack-m02p-2f093afb792742438f0f7ba7eaab90f0) | CC-BY-4.0 | Palma_1, Palma_2, Palma_3, Banano_1, Banano_2, Helecho_1, Helecho_2, Helecho_3, Helecho_4, Helecho_5, Helecho_6, Monstera_1, Monstera_2, Monstera_3, Monstera_4 |
| Forest Ground 01 (`forrest_ground_01`) | Poly Haven | [Poly Haven](https://polyhaven.com/a/forrest_ground_01) | CC0 | piso (`T_PisoBosque_*`, a 2K) |

## Caseta

Texturas de las caras Norte y Oeste (`T_Caseta_Norte`, `T_Caseta_Oeste`): foto de la caseta real tomada por
Camilo (`docs/referencias/caseta_foto.webp`), rectificada por `Scripts/generar_caseta.py`. El mural del tigrillo y
los grafitis son de sus autores (sin firma legible); salen en las imágenes como parte del lugar real.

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
