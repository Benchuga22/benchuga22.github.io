# benchuga22.github.io

Mi página personal: https://benchuga22.github.io

La página principal es un único `index.html` estático, en español e inglés, sin dependencias ni paso de build.

- El gráfico del dólar lee los CSV de [bandas-cambiarias-app](https://github.com/Benchuga22/bandas-cambiarias-app), que se actualizan solos. Si no cargan, usa la copia incluida en la página.
- Las barras del EMAE están en la constante `emae` y se actualizan a mano con cada dato nuevo de [emae_por_sector](https://github.com/Benchuga22/emae_por_sector).
- Las barras de precios leen los CSV de `inflacion-personal/data/`, que se actualizan solos. Si no cargan, usa los valores de la constante `ipc`.
- Las secciones y los proyectos son `<details>`: se abren con un clic o con un enlace directo, por ejemplo `/#cv` o `/#inflacion`.
- `cv/`: el CV en PDF, en español e inglés, sin teléfono.

## Inflación personal

[inflacion-personal/](inflacion-personal/) es una calculadora aparte: https://benchuga22.github.io/inflacion-personal/

- `index.html`: la página. El cálculo se hace en el navegador.
- `scripts/actualizar_datos.py`: baja el IPC del INDEC y el dólar mayorista del BCRA a `data/`. Lo corre `.github/workflows/actualizar_inflacion.yml` del 9 al 20 de cada mes.
- `data/ponderadores.csv`: pesos oficiales por región (`ponderadores_ipc.xls` del INDEC). Es fijo: si el INDEC cambia la canasta, el script corta con un error y hay que actualizarlo a mano.
