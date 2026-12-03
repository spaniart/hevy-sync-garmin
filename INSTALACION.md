# hevy-sync-garmin: guía de instalación y uso (Linux)

**Español** | [English](INSTALL.md)

Guía paso a paso para instalar y usar el script en Linux. Los comandos están probados en Kali Linux y valen igual para Debian, Ubuntu y derivadas.

El orden es: **1)** preparar el sistema, **2)** descargar e instalar, **3)** elegir cómo iniciar sesión en Garmin, **4)** revisar tus ejercicios, **5)** sincronizar, **6)** automatizar (opcional) y **7)** mantenerlo al día.

El script está en inglés, pero **cada orden tiene también un nombre en español**: `iniciar-sesion` (`login`), `cerrar-sesion` (`logout`), `mapeo` (`map`), `buscar` (`search`), `sincronizar` (`sync`) y `restaurar` (`restore`), con las opciones `--aplicar` (`--apply`), `--dias` (`--days`) y `--pedir-contrasena` (`--ask-password`). En esta guía se usan los nombres en inglés; puedes cambiarlos por los españoles en cualquier orden. Los mensajes del script salen en inglés y aquí se explica qué significan.

---

## Parte 1 — Preparar el sistema

### 1.1 Comprobar Python y git

```bash
python3 --version
git --version
```

- `python3 --version` muestra la versión de Python. Necesitas **3.12 o superior**.
- `git --version` muestra la versión de git, el programa con el que descargarás el repositorio. Si alguno dice `command not found`, instálalo en el paso siguiente.

### 1.2 Instalar lo que falte

```bash
sudo apt update
sudo apt install git python3-venv
```

- `sudo apt update` descarga la lista actualizada de paquetes. No instala nada.
- `sudo apt install git python3-venv` instala git y el módulo que permite crear entornos virtuales de Python. Si ya los tienes, apt te lo dirá y no hará nada.

---

## Parte 2 — Descargar e instalar

### 2.1 Descargar el repositorio

```bash
git clone https://github.com/spaniart/hevy-sync-garmin.git ~/proyectos/hevy-sync-garmin
cd ~/proyectos/hevy-sync-garmin
```

- `git clone` descarga el repositorio en `~/proyectos/hevy-sync-garmin`. Puedes elegir otra carpeta, pero no uses `~/hevy-sync-garmin`: ahí guarda el script sus datos (token de sesión, copias, registro), y conviene mantenerlas separadas.
- `cd` entra en la carpeta. Todo lo que sigue se hace desde aquí.

### 2.2 Crear y activar el entorno virtual

```bash
python3 -m venv .venv
source .venv/bin/activate
```

- `python3 -m venv .venv` crea un Python aparte dentro de la carpeta `.venv`. Hace falta porque muchas distribuciones no dejan instalar librerías con `pip` en el Python del sistema (verías el error `externally-managed-environment`).
- `source .venv/bin/activate` lo activa: aparecerá `(.venv)` delante del indicador de la terminal. **Hay que activarlo cada vez que abras una terminal nueva.** Para salir, `deactivate`.

### 2.3 Instalar las librerías

```bash
pip install -r requirements.txt
```

- Instala lo que dice `requirements.txt`: `garminconnect` (conexión con Garmin) y `curl_cffi` (hace que las peticiones parezcan de Chrome). Debe terminar con `Successfully installed ...`.

---

## Parte 3 — Elegir cómo iniciar sesión en Garmin

El script puede funcionar de dos maneras. **Tu contraseña de Garmin no se guarda en ninguna de las dos.**

| | Opción A: sesión guardada (por defecto) | Opción B: iniciar sesión cada vez |
|---|---|---|
| Cómo | Inicias sesión una vez con `login` (`iniciar-sesion`); el script guarda un **token de sesión** | Añades `--ask-password` (`--pedir-contrasena`) a `sync` y `restore` |
| Qué se guarda en disco | El token, en `~/hevy-sync-garmin/tokens` | Nada |
| Contraseña y código MFA | Solo una vez, hasta que el token caduque | En cada ejecución |
| Funciona con cron | Sí | No (no hay nadie para escribir la contraseña) |

### Opción A: sesión guardada

