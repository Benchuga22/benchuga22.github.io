# benchuga22.github.io

Mi página personal: https://benchuga22.github.io

La página principal es un único `index.html` estático, en español e inglés, sin dependencias ni paso de build.

- El gráfico del dólar lee los CSV de [bandas-cambiarias-app](https://github.com/Benchuga22/bandas-cambiarias-app), que se actualizan solos. Si no cargan, usa la copia incluida en la página.
- Las barras del EMAE están en la constante `emae` y se actualizan a mano con cada dato nuevo de [emae_por_sector](https://github.com/Benchuga22/emae_por_sector).
- Las barras de precios leen los CSV de `inflacion-personal/data/`, que se actualizan solos. Si no cargan, usa los valores de la constante `ipc`.
- Las barras de la reelección leen `reeleccion/data/diario.csv` y usan los escenarios iniciales de esa página. Si se cambian allá, hay que cambiarlos también en `index.html`.
- Las secciones y los proyectos se abren desde los menús o con un enlace directo, por ejemplo `/#cv` o `/#inflacion`.
- `golf/`: capturas de la app de golf en modo demo, con jugadores inventados. El repo es privado: si pasa a ser público, sacar "(repo privado)" del link. La app no se enlaza, porque es solo para el grupo.
- `cv/`: el CV en PDF, en español e inglés, sin teléfono.

## Inflación personal

[inflacion-personal/](inflacion-personal/) es una calculadora aparte: https://benchuga22.github.io/inflacion-personal/

- `index.html`: la página. El cálculo se hace en el navegador.
- `scripts/actualizar_datos.py`: baja el IPC del INDEC y el dólar mayorista del BCRA a `data/`. Lo corre `.github/workflows/actualizar_inflacion.yml` del 9 al 20 de cada mes.
- `data/ponderadores.csv`: pesos oficiales por región (`ponderadores_ipc.xls` del INDEC). Es fijo: si el INDEC cambia la canasta, el script corta con un error y hay que actualizarlo a mano.

## Reelección de Milei

[reeleccion/](reeleccion/) muestra qué probabilidad de reelección descuentan Polymarket, los bonos y el Merval: https://benchuga22.github.io/reeleccion/

- `index.html`: la página. Las probabilidades se calculan en el navegador, con escenarios que se pueden mover.
- `scripts/actualizar_datos.py`: baja los precios a `data/`. Lo corre `.github/workflows/actualizar_reeleccion.yml` después de cada rueda (17:17 y 22:17) y a la mañana siguiente (8:17), hora argentina.
- `data/bonares.csv`: precios del AO27 y el AO28. No hay histórico gratuito, así que se acumula día a día y no se puede rehacer.
- `data/bonos.csv` y `data/acciones.csv`: precios para la tabla que calcula cuánto debería valer cada uno para cerrar la brecha con Polymarket.
- `data/filtros.csv`: piso de octubre de 2023 y volumen de cada acción, para los semáforos. Se actualiza solo.
- `data/sensibilidad.csv`: reacción de cada acción a las elecciones de 2025. Es fijo; lo genera `scripts/sensibilidad.py`.
- `data/fundamentales.csv`: valor libro, rentabilidad, EV/EBITDA y deuda, de Yahoo Finance. Si Yahoo falla, queda lo último guardado y GitHub muestra un aviso, sin marcar error.
- `data/bancos.csv`: rentabilidad y mora de los bancos. **Se carga a mano** con cada balance trimestral (`roe` es la acumulada del año, anualizada). El próximo es el del cuarto trimestre de 2026.
- El Merval se estima con una canasta de acciones de pesos fijos. Conviene compararlo cada tanto con el índice.
