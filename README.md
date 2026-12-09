# Estudio de ficción

**Un co-escritor privado y gratuito que corre en tu propia computadora.**

Estudio de ficción es un script de Python con interfaz gráfica pensado para **escritoras y escritores de ficción**. Te permite conversar con un modelo de lenguaje *local* (a través de [Ollama](https://ollama.com)) que **conoce tu historia**: tus personajes, tus capítulos y tu escaleta. Todo funciona en tu máquina, sin cuentas, sin suscripciones y sin enviar una sola palabra de tu manuscrito a internet.

> **Solo para Linux.** Este proyecto está pensado, documentado y mantenido para Linux (instrucciones para Debian, Ubuntu y Linux Mint, con notas para Fedora y Arch). Ver [Plataforma](#plataforma-solo-linux).

![Estudio de ficción: chat con el modelo a la izquierda; capítulos, personajes y notas a la derecha](docs/captura-principal.png)

> *Las capturas usan una historia de ejemplo; el texto del chat es ilustrativo.*

## Contenido

- [¿Qué es y para qué sirve?](#qué-es-y-para-qué-sirve)
- [Funciones](#funciones)
- [Plataforma: solo Linux](#plataforma-solo-linux)
- [Requisitos](#requisitos)
- [Instalación paso a paso](#instalación-paso-a-paso)
- [Tu primera sesión](#tu-primera-sesión)
- [Cómo funciona el contexto](#cómo-funciona-el-contexto)
- [Dónde se guardan tus datos](#dónde-se-guardan-tus-datos)
- [Atajos y gestos](#atajos-y-gestos)
- [Solución de problemas](#solución-de-problemas)
- [Privacidad](#privacidad)
- [Limitaciones conocidas](#limitaciones-conocidas)
- [Estructura del repositorio y contribuciones](#estructura-del-repositorio-y-contribuciones)
- [Licencia y avisos](#licencia-y-avisos)

---

## ¿Qué es y para qué sirve?

**Estudio de ficción es un asistente de escritura para quienes escriben novelas, cuentos, guiones, campañas de rol o cualquier otra ficción.** No es un generador de novelas automático: es un *cuaderno de trabajo* con un *co-escritor* integrado, donde tú decides y el modelo ayuda.

### El problema que resuelve

Cuando escribes una historia larga con un chatbot común, cada conversación empieza de cero. Tienes que volver a explicar quién es cada personaje, qué pasó en el capítulo anterior y hacia dónde va la trama, y el modelo termina contradiciendo lo que ya habías establecido. Además, si usas un servicio en la nube, tu manuscrito pasa por servidores ajenos.

Estudio de ficción resuelve las dos cosas:

1. **Guarda la "biblia" de tu historia**: fichas de personajes, capítulos con su resumen, una escaleta gráfica y notas de worldbuilding.
2. **Arma el contexto por ti.** En cada mensaje, la aplicación reúne lo que el modelo necesita saber (las fichas de los personajes involucrados, el resumen de los capítulos anteriores, la escaleta, el capítulo en el que trabajas) y se lo envía junto con tu pedido. Tú solo escribes lo que quieres hacer.
3. **Todo es local.** Usa modelos que corren en tu computadora con Ollama: funciona sin conexión una vez descargado el modelo, sin costo por mensaje y sin que tu texto salga de tu equipo.

### Qué puedes hacer con él

- Escribir el borrador de una escena a partir de una entrada de tu escaleta.
- Pedir **tres alternativas** de cómo podría continuar la historia.
- Reescribir un párrafo con más ritmo, o mejorar diálogos para que cada personaje suene distinto.
- Pedirle al modelo que actúe como **editor crítico** y señale problemas de ritmo, coherencia o continuidad.
- Hacer lluvia de ideas, desarrollar el mundo, o profundizar un personaje.
- Corregir ortografía y estilo.
- Mantener ordenado todo el material del proyecto en una carpeta de archivos Markdown que puedes abrir con cualquier editor o versionar con Git.

### Qué *no* es

- No es un procesador de textos completo ni reemplaza a un programa de maquetación.
- No escribe la novela por ti. Los modelos locales pueden equivocarse, repetirse, inventar datos o contradecir lo establecido: **la última palabra es tuya**.
- La calidad de la prosa depende del modelo que uses y de la potencia de tu equipo (ver [Requisitos](#requisitos)).

---

## Funciones

### Chat con tu modelo local
- **Menú desplegable de modelos**: lista los modelos que tengas instalados en Ollama.
- Respuestas en tiempo real (*streaming*), con botones **Detener** y **Regenerar**.
- **Roles predefinidos** con instrucciones editables: co-escritor, editor/crítico, lluvia de ideas, diálogos, worldbuilding, personajes, corrector de estilo, o libre.
- **Temperatura** (más coherente ↔ más creativo) y **tamaño de contexto** ajustables.
- **Acciones rápidas**: continuar, reescribir, tres alternativas, mejorar diálogo.
- **Adjuntar archivos de texto** (`.txt`, `.md`, etc.) como material de referencia.
- **Capturar la salida**: copia la última respuesta o solo el texto seleccionado a una nota, a un capítulo o a una ficha (botones del panel derecho o clic derecho sobre el chat).
- Un **contador de tokens** debajo del chat muestra cuánto contexto se está enviando y te avisa si te acercas al límite.

### Notas
Notas sueltas con título, en una lista numerada y reordenable. Se guardan como `NN - Título.md`, `.txt` o `.pdf`. Con la casilla *Usar la nota activa como contexto* ("biblia de la historia"), el modelo recibe la nota activa en cada mensaje.

### Capítulos
Cada capítulo tiene su texto y un **resumen**, que puedes escribir tú o pedirle al modelo con **Resumir con el modelo**. Un contador muestra las palabras del capítulo y el total del manuscrito. Con **Exportar manuscrito…** unes todos los capítulos, en orden, en un solo PDF, Markdown o TXT.

### Personajes
Una ficha por personaje, con una plantilla (alias, rol, aspecto, personalidad, deseo, miedo, forma de hablar, relaciones, notas). Las fichas se **inyectan solas** en el contexto: siempre, si las marcas con ★, o cuando el chat menciona el nombre del personaje (o un apodo de la línea `Alias:`).

### Escaleta gráfica
Una ventana aparte (botón **Escaleta…** o tecla **F4**) con un tablero donde los **hilos** de la historia (trama principal, subtramas, el misterio…) son filas y el **tiempo** son columnas.

![Escaleta: hilos como filas, tiempo como columnas, tarjetas de escena arrastrables](docs/captura-escaleta.png)

- Cada escena es una tarjeta con título, cuándo ocurre, capítulo, personajes y qué pasa. El borde indica el estado: *Idea* (punteado), *Borrador*, *Escrita* o *Revisada*.
- **Arrastra** las tarjetas para reordenar; si la celda de destino está ocupada, las dos escenas se intercambian. Las escenas en la misma columna ocurren *a la vez*.
- **Doble clic** en una celda vacía crea una escena; doble clic en una tarjeta la edita.
- Desde la escaleta puedes pedirle al modelo que **escriba la escena seleccionada** o que proponga **ideas para lo que sigue**.
- Se exporta como imagen **SVG** o como texto (**MD, TXT, PDF**), y se puede copiar a una nota.

### Proyecto en disco
Todo el material vive en una carpeta de archivos de texto que puedes abrir, copiar o versionar con Git:

```
MiNovela/
├── proyecto.json        orden de capítulos, resúmenes y marcas ★
├── escaleta.json        la escaleta
├── capitulos/
│   ├── 01 - El puerto.md
│   └── 02 - La carta.md
├── personajes/
│   ├── Elena Vargas.md
│   └── Marcos Ibarra.md
├── notas/               destino de las notas guardadas
└── papelera/            archivos reemplazados o eliminados (nunca se borra nada)
```

---

## Plataforma: solo Linux

Este proyecto **está pensado para Linux**. Las instrucciones de este README, las rutas de archivos y los comandos apuntan a distribuciones Linux de escritorio.

- Las instrucciones usan `apt` (**Debian, Ubuntu, Linux Mint** y derivadas) e incluyen los equivalentes para **Fedora** y **Arch/Manjaro**.
- La interfaz usa tkinter, que viene con Python, y las familias de fuentes genéricas `Sans` y `Serif` de Linux.
- Técnicamente es Python estándar y podría ejecutarse en otros sistemas, pero **no está probado ni documentado** para Windows ni macOS, y no se ofrece soporte para ellos.

---

## Requisitos

**Software**

| Qué | Para qué |
|---|---|
| Linux de escritorio | Plataforma objetivo |
| Python 3 (se recomienda 3.8 o superior; desarrollado con 3.12) | Ejecutar el script |
| `python3-tk` (tkinter) | La interfaz gráfica |
| [Ollama](https://ollama.com) | Ejecutar los modelos de lenguaje en tu equipo |
| `git` (opcional) | Descargar el proyecto y versionar tu manuscrito |

**No hay dependencias de Python que instalar**: el script usa solo la biblioteca estándar (no hace falta `pip`).

**Hardware**

Los modelos de lenguaje necesitan memoria. La regla práctica de Ollama es:

| Tamaño del modelo | RAM disponible recomendada |
|---|---|
| 7B – 8B parámetros | al menos 8 GB |
| 13B – 14B parámetros | al menos 16 GB |
| 33B parámetros | al menos 32 GB |

Una **tarjeta gráfica** (NVIDIA o AMD) acelera mucho las respuestas, pero no es obligatoria: sin GPU Ollama usa la CPU, más despacio. También necesitas **espacio en disco**: cada modelo ocupa entre 1 y varias decenas de GB.

---

## Instalación paso a paso

### 1. Instalar Ollama

[Ollama](https://ollama.com) es el programa que descarga y ejecuta los modelos de lenguaje en tu computadora. Esta aplicación se comunica con él.

**1.1. Instala `curl` y `zstd`** (el instalador necesita `curl`, y las versiones recientes de Ollama se distribuyen comprimidas con `zstd`):

```bash
sudo apt update
sudo apt install -y curl zstd
```

**1.2. Ejecuta el instalador oficial:**

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

El script instala el programa `ollama`, crea un servicio de systemd que se inicia solo con el sistema, y deja la API disponible en `http://127.0.0.1:11434`. Si prefieres revisar el script antes de ejecutarlo, descárgalo con `curl -fsSL https://ollama.com/install.sh -o install-ollama.sh`, léelo y luego ejecútalo con `sh install-ollama.sh`. También existe una [instalación manual](https://docs.ollama.com/linux).

**1.3. Comprueba que funciona:**

```bash
ollama --version                 # muestra la versión instalada
systemctl status ollama          # el servicio debería figurar como "active (running)"
curl http://localhost:11434      # debería responder: Ollama is running
```

Si tu sistema no usa systemd, inicia el servidor a mano en una terminal y déjala abierta:

```bash
ollama serve
```

> **GPU (opcional).** Con una tarjeta **NVIDIA**, instala los controladores y comprueba que `nvidia-smi` muestra tu GPU; Ollama la detecta sola. Con una **AMD Radeon**, sigue la [guía de Ollama para Linux](https://docs.ollama.com/linux), que describe los controladores y ROCm.

**Actualizar Ollama:** vuelve a ejecutar el mismo comando de instalación.
**Ver registros del servicio:** `journalctl -e -u ollama`.

### 2. Descargar un modelo

Un *modelo* es el "cerebro" que escribe el texto. Se descarga una sola vez y queda guardado en tu equipo. Para empezar:

```bash
ollama pull llama3.1
```

Son unos 4,7 GB. Cuando termine, puedes probarlo en la terminal (sal con `/bye`):

```bash
ollama run llama3.1
```

**Modelos de ejemplo** (tamaños aproximados según la biblioteca de Ollama al momento de escribir esto):

| Comando | Tamaño | Memoria sugerida | Cuándo usarlo |
|---|---|---|---|
| `ollama pull llama3.2` (3B) | ~2,0 GB | 4–8 GB | Equipos modestos o sin GPU: rápido, pero menos matizado |
| `ollama pull llama3.1` (8B) | ~4,7 GB | 8 GB | **Buen punto de partida** |
| `ollama pull mistral` (7B) | ~4,1 GB | 8 GB | Alternativa ligera de 7B |
| `ollama pull gemma3:12b` | ~8,1 GB | 16 GB | Si tienes 16 GB de RAM y quieres más calidad |
| `ollama pull phi4` (14B) | ~9,1 GB | 16 GB | Equipos con más memoria |
| `ollama pull gemma3:27b` | ~17 GB | 32 GB | Equipos potentes |

En general, los modelos más grandes mantienen mejor la coherencia y la prosa en textos largos, pero necesitan más memoria y responden más despacio. **Prueba varios con tu propio texto**: la calidad en español varía de un modelo a otro. El catálogo completo y actualizado está en [ollama.com/library](https://ollama.com/library); los modelos y sus tamaños cambian con el tiempo.

> Esta aplicación sirve con cualquier modelo de **chat** de Ollama. Evita los modelos de *embedding* o de solo visión, que no conversan.

**Comandos útiles para administrar modelos:**

```bash
ollama list              # modelos instalados
ollama pull llama3.1     # descargar o actualizar un modelo
ollama show llama3.1     # información del modelo
ollama rm llama3.1       # eliminar un modelo y liberar espacio
```

### 3. Instalar Estudio de ficción

**3.1. Instala Python con tkinter y Git:**

```bash
# Debian / Ubuntu / Linux Mint
sudo apt install -y python3 python3-tk git

# Fedora
sudo dnf install -y python3 python3-tkinter git

# Arch / Manjaro
sudo pacman -S python tk git
```

Comprueba que tkinter está disponible (no debería mostrar ningún error):

```bash
python3 -c "import tkinter; print('tkinter OK')"
```

**3.2. Descarga el proyecto y ejecútalo:**

```bash
git clone https://github.com/TU-USUARIO/estudio-ficcion.git
cd estudio-ficcion
python3 ficcion_ollama.py
```

Si el menú **Modelo** aparece vacío, pulsa el botón ⟳ (Ollama debe estar corriendo y tener al menos un modelo).

**Actualizar la aplicación:** dentro de la carpeta, `git pull`.

**Lanzador en el menú de aplicaciones (opcional).** Crea el archivo `~/.local/share/applications/estudio-ficcion.desktop` con este contenido (ajusta la ruta):

```ini
[Desktop Entry]
Type=Application
Name=Estudio de ficción
Comment=Co-escritor local con Ollama
Exec=python3 /ruta/a/estudio-ficcion/ficcion_ollama.py
Terminal=false
Categories=Office;TextEditor;
```

**Usar un Ollama en otra máquina (opcional).** La aplicación lee la variable de entorno `OLLAMA_HOST`:

```bash
OLLAMA_HOST=http://192.168.1.50:11434 python3 ficcion_ollama.py
```

El servidor remoto debe estar configurado para aceptar conexiones de la red. Ten en cuenta que la API de Ollama no tiene autenticación, así que solo conviene exponerla en una red de confianza.

---

## Tu primera sesión

1. **Abre la aplicación** y elige el modelo en el menú **Modelo**. Escoge un **Rol** (por ejemplo, *Co-escritor*) y escribe en la caja de abajo. **Ctrl+Enter** envía el mensaje.
2. **Crea un proyecto**: botón **Nuevo…** (arriba a la derecha). Elige dónde crear la carpeta; la aplicación genera la estructura y, desde ese momento, **Guardar** (o **Ctrl+S**) escribe todo en esa carpeta. También se guarda al cerrar.
3. **Crea tus personajes** en la pestaña **Personajes**: **Nuevo…**, rellena la ficha y, si quieres que el modelo siempre lo tenga presente, marca **★ Siempre en contexto**. Agrega apodos en la línea `Alias:`.
4. **Escribe o pega tus capítulos** en la pestaña **Capítulos**. Pulsa **Resumir con el modelo** para generar el resumen (puedes editarlo). En el desplegable **Capítulos en contexto** elige *Activo + resúmenes anteriores*: el modelo verá el capítulo en el que trabajas y un resumen de los previos.
5. **Planifica en la escaleta**: botón **Escaleta…** (o **F4**). Crea hilos y escenas, y arrástralas para ordenarlas. Selecciona una escena y pulsa **Escribir esta escena (modelo)**.
6. **Captura lo que te sirva**: con **← Última respuesta** o **← Selección** copias texto del chat al capítulo, a la nota o a la ficha activa.
7. **Exporta**: **Exportar manuscrito…** (pestaña Capítulos) o **Guardar** en PDF/MD/TXT (pestaña Notas).

---

## Cómo funciona el contexto

Los modelos no "recuerdan" tu historia: solo ven lo que se les envía en cada mensaje. Por eso, antes de cada envío, Estudio de ficción arma un mensaje de sistema con estas piezas, en este orden:

1. **Instrucciones** del rol activo (editables).
2. **Archivos adjuntos** que hayas cargado.
3. **La nota activa**, si marcaste *Usar la nota activa como contexto*.
4. **La escaleta** completa, en orden, con la escena seleccionada marcada (casilla *Escaleta en contexto*).
5. **Las fichas de personajes**: las marcadas con ★, las mencionadas en los últimos mensajes (por nombre, primer nombre o `Alias:`) y las de la escena seleccionada en la escaleta. Los campos vacíos se omiten para ahorrar espacio.
6. **Los capítulos**, según el desplegable: *Ninguno*, *Capítulo activo*, o *Activo + resúmenes anteriores*.

Después va el historial de la conversación y tu mensaje.

**El límite de contexto.** Cada modelo tiene una "ventana de contexto" medida en *tokens* (un token equivale, aproximadamente, a unos 4 caracteres). Si lo enviado la supera, Ollama **recorta el texto sin avisar** y el modelo "olvida" partes. Para evitarlo:

- Debajo del chat verás, por ejemplo: `Contexto enviado: ~652 / 8192 tokens · Escaleta: 10 escenas · Fichas: Elena Vargas, Marcos Ibarra · Cap. 01 activo`. Si te acercas al límite aparece un ⚠.
- El selector **Contexto (tokens)** permite 4096, 8192 (por defecto), 16384 o 32768. Más contexto consume **más memoria RAM/VRAM**.
- Si algo es demasiado largo, usa resúmenes en lugar del texto completo, quita adjuntos o reduce lo que se envía.

---

## Dónde se guardan tus datos

| Qué | Dónde |
|---|---|
| Sesión (chat, notas, capítulos, personajes, escaleta y ajustes) | `~/.ficcion_ollama/session.json` |
| Tu proyecto (capítulos, personajes, escaleta) | La carpeta que elegiste al crear el proyecto |
| Notas guardadas como archivo | `notas/` dentro del proyecto, o `~/Notas_ficcion` si no hay proyecto |
| Los modelos de lenguaje | Los gestiona Ollama (instalación como servicio: `/usr/share/ollama`) |

- Al cerrar la aplicación se guarda la sesión y, si hay un proyecto abierto, también la carpeta del proyecto.
- Al renombrar o reordenar capítulos y personajes, los archivos viejos **no se borran**: se mueven a `papelera/`.
- La aplicación carga desde su sesión al iniciar. Si editas los `.md` del proyecto con otro programa, usa **Abrir…** (arriba a la derecha) para recargarlos.
- **Consejo:** como el proyecto son archivos de texto, puedes guardarlo en un repositorio de Git (`git init` dentro de la carpeta del proyecto) para tener historial de versiones de tu manuscrito, y hacer copias de seguridad como con cualquier carpeta.

---

## Atajos y gestos

| Acción | Cómo |
|---|---|
| Enviar mensaje | `Ctrl+Enter` |
| Guardar proyecto | `Ctrl+S` |
| Abrir la escaleta | `F4` o botón **Escaleta…** |
| Copiar texto del chat a notas, capítulo o ficha | Seleccionar + clic derecho en el chat |
| Crear escena en la escaleta | Doble clic en una celda vacía |
| Editar escena | Doble clic en la tarjeta, o `Enter` |
| Mover escena | Arrastrar, o botones ◀ ▶ ▲ ▼ |
| Eliminar escena | `Supr` |
| Opciones de un hilo | Clic derecho sobre su nombre; doble clic para renombrar |
| Desplazar la escaleta | Rueda del ratón; `Shift`+rueda en horizontal |
| Aceptar / cancelar el diálogo de escena | `Ctrl+Enter` / `Esc` |
| Deshacer en un cuadro de texto | `Ctrl+Z` |

---

## Solución de problemas

**"No pude conectar con Ollama en http://localhost:11434"**
Ollama no está corriendo. Revisa `systemctl status ollama`; si no usa systemd, inicia `ollama serve` en otra terminal. Si usas otra dirección, define `OLLAMA_HOST`.

**El menú de modelos está vacío**
No hay modelos instalados (`ollama pull llama3.1`) o Ollama no responde. Pulsa ⟳ después de arreglarlo.

**`ModuleNotFoundError: No module named 'tkinter'`**
Falta tkinter: `sudo apt install python3-tk` (o el equivalente de tu distribución; ver [instalación](#3-instalar-estudio-de-ficción)).

**Las respuestas son muy lentas**
Prueba un modelo más pequeño (por ejemplo, `llama3.2`), cierra otros programas que consuman memoria, o usa una GPU compatible. Un modelo que no cabe en la RAM se vuelve muy lento.

**El modelo ignora lo que adjunté o "olvida" a los personajes**
Probablemente el contexto se llenó y Ollama recortó el texto. Mira el contador bajo el chat (⚠) y sube el **Contexto (tokens)**, o reduce lo que se envía (usa resúmenes en lugar del capítulo completo).

**Responde en inglés o con un estilo que no me gusta**
Edita las **Instrucciones para el modelo** (por ejemplo: "Escribe siempre en español rioplatense, en tercera persona y tiempo pasado") o prueba otro modelo.

**En el PDF salen signos de interrogación**
El PDF usa fuentes estándar sin emojis ni símbolos poco comunes; esos caracteres se reemplazan por `?`. Los acentos, la ñ y las comillas «» funcionan bien. Para un maquetado más elaborado, exporta a Markdown o texto.

**Quiero empezar de cero**
Cierra la aplicación y borra `~/.ficcion_ollama/session.json`. Tu carpeta de proyecto no se toca.

---

## Privacidad

- La aplicación solo se comunica con tu servidor de Ollama (por defecto, en tu propia máquina: `127.0.0.1:11434`).
- No hay cuentas, telemetría ni servicios en la nube.
- La única conexión a internet necesaria es la que hace Ollama cuando descargas o actualizas modelos.

---

## Limitaciones conocidas

- Solo Linux (ver [Plataforma](#plataforma-solo-linux)).
- Se trabaja con un proyecto a la vez.
- La escaleta no tiene "deshacer"; guarda el proyecto (o usa Git) antes de reorganizar mucho.
- El contador de tokens es una estimación (≈ 4 caracteres por token); el conteo real depende del modelo.
- Los archivos adjuntos y las notas se leen como texto plano (`.txt`, `.md`, etc.); no se importan `.docx` ni `.odt`.
- La interfaz es sencilla (tkinter) y usa el tema por defecto del sistema.

---

## Estructura del repositorio y contribuciones

```
estudio-ficcion/
├── ficcion_ollama.py    toda la aplicación (un solo archivo, solo biblioteca estándar)
├── README.md
├── LICENSE
└── docs/                capturas de pantalla
```

El código está en un único archivo organizado por secciones: utilidades, generador de PDF, `Board` (listas de notas, capítulos y personajes), `Escaleta` / `SceneDialog` / `EscaletaWindow` (la escaleta gráfica) y `App` (ventana principal y conexión con Ollama).

Las **sugerencias, reportes de errores y *pull requests*** son bienvenidos. Al reportar un problema, indica tu distribución de Linux, la versión de Python (`python3 --version`), la versión de Ollama (`ollama --version`) y el modelo que usabas.

---

## Licencia y avisos

Este proyecto se distribuye bajo la licencia **GNU**; consulta el archivo `LICENSE`.

- **Ollama** es un proyecto independiente: <https://ollama.com>. Este repositorio no está afiliado a Ollama.
- **Cada modelo tiene su propia licencia** (por ejemplo, la de Llama, Mistral o Gemma). Revisa las condiciones de uso del modelo que elijas, sobre todo si vas a publicar o comercializar textos escritos con su ayuda.

