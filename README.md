<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/branding/aerx-player-logo.svg">
    <source media="(prefers-color-scheme: light)" srcset="assets/branding/aerx-player-logo-light.svg">
    <img alt="ÆRx Player" src="assets/branding/aerx-player-logo.svg" width="320">
  </picture>
</h1>

<p align="center">
  <a href="LICENSE"><img alt="License: GPLv3" src="https://img.shields.io/badge/License-GPLv3-blue.svg"></a>
  <a href="../../releases"><img alt="Latest release" src="https://img.shields.io/github/v/release/fredycibersec/aerx-player?include_prereleases&label=release&color=orange"></a>
  <a href="../../actions/workflows/build-release.yml"><img alt="Build status" src="https://img.shields.io/github/actions/workflow/status/fredycibersec/aerx-player/build-release.yml?label=build"></a>
  <a href="../../releases"><img alt="Downloads" src="https://img.shields.io/github/downloads/fredycibersec/aerx-player/total"></a>
  <a href="../../commits/main"><img alt="Last commit" src="https://img.shields.io/github/last-commit/fredycibersec/aerx-player"></a>
  <img alt="Platform: Linux" src="https://img.shields.io/badge/platform-Linux-informational?logo=linux&logoColor=white">
  <img alt="Flatpak" src="https://img.shields.io/badge/Flatpak-disponible-4A86CF?logo=flatpak&logoColor=white">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white">
</p>

<p align="center"><strong>Radio y Audio, sin fronteras.</strong></p>

<p align="center"><a href="https://fredycibersec.github.io/aerx-player/"><strong>Web y descargas</strong></a></p>

**ÆRx Player** es una aplicación de escritorio para **distribuciones basadas en Debian/Ubuntu** (Ubuntu 22.04+, Linux Mint 21+, Debian 12+) y, mediante **Flatpak**, para cualquier distribución Linux, que permite escuchar emisoras de radio españolas en directo, seguir podcasts y reproducir archivos de audio locales, con una interfaz Material Design 3 integrada en el escritorio GNOME/Adwaita.

> Anteriormente publicada como **RadioES**, el proyecto se relanza bajo la marca **ÆRx Player** junto con un rediseño Material Design 3 y soporte de podcasts.

---

## Características