```bash
python hevy_sync_garmin.py login
```

- Te pide el email y la contraseña de Garmin. La contraseña no se ve al escribir y **no se guarda**. Si tienes verificación en dos pasos, te pedirá el código MFA.
- Guarda un **token de sesión** en `~/hevy-sync-garmin/tokens`. Ese token da acceso a tu cuenta: trátalo como una contraseña y no lo compartas.
- Si va bien, verás `Logged in as Tu Nombre` (*sesión iniciada como...*). A partir de ahí, `sync` y `restore` usan el token sin preguntar nada.

### Opción B: iniciar sesión cada vez

```bash
python hevy_sync_garmin.py sync --ask-password
```

- `--ask-password` (o `--pedir-contrasena`) te pide el email, la contraseña (y el código MFA si hace falta) solo para esa ejecución. La sesión vive en una carpeta temporal que **se borra al terminar el script**, así que no queda nada en disco.
- También vale con `restore`: `python hevy_sync_garmin.py restore <id> --ask-password`.
- Iniciar sesión muy a menudo puede hacer que Garmin te frene un rato (error `429 Too Many Requests`). Si pasa, espera un poco antes de volver a intentarlo.

### Pasar de la A a la B: borrar la sesión guardada

```bash
python hevy_sync_garmin.py logout
```

- `logout` (*cerrar sesión*) borra `~/hevy-sync-garmin/tokens`. A partir de ahí, usa `--ask-password`, o vuelve a ejecutar `login` para volver a la opción A.
- Si menciona una carpeta `~/.garminconnect`, es la carpeta de tokens por defecto de la librería de Garmin, quizá de otras herramientas. Bórrala también (`rm -r ~/.garminconnect`) si no la usas para nada más.

---

## Parte 4 — Revisar tus ejercicios

### 4.1 Exportar el CSV de Hevy

En la app de Hevy: **Perfil → Ajustes → Exportar e importar datos → Exportar entrenamientos**. Lleva el archivo a tu carpeta de **descargas** de Linux (`~/Descargas` o `~/Downloads`, según cómo esté configurado tu escritorio): por correo, Google Drive o desde la web de Hevy en el navegador. El script coge automáticamente el CSV de Hevy más reciente de esa carpeta.

Comprueba que está:

```bash
ls -l ~/Descargas/*.csv ~/Downloads/*.csv 2>/dev/null
```

- Lista los CSV de las dos carpetas posibles. `2>/dev/null` oculta el aviso de la carpeta que no exista.

El entrenamiento también debe estar grabado en el reloj como **Entrenamiento de fuerza** y haber empezado como mucho 90 minutos antes o después que en Hevy.

### 4.2 Ver cómo se traduce cada ejercicio

```bash
python hevy_sync_garmin.py map
```

- `map` (*mapear*) descarga el catálogo de ejercicios de Garmin y muestra qué ejercicio de Garmin se ha elegido para cada uno de Hevy. La columna **HOW** (*cómo*) dice cómo se decidió:
  - `manual`: de tu archivo de mapeo.
  - `automatic (0.xx)` (*automático*): por parecido con el catálogo (1.0 o más es muy buena coincidencia).
  - `category only` (*solo la categoría*): solo encontró el grupo muscular.
  - `fallback` (*comodín*): no encontró nada; va a `TOTAL_BODY`.
- No se conecta a tu cuenta de Garmin ni cambia nada.

### 4.3 Corregir los ejercicios personalizados

La traducción automática busca **palabras en inglés** (*bench*, *press*, *curl*...). Funciona bien con los ejercicios propios de Hevy, pero no con los que creas tú en Hevy, sobre todo si les pusiste nombre en español. Esos se corrigen una sola vez, en un archivo de mapeo.

**Cuáles corregir:** todos los `fallback` y `category only`. Revisa también los `automatic`: por ejemplo, un ejercicio de máquina puede emparejarse con uno de goma.

**1. Buscar el nombre correcto en Garmin**

```bash
python hevy_sync_garmin.py search cat camel
python hevy_sync_garmin.py search bench press
```

