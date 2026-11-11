# Descripción del proyecto

Sitio de exhibición de trabajos. 

Incluye una versión de muestra de cada uno de los proyectos en desarrollo del 
propietario del sitio.

Para eso, por cada proyecto debe incluirse:
- Una versión funcional del proyecto, incluida como submódulo git.
- Link al código fuente del proyecto en github para su exploración.
- Plan a futuro. Lista de features a implementar.
- En caso de que haya una versión online del proyecto, link al url de la misma.

Actualmente los proyectos en desarrollo son los siguientes:
- finper (finanzas personales): Sistema contable en forma de aplicación web.
	- Repositorio local: ~/prog/finper
	- Repositorio remoto (github): git@github.com:vamosviendo/finper
- wsda (sitio personal de artista): Sitio web CMS wagtail
	- Repositorio local: ~/prog/wlili
	- Repositorio remoto (github): git@github.com:vamosviendo/wsda.git
	- Sitio online basado en el proyecto: https://lilianamedela.com.ar
- fragmento - Herramienta para escritores en base a fragmentos.
	- Repositorio local: ~/prog/escritor (posiblemente sea movido a ~/dev/fragmento posteriormente)
	- Repositorio remoto (github): git@github.com:vamosviendo/fragmento.git

# Contexto

- El proyecto estará alojado en un server local con ubuntu 24.04 conectado a un tunel creado en Cloudflare con el nombre de tunnel-pc-living.
- Puede accederse al server mediante el comando `ssh pc-living`.
- En el server local están instalados los paquetes docker, docker-compose-v2 y cloudflared con el servicio cloudflared instalado, activo, corriendo y reconocido por Cloudflare (healthy).

# Metodología y herramientas

Proyecto en django. 

Tests basados en pytest, ubicados en un directorio tests en la raíz del proyecto, fuera de src.

Functional tests basados en selenium.

Para los tests en selenium, hacer uso del submódulo vvdriver. 
url de vvdriver: `git@github.com:vamosviendo/vvdriver.git`.
url local: `~/dev/vvproject/src/vvdriver`.

Basar los modelos en los modelos MiModel o PolymorphModel 
(incluídos en el submódulo vvmodel).
url de vvmodel: `git@github.com:vamosviendo/vvmodel.git`.
url local: `~/dev/vvproject/src/vvmodel`.
