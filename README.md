# Mapa electoral de Bogotá · Congreso 2022

Mapa interactivo con los resultados de las elecciones al Senado y a la Cámara de Representantes del 13 de marzo de 2022 en Bogotá D.C., por localidad, por UPZ y por puesto de votación.

## Archivos

| Archivo | Qué es |
|---|---|
| `index.html` | La página (Leaflet, sin instalar nada) |
| `datos.json` | Votos por localidad, partido, candidato y puesto de votación (con coordenadas) |
| `upz.geojson` | Límites de las 116 UPZ/UPR, simplificados para la web |
| `localidades.geojson` | Las 20 localidades, construidas uniendo las UPZ |
| `scripts/unir_puestos.py` | Ubica cada puesto de 2022 en la capa de puestos (GeoPackage) |
| `scripts/datos.py` | Genera `datos.json` a partir del Excel de la Registraduría |
| `scripts/upz.py` | Prepara las UPZ, genera las localidades y asigna cada puesto a su UPZ |

## Cómo se calculan las cifras

- **Senado**: solo circunscripción nacional. **Cámara**: solo circunscripción de Bogotá (no se incluyen las circunscripciones especiales indígena y afrodescendiente).
- Los porcentajes son sobre votos válidos (votos por partidos + voto en blanco).
- El código de zona (`COD_ZZ`) de la Registraduría es el número de la localidad (1 a 20). Las zonas 90 (Puesto Censo, Corferias) y 98 (cárceles) no tienen localidad: se suman al total de la ciudad y aparecen como puntos, pero no dentro de ninguna localidad.

## Puestos de votación

La base de la Registraduría trae el nombre del puesto pero no su código, así que cada puesto se ubica buscando su nombre en la capa de puestos (GeoPackage) dentro de la misma localidad. Las reglas son: los números y las letras de sede deben coincidir, y cada punto se asigna a un solo puesto.

- Se ubicaron 818 de 901 puestos, que suman el 90 % de los votos válidos.
- No se pudieron ubicar unos 80 puestos de 2022, sobre todo puestos en vía pública con nombre de barrio (Roma, Timiza, Patio Bonito, Las Margaritas…) que en la capa más reciente ya no existen o se trasladaron. Sus votos sí cuentan en los totales de la localidad y de la ciudad.
- Los puestos unidos por un nombre parecido, no idéntico, aparecen como "ubicación aproximada".

## UPZ

- El archivo de UPZ de origen traía cada polígono repetido tres veces y códigos de localidad equivocados (por ejemplo, Chapinero aparecía en Barrios Unidos). Se eliminaron los duplicados y la localidad de cada UPZ se tomó de los puestos de votación que tiene adentro.
- Los resultados por UPZ suman los puestos ubicados dentro de cada UPZ (816 de los 818 puestos del mapa). Los candidatos solo se muestran por localidad.
- Los cerros orientales rurales no están en el archivo de UPZ, por eso no aparecen en el mapa.

## Actualizar los datos

```bash
pip install pandas openpyxl
pip install rapidfuzz
python scripts/unir_puestos.py archivo_registraduria.xlsx puesto_de_votacion.gpkg union.csv
python scripts/datos.py archivo_registraduria.xlsx datos.json union.csv
pip install shapely
python scripts/upz.py UPZ_Bogota.json datos.json .
```

## Fuentes

- Resultados: Registraduría Nacional del Estado Civil, escrutinio Congreso 2022.
- Límites: capa de UPZ de Bogotá (archivo `saludupz`); localidades derivadas de ella.
- Ubicación de puestos: capa de puestos de votación (GeoPackage).
- Mapa base: © Esri.