- `search` (*buscar*) lista todas las entradas del catálogo que contienen todas las palabras que le des, con el formato `CATEGORIA/EJERCICIO`. Usa palabras en inglés y cortas (`curl` mejor que `curls`).
- Si no hay ninguna exacta, la categoría sola (por ejemplo `WARM_UP` o `BENCH_PRESS`) también vale.

**2. Escribirlo en tu archivo de mapeo**

La primera vez, parte de la plantilla que genera `map`:

```bash
cp ~/hevy-sync-garmin/suggested_mapping.json ~/hevy-sync-garmin/custom_mapping.json
nano ~/hevy-sync-garmin/custom_mapping.json
```

- `cp` copia el mapeo sugerido como tu mapeo personal. Hazlo solo una vez: después, edita directamente `custom_mapping.json`, o sobrescribirás tus correcciones.
- `nano` lo abre para editarlo. Guarda con **Ctrl+O** e Intro, y sal con **Ctrl+X**.

Cada línea es `"nombre en Hevy": "CATEGORIA/EJERCICIO"`:

```json
{
  "Estiramiento gato camello": "WARM_UP/CAT_CAMEL",
  "Rotacion de raquis": "WARM_UP/THORACIC_ROTATION",
  "Chest Press (Machine)": "BENCH_PRESS"
}
```

- El nombre de la izquierda tiene que ser **exactamente** el de Hevy: mayúsculas, tildes y espacios incluidos. Cópialo de `suggested_mapping.json`, no de la tabla de `map`, que corta los nombres largos.

**3. Comprobarlo**

Ejecuta otra vez `map`. Los ejercicios corregidos deben salir como `manual`. Si alguno dice `manual (NOT in Garmin's catalog!)` (*no está en el catálogo de Garmin*), el nombre de la derecha tiene una errata: vuelve a buscarlo con `search`.

Cuando más adelante crees un ejercicio nuevo en Hevy, repite estos pasos solo para ese ejercicio.

---

## Parte 5 — Sincronizar

### 5.1 Simulacro (no cambia nada)

```bash
python hevy_sync_garmin.py sync
```

- `sync` (*sincronizar*) empareja cada entrenamiento de Hevy de los últimos 14 días con una actividad del reloj y enseña qué series escribiría y en qué modo:
  - `fill` (*rellenar*): el reloj contó las mismas series que Hevy, así que se conservan sus tiempos.
  - `replace` (*reemplazar*): no coinciden, así que las series de Hevy se reparten por igual a lo largo de la sesión.
- **No toca Garmin.** Revisa que cada entreno se empareja con la actividad correcta. Para probar con uno solo, limita los días: `python hevy_sync_garmin.py sync --days 2`.

### 5.2 Escribir de verdad

```bash
python hevy_sync_garmin.py sync --apply --days 2
```

- `--apply` (*aplicar*) hace lo mismo que el simulacro, pero esta vez guarda una copia de seguridad en `~/hevy-sync-garmin/backups/`, escribe las series en Garmin y vuelve a leer la actividad para comprobarlo.
- Empieza con `--days 2` (*días*) para tocar una sola actividad en la primera prueba.
- Si todo va bien, verás `✓ Written and verified` (*escrito y comprobado*).
- Abre la actividad en Garmin Connect (web o app) y comprueba ejercicios, repeticiones y peso. Garmin muestra los nombres de los ejercicios en el idioma de tu cuenta.
- Con la opción B, añade `--ask-password`: `python hevy_sync_garmin.py sync --apply --ask-password`.

### 5.3 Si algo sale mal: deshacer

```bash
python hevy_sync_garmin.py restore 1234567890
```

- `restore` (*restaurar*): cambia el número por el id de la actividad (sale en la salida del script y en la URL de Garmin Connect). Vuelve a escribir las series originales desde la copia más antigua de `backups/` y quita la actividad de `state.json` para que se pueda volver a sincronizar.

---

## Parte 6 — Automatizar con cron (opcional)

Solo con la **opción A (sesión guardada)** y cuando la parte 5 haya ido bien.

```bash
crontab -e
```

- Abre tu lista de tareas programadas (*crontab*). La primera vez te preguntará qué editor usar: elige `nano`.

Añade al final esta línea, guarda (**Ctrl+O**, Intro) y sal (**Ctrl+X**):