- **Podcasts** — búsqueda vía iTunes Search API, suscripción por feed RSS y descarga de episodios; velocidad de 0,8× a 2× sin cambiar el tono y saltos de −15/+30 s; importar y exportar suscripciones en OPML.
- **+20 emisoras preconfiguradas** — RNE 1/2/3/4/5, Cadena SER, Cadena 100, Rock FM, Los 40, Europa FM, Cadena Dial, COPE, Onda Cero, Megastar FM, Kiss FM, Radio 3, Café del Mar y más.
- **Descubrimiento de emisoras** vía [Radio Browser API](https://www.radio-browser.info/) (búsqueda en tiempo real).
- **Reproductor de archivos de audio** — MP3, FLAC, OGG, M4A, AAC, WAV, OPUS, con carátula en la lista (también las incrustadas en Ogg/Opus).
- **Edición de etiquetas ID3/FLAC/MP4** — título, artista, álbum, nº de pista y carátula, con guardado directo en el fichero.
- **Búsqueda automática de carátula e info** vía MusicBrainz + Cover Art Archive, con iTunes Search API como respaldo.
- **Interfaz Material Design 3** — paleta de color por tonos (claro/oscuro reactivo), indicadores de progreso "wavy" e iconografía Material Symbols.
- **22 esquemas de color** — Dracula, Nord, Catppuccin, Gruvbox, Solarized, Monokai, Ayu, Tokyo Night, Kanagawa, Rosé Pine y más, seleccionables desde Ajustes.
- **Modo mini-reproductor** — vista compacta con carátula rodeada por el anillo ambiental, fondo desenfocado/sólido, título, transporte y barra de progreso; ideal para dejarlo de fondo mientras trabajas.
- **Fondo de carátula a pantalla completa** con difuminado y oscurecido al ocultar el panel lateral, si la carátula tiene buena resolución.
- **Comprobación de actualizaciones** desde "Acerca de", con enlace directo de descarga del `.deb` cuando hay una versión más reciente en GitHub.
- **Visualizador de espectro multi-modo** — 9 estilos: Gauss, barras agrupadas, osciloscopio (por defecto), barras clásicas, espectrograma, radial, espejo, vúmetro y partículas. Además, un anillo ambiental monocromo siempre visible alrededor de la carátula.
- **Secciones colapsables por género** con sección de Favoritas.
- **Añadir emisoras manualmente** por URL; exportar/importar favoritos en JSON.
- **Ordenar lista MP3** por nombre, título, artista o álbum.
- **Sleep timer** configurable (15/30/60/90 min).
- **Notificaciones de escritorio** al cambiar la canción en radio.
- **Historial de canciones de la radio** — las últimas 500 que anuncian las emisoras, con hora y emisora; copiar «artista - canción» con un clic.
- **Grabar la radio** — guarda el audio original de la emisora, sin recodificar, en `Música/ÆRx Grabaciones`; si la emisora anuncia los títulos, un archivo por canción cortado en el punto exacto.
- **Ecualizador de 10 bandas** — con preajustes (graves, voz y podcasts, rock, clásica…) y ajuste por banda; baja el volumen lo justo al realzar para que no sature.
- **Actualización desde la app** — con el paquete `.deb`, el aviso de versión nueva tiene un botón «Actualizar»: descarga el paquete, lo comprueba con el `SHA256SUMS` de la release, lo instala (pide la contraseña de administrador) y ofrece reiniciar.
- **Caché persistente** de la lista MP3 y carpeta de música configurable con escaneo recursivo.
- **Interfaz responsiva** con panel lateral adaptable (`Adw.OverlaySplitView`).
- **Atajos de teclado** — `Espacio` play/pause (detener/reconectar en radio) · `←/→` anterior/siguiente (±15/30 s en podcasts) · `Ctrl+↑/↓` volumen · `M` silenciar · `<`/`>` velocidad del podcast · `Ctrl+R` grabar · `Ctrl+E` ecualizador · `Ctrl+F` buscar · `Ctrl+M` reproductor compacto. Con `Ctrl+?` o `F1` se abre la lista completa; mientras escribes en el buscador, las teclas sueltas siguen siendo texto.
- **En varios idiomas** — español, inglés, catalán, gallego y euskera, con selector en Ajustes (por defecto, el del sistema). Añadir uno es crear un fichero `po/<idioma>.po`: ver [po/README.md](po/README.md).
- **Accesible** — todos los controles tienen nombre para lectores de pantalla (Orca), las barras anuncian posición y volumen, todo se maneja con teclado y la ventana se adapta hasta 480 px de ancho.
- **Teclas multimedia y controles del escritorio (MPRIS)** — título, artista y carátula en el panel de GNOME/KDE y en la pantalla de bloqueo.
- **Radio sin cortes** — en directo no hay pausa: el botón detiene y reconecta al punto en directo, y si el stream se corta se reintenta solo (hasta 3 veces).
- **Recuerda la sesión** — al abrir deja preparada la última emisora o canción y vuelve al modo mini si lo dejaste así.
- **No deja suspender el equipo** mientras suena algo.
- **Seguro por defecto** — solo se abren URLs `http`/`https`, se validan los favoritos importados y los feeds, y las imágenes se limitan a formatos comunes (ver [Seguridad](#seguridad)).

---

## Interfaz

<p align="center">
  <img alt="Pantalla de inicio" src="assets/screenshots/inicio.png" width="791">
  <br><sub>Inicio — emisoras destacadas</sub>
</p>

<p align="center">
  <img alt="Reproduciendo radio" src="assets/screenshots/radio.png" width="791">
  <br><sub>Radio en directo — visualizador, anillo ambiental y botón de detener</sub>
</p>

<p align="center">
  <img alt="Reproduciendo música local" src="assets/screenshots/musica-local.png" width="791">
  <br><sub>Música local — fondo de carátula a pantalla completa</sub>
</p>

<p align="center">
  <img alt="Lista de música local con carátulas" src="assets/screenshots/lista-local.png" width="791">
  <br><sub>Lista de música local con sus carátulas</sub>
</p>

<p align="center">
  <img alt="Ecualizador de 10 bandas abierto sobre la barra de reproducción" src="assets/screenshots/ecualizador.png" width="791">
  <br><sub>Ecualizador de 10 bandas con preajustes</sub>
</p>

<p align="center">
  <img alt="Modo mini-reproductor" src="assets/screenshots/mini.png" width="396">
  <br><sub>Modo mini-reproductor — anillo ambiental y barra de progreso</sub>
</p>

---

## Instalación

### Opción 1 — Paquete `.deb` (Debian/Ubuntu, recomendado)

Descarga el último `.deb` desde la sección [Releases](../../releases/latest) e instálalo con:

```bash
sudo apt install ./aerx-player_1.2.2_all.deb
```

Esto instala todas las dependencias automáticamente. Después busca **ÆRx Player** en el lanzador de aplicaciones o ejecuta `aerx` en la terminal.

Para desinstalar:

```bash
sudo apt remove aerx-player
```

### Opción 2 — Flatpak (cualquier distribución)

Descarga `aerx-player_<versión>.flatpak` desde [Releases](../../releases/latest) e instálalo con:

```bash
flatpak install --user ./aerx-player_1.2.2.flatpak
flatpak run io.github.fredycibersec.AerxPlayer
```

La primera vez descarga el runtime de GNOME desde Flathub (hace falta tener Flathub configurado: `flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo`). La versión Flatpak funciona aislada: tiene acceso a la red, al audio y a tu carpeta de Música; otras carpetas se pueden elegir desde Ajustes.

Para desinstalar:

```bash
flatpak uninstall io.github.fredycibersec.AerxPlayer
```

**Si tenías el Flatpak de la 1.1** (identificador `es.aerx.player`): desde la 1.2 la app se llama `io.github.fredycibersec.AerxPlayer` y Flatpak la trata como otra aplicación. Para conservar favoritos, podcasts y ajustes, antes de abrir la nueva por primera vez:

```bash
cp -a ~/.var/app/es.aerx.player/. ~/.var/app/io.github.fredycibersec.AerxPlayer/
flatpak uninstall es.aerx.player
```

Con el paquete `.deb` no hace falta nada: los datos siguen en `~/.local/share/aerx-player/`.

### Verificar la descarga

Cada release incluye `SHA256SUMS` y una atestación de procedencia firmada por GitHub Actions:

```bash
sha256sum -c SHA256SUMS --ignore-missing
gh attestation verify aerx-player_1.2.2.flatpak --repo fredycibersec/aerx-player
```

### Opción 3 — Ejecutar desde el código fuente

**Requisitos previos:**

```bash
sudo apt install \
    python3-gi python3-gi-cairo \
    gir1.2-gtk-4.0 gir1.2-adw-1 \
    gir1.2-gstreamer-1.0 gir1.2-gst-plugins-base-1.0 \
    gir1.2-gdkpixbuf-2.0 \
    gstreamer1.0-plugins-base gstreamer1.0-plugins-good \
    gstreamer1.0-plugins-bad gstreamer1.0-plugins-ugly \
    gstreamer1.0-libav \
    python3-mutagen python3-requests python3-defusedxml \
    fonts-inter
```

**Lanzar:**

```bash
git clone https://github.com/fredycibersec/aerx-player.git
cd aerx-player
python3 main.py
# o bien:
bash install.sh   # instala iconos y .desktop para el lanzador
bin/aerx
```

---

## Compilar los paquetes

**`.deb`** (requiere `dpkg-dev`):

```bash
sudo apt install dpkg-dev
bash build-deb.sh
# El paquete se genera en dist/aerx-player_<versión>_all.deb
```

**Flatpak** (requiere `org.flatpak.Builder` de Flathub):

```bash
flatpak install --user flathub org.flatpak.Builder
flatpak run org.flatpak.Builder --user --install --force-clean \
    --install-deps-from=flathub build-dir packaging/flatpak/io.github.fredycibersec.AerxPlayer.yml
```

**CI/CD:** `.github/workflows/ci.yml` pasa el lint (`ruff`) y los tests (`pytest`) en cada push y pull request. Al crear un tag `v*`, `.github/workflows/build-release.yml` los vuelve a pasar, construye el `.deb` y el `.flatpak`, genera `SHA256SUMS` y la atestación de procedencia, y lo publica todo en la release.

**Tests:**

```bash
sudo apt install python3-pytest
python3 -m pytest tests
```

---

## Dependencias del sistema

| Paquete                          | Motivo                         |
|----------------------------------|-------------------------------|
| `python3-gi`, `python3-gi-cairo` | Bindings GTK/GObject           |
| `gir1.2-gtk-4.0`                 | GTK 4                          |
| `gir1.2-adw-1`                   | libadwaita (diseño GNOME HIG)  |
| `gir1.2-gstreamer-1.0`           | GStreamer (reproducción audio) |
| `gstreamer1.0-plugins-*`         | Codecs MP3, AAC, Vorbis, etc.  |
| `python3-requests`               | Descarga de emisoras/logos/podcasts |
| `python3-mutagen`                | Metadatos y carátulas de los archivos locales |
| `python3-defusedxml`             | Parseo seguro de feeds RSS de podcasts |

---

## Estructura del proyecto

```
aerx-player/
├── main.py              # Punto de entrada (también: python3 -m aerx)
├── aerx/                # Código de la aplicación
│   ├── paths.py         # Rutas de datos y configuración (sin GTK)
│   ├── storage.py       # Lectura y guardado de configuración, caché y podcasts
│   ├── formatting.py    # Formato de duraciones y fechas
│   ├── core/            # Lógica sin interfaz
│   │   ├── player.py         # Reproductor GStreamer con soporte ICY
│   │   ├── radio_browser.py  # Cliente API Radio Browser
│   │   ├── podcasts.py       # Búsqueda, RSS y descarga de podcasts
│   │   ├── metadata.py       # Lectura de etiquetas ID3/FLAC/MP4
│   │   ├── cover_lookup.py   # Carátula automática (MusicBrainz/iTunes)
│   │   ├── update_check.py   # Nuevas versiones vía GitHub Releases
│   │   └── netsafe.py        # Validación de URLs, importaciones, descargas e imágenes
│   ├── desktop/
│   │   └── mpris.py          # Teclas multimedia y controles del escritorio (MPRIS)
│   └── ui/              # Interfaz GTK4/Adwaita
│       ├── app.py            # Gtk.Application y main()
│       ├── rows.py           # Filas de las listas
│       ├── visualizer.py     # Visualizadores de espectro (Cairo)
│       └── window/           # Ventana principal, repartida en mixins por página/función
├── tests/               # Tests (pytest) y ficheros de audio de prueba
├── packaging/flatpak/   # Manifiesto Flatpak y metadatos AppStream
├── site/                # Web del proyecto (GitHub Pages)
├── bin/aerx              # Lanzador de shell
├── assets/branding/      # Logo, símbolo e icono de marca (SVG)
├── data/
│   ├── icons/            # Tema de iconos hicolor (16–512 px) y símbolo de marca
│   ├── style-m3-*.css    # Estilos Material Design 3
│   └── spanish_stations.json   # Emisoras preconfiguradas
├── io.github.fredycibersec.AerxPlayer.desktop   # Entrada del lanzador de aplicaciones
├── build-deb.sh          # Script para generar el .deb
├── install.sh            # Instalador para ejecutar desde fuente
└── dist/                 # Paquetes .deb y .flatpak generados
```

---

## Versiones

| Versión     | Cambios destacados |
|-------------|-------------------|
| 1.2.2       | **Logo nuevo:** unos auriculares con la Æ de la casa sustituyen a la onda, en el icono de la app, la cabecera, la portada y la web. Capturas renovadas. |
| 1.2.1       | Recupera el icono anclado al dock de GNOME que desaparecía al actualizar desde la 1.1 por el cambio de identificador: la app cambia el favorito antiguo por el nuevo en el mismo sitio. |
| 1.2         | **Grabar la radio** (audio original, un archivo por canción si la emisora da los títulos) e **historial de canciones** de cada emisora. **Podcasts:** velocidad de 0,5× a 3× y saltos de 15/30 s; importar y exportar suscripciones en **OPML**. **Ecualizador de 10 bandas** con preajustes. **Atajos de teclado** con ventana de ayuda (`Ctrl+?`). **En cinco idiomas** (español, inglés, catalán, gallego y euskera) con selector en Ajustes; añadir uno es crear un `po/<idioma>.po`. **Accesibilidad:** nombres para lectores de pantalla en todos los controles, todo manejable con teclado y la ventana cabe en 480 px. **Actualización desde la app** con el `.deb` (descarga, comprueba el `SHA256SUMS` e instala). Nuevo identificador `io.github.fredycibersec.AerxPlayer` (ver la nota del Flatpak). Corrige los feeds de podcasts sin `charset` que salían con caracteres rotos. |
| 1.1         | **Paquete Flatpak** y publicación con `SHA256SUMS` y atestación de procedencia. **Teclas multimedia y controles del escritorio (MPRIS)**. Mini-reproductor con el anillo ambiental alrededor de la carátula y **barra de progreso** (sustituye al espectrograma de barras). **Radio:** el botón detiene y reconecta en directo en vez de pausar (un stream pausado mucho rato fallaba al reanudar), con reconexión automática si se corta. Recuerda la última emisora o canción y el modo mini; no deja suspender el equipo mientras suena. **Carátulas:** se leen las de Ogg/Opus, se prefiere la portada cuando hay varias, se recuperan las que faltaban en la lista local y ya no se deforman las no cuadradas; aviso si falta `python3-mutagen`. Visualizador más ligero (reloj de fotogramas de GTK, espectrograma en caché ~50× más rápido). **Seguridad:** solo URLs `http`/`https` en emisoras, podcasts y reproductor, validación de favoritos importados, extensiones de descarga y enlaces de actualización, imágenes limitadas a PNG/JPEG/WebP/GIF/ICO. Corrige que, tras escuchar un podcast, una canción local se marcara como el episodio y no pasara a la siguiente. Tests y lint en CI. |
| 1.01        | Cambios menores. El audio se identifica ante PipeWire/PulseAudio como **ÆRx Player** (antes "python3"), con volumen y silencio propios en el mezclador del sistema en vez de compartirlos con otros programas Python. Capturas de pantalla del README recortadas al borde de la ventana. |
| 1.0         | **Primera versión estable.** Modo mini-reproductor (carátula, fondo desenfocado/sólido, transporte, ventana redimensionada). Espectrograma frecuencia/tiempo y anillo ambiental monocromo alrededor de la carátula, nuevos en el visualizador. Osciloscopio como visualización por defecto. Slider de volumen rediseñado (línea recta, mismo grosor que el indicador de progreso). Corrige el desfase del espectrograma respecto al audio, la carátula del mini-reproductor para emisoras de radio, y anterior/siguiente en modo mini. |
| 0.99-beta3  | **Esquemas de color** — nuevo selector en Ajustes con 22 paletas completas de temas de editor/terminal conocidos (Dracula, Nord, Catppuccin, Gruvbox, Solarized, Monokai, Ayu, Tokyo Night, Kanagawa, Rosé Pine y más), además del ÆRx por defecto. Hedge de compatibilidad CSS para libadwaita 1.6+/GTK 4.16+ (custom properties `var(--nombre)` junto a `@define-color`), confirmado en Ubuntu 26.04.1. |
| 0.99-beta2  | Corrige el `.deb`: faltaban `hero-banner.png` y `icons/aerx-mark.svg` en el paquete, por lo que el banner y el logo no se veían tras instalar en otra máquina. |
| 0.99-beta   | **Relanzamiento como ÆRx Player** (antes RadioES): nueva identidad de marca e iconografía, soporte de **podcasts** (búsqueda, suscripción y descarga de episodios), y últimos ajustes de estilo Material Design 3 en los controles de reproducción. Última beta antes de la **1.0**. |

---

## Compatibilidad

| Distribución             | Estado     |
|--------------------------|-----------|
| Ubuntu 26.04.1 LTS       | ✅ Probado |
| Ubuntu 24.04 LTS         | ✅ Probado |
| Ubuntu 22.04 LTS         | ✅ Probado |
| Linux Mint 21+           | ✅ Probado |
| Debian 12 (Bookworm)     | ✅ Probado |
| Pop!_OS 22.04            | ✅ Compatible |
| Otras distros Debian/Ubuntu | ⚠️ Sin probar |
| Cualquier distro con Flatpak | ✅ Vía Flatpak (runtime GNOME 51) |

> **Nota:** requiere GTK 4.6+ y libadwaita 1.x. En distros más antiguas (Ubuntu 20.04, Debian 11) la versión de GTK del sistema es insuficiente.

---

## Contribuir

¡Los reportes de fallos, ideas y pull requests son bienvenidos!

- **Reportar un fallo:** abre un [issue de bug](../../issues/new?template=bug_report.yml) — la plantilla te pedirá versión, distro y pasos para reproducirlo.
- **Proponer una idea:** abre un [issue de mejora](../../issues/new?template=feature_request.yml) describiendo el problema que resuelve y la solución propuesta.
- **Vulnerabilidades de seguridad:** **no** uses un issue público — sigue el proceso descrito en [SECURITY.md](SECURITY.md).
- **Pull requests:** haz un fork del repositorio, crea una rama descriptiva (`fix/...`, `feat/...`) y abre el PR contra `main` (la plantilla te guía sobre qué incluir). Para cambios grandes, abre antes un issue para discutir el enfoque.
- **Entorno de desarrollo:** sigue la [Opción 3 de instalación](#opción-3--ejecutar-desde-el-código-fuente) para ejecutar la app desde el código fuente y probar tus cambios con `python3 main.py` (`AERX_DEBUG=1 python3 main.py` muestra también los errores que la app recupera sola). Antes del PR, pasa `python3 -m pytest tests` y `ruff check .`.
- **Estilo:** mantén la consistencia con el resto del código (nombres en español para UI/comentarios de dominio, PEP 8 razonable) y evita añadir dependencias nuevas sin justificarlo en el PR.

---

## Seguridad

- El reproductor y las descargas solo aceptan URLs `http`/`https`; un feed de podcast o un fichero de favoritos manipulado no puede apuntar a ficheros locales ni a recursos de red como `smb://`.
- Los favoritos importados se validan (tipos, longitud de campos, tamaño del fichero) y las descargas de episodios solo se guardan con extensiones de audio.
- Las imágenes (carátulas, logos) se aceptan solo en PNG, JPEG, WebP, GIF o ICO, con tamaño y dimensiones máximas.
- Los feeds RSS se leen con `defusedxml` y todas las respuestas de red tienen un tamaño máximo.
- MPRIS no acepta `OpenUri`: ningún otro programa de la sesión puede pedirle que abra una dirección.
- Las releases incluyen `SHA256SUMS` y atestación de procedencia; las acciones de CI están fijadas por SHA.

Para reportar una vulnerabilidad, consulta [SECURITY.md](SECURITY.md).

---

## Agradecimientos

- [Radio Browser](https://www.radio-browser.info/) — API de descubrimiento de emisoras de radio.
- [MusicBrainz](https://musicbrainz.org/) y [Cover Art Archive](https://coverartarchive.org/) — metadatos y carátulas de álbumes.
- [iTunes Search API](https://developer.apple.com/library/archive/documentation/AudioVideo/Conceptual/iTuneSearchAPI/) — respaldo de carátulas y búsqueda de podcasts.
- [Material Symbols](https://fonts.google.com/icons) (Google) — iconografía de la interfaz.
- GNOME, GTK4 y libadwaita — toolkit e integración de escritorio.

---

## Licencia

GPL-3.0 © 2026 [SaruMan](mailto:sarumanthegrey@proton.me)

---

<p align="center">
  <a href="https://ko-fi.com/V7D726PG7M"><img alt="ko-fi" src="https://ko-fi.com/img/githubbutton_sm.svg"></a>
</p>
