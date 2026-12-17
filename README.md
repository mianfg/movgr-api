# MovGR

API para información de movilidad urbana de Granada (bus y metro)

## Instalación

Para instalar las dependencias, ejecutar:

```
poetry install
```

Puedes probar la API localmente con:

```
poetry run local
```

## Ejecución

Esta API se aloja en guava (k3s, namespace `public`) y se puede acceder a ella a través de <https://movgr.apis.mianfg.me/>. Cada push a `main` ejecuta el workflow `k3s`, que construye la imagen en GHCR y actualiza el repo `guava`; ArgoCD la despliega.

## Monitorización

Endpoints pensados para un monitor HTTP (p. ej. Phare). Devuelven 200 si todo va bien y 503 si no:

- `GET /health/bus`: contrasta nuestro parser con el HTML de Rober (filas que ve Rober y no extraemos, cambio de estructura, Rober caído, GTFS caducado). Una parada sin llegadas no es un fallo.
- `GET /health/metro`: la tabla de la web del metro debe tener 5 celdas por parada; si no, las filas se desalinearían. El GTFS caducado del metro solo avisa (`gtfs_warning`).
- `GET /health/ctagr`: la API del CTAN debe responder y mantener los campos que usamos. El GPS en vivo es solo informativo.
- `GET /health`: los tres a la vez, con la lista `failing`.

## GTFS

Los datos de `src/data/gtfs/bus` vienen de <http://movilidadgranada.org/gtfs/gtfs.zip>. Al renovarlos, conservar `routes.txt` (nombres legibles editados a mano) y normalizar los nombres de paradas nuevas que vengan en mayúsculas.

## Documentación

Puedes acceder a la documentación de la API [aquí](https://movgr.apis.mianfg.me/docs).

## Status

Puedes ver el estado de la API en <https://status.mianfg.me/>.