```
0 */3 * * * $HOME/proyectos/hevy-sync-garmin/.venv/bin/python $HOME/proyectos/hevy-sync-garmin/hevy_sync_garmin.py sync --apply >/dev/null 2>&1
```

- `0 */3 * * *`: en el minuto 0, cada 3 horas, todos los días.
- `.venv/bin/python`: usa directamente el Python del entorno virtual, así que no hace falta activarlo.
- `sync --apply`: sincroniza y escribe.
- `>/dev/null 2>&1`: descarta lo que saldría por pantalla, porque ya queda todo en `~/hevy-sync-garmin/sync.log`.
- Si clonaste el repositorio en otro sitio, cambia las dos rutas. Linux distingue mayúsculas: `~/Proyectos` y `~/proyectos` son carpetas distintas.

Para comprobarlo:

```bash
crontab -l
tail -n 20 ~/hevy-sync-garmin/sync.log
```

- `crontab -l` muestra tus tareas programadas.
- `tail -n 20` enseña las 20 últimas líneas del registro. Si el token caduca, aquí verás `No valid session` (*no hay sesión válida*): repite `python hevy_sync_garmin.py login`.

**Ojo:** cron no puede exportar el CSV de Hevy por ti. Después de entrenar tienes que exportarlo y dejarlo en la carpeta de descargas; cron se encarga del resto. Los entrenamientos ya sincronizados se apuntan en `state.json` y no se repiten.

---

## Parte 7 — Mantenerlo al día

**Para recibir la última versión:**

```bash
cd ~/proyectos/hevy-sync-garmin
git pull
source .venv/bin/activate
pip install --upgrade -r requirements.txt
```

- `git pull` descarga los cambios desde GitHub. Tus datos de `~/hevy-sync-garmin` (token, copias, `state.json`, mapeo) están fuera del repositorio y no se tocan.
- La última línea actualiza `garminconnect`, por si Garmin cambia algo y la librería lo corrige.

**Si cambias el código** (y el repositorio es tuyo):

```bash
git status
git add .
git commit -m "Qué he cambiado"
git push
```

- `git status`: qué ha cambiado (revísalo antes de seguir). `git add .`: prepara los cambios. `git commit`: los guarda con un mensaje. `git push`: los sube a GitHub.

---

## Problemas frecuentes

| Mensaje | Significa | Qué hacer |
|---|---|---|
| `externally-managed-environment` (al usar pip) | El sistema no deja instalar en su Python | Activa el entorno virtual: `source .venv/bin/activate`. |
| `No valid session` | No hay sesión válida | Ejecuta `python hevy_sync_garmin.py login` otra vez, o añade `--ask-password`. |
| `--ask-password needs a terminal` | `--ask-password` necesita una terminal | No se puede usar desde cron. Para cron, usa la sesión guardada (opción A). |
| `429 Too Many Requests` (al iniciar sesión) | Demasiadas peticiones | Garmin está limitando los inicios de sesión. Espera un rato; con la opción B, inicia sesión menos a menudo o pasa a la opción A. |
| `Missing library` | Falta la librería | Activa el entorno virtual e instala: `pip install -r requirements.txt`. |
| `Can't find any Hevy CSV` | No encuentro ningún CSV de Hevy | El CSV no está en la carpeta de descargas. Muévelo ahí o usa `--csv ~/ruta/archivo.csv`. |
| `no strength activity from the watch within ±90 min. Skipped.` | No hay actividad de fuerza del reloj a ±90 min; se omite | El reloj no grabó «Entrenamiento de fuerza» a esa hora, o la actividad aún no se ha sincronizado con Garmin Connect. |
| `Can't understand the date` | No entiendo la fecha | Hevy exportó la fecha en un formato nuevo (por ejemplo, meses en un idioma que no es inglés ni español): hay que añadirlo al script. |
| `✓ Written and verified` | Escrito y comprobado | Todo bien. |
| `⚠ Garmin answered, but the check failed` | Garmin respondió, pero la comprobación falló | Revisa la actividad en Garmin Connect y, si está mal, usa `restore <id>`. |
| `ERROR while writing` | Error al escribir | No se ha cambiado nada; la copia está en `backups`. |
