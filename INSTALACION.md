# Instrucciones de montaje de hevy-sync-garmin (Linux)

Guía paso a paso para instalar y usar el script en Linux. Los comandos están probados en Kali y valen igual para Debian, Ubuntu y derivadas.

El orden es: **1)** preparar el sistema, **2)** descargar e instalar, **3)** iniciar sesión en Garmin, **4)** primera prueba, **5)** automatizar (opcional) y **6)** mantenerlo al día.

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

- `git clone` descarga el repositorio en `~/proyectos/hevy-sync-garmin`. Puedes elegir otra carpeta, pero no uses `~/hevy-sync-garmin`: esa es la carpeta donde el script guarda sus datos (token, copias, registro), y conviene mantenerlas separadas.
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

## Parte 3 — Iniciar sesión en Garmin (una sola vez)

```bash
python hevy_sync_garmin.py login
```

- Te pide el email y la contraseña de Garmin. La contraseña no se ve al escribir y **no se guarda**. Si tienes verificación en dos pasos, te pedirá el código MFA.
- Guarda un **token de sesión** en `~/hevy-sync-garmin/tokens`. Ese token da acceso a tu cuenta: no lo compartas.
- Si va bien, verás `Logged in as Tu Nombre` (*sesión iniciada como...*).

---

## Parte 4 — Primera prueba

### 4.1 Exportar el CSV de Hevy

En la app de Hevy: **Perfil → Ajustes → Exportar e importar datos → Exportar entrenamientos**. Lleva el archivo a tu carpeta de **descargas** de Linux (`~/Descargas` o `~/Downloads`, según cómo esté configurado tu escritorio): por correo, Google Drive o desde la web de Hevy en el navegador. El script coge automáticamente el CSV de Hevy más reciente de esa carpeta.

Comprueba que está:

```bash
ls -l ~/Descargas/*.csv ~/Downloads/*.csv 2>/dev/null
```

- Lista los CSV de las dos carpetas posibles. `2>/dev/null` oculta el aviso de la carpeta que no exista.

Requisito: el entrenamiento también debe estar grabado en el reloj como **Entrenamiento de fuerza** y haber empezado como mucho 90 minutos antes o después que en Hevy.

### 4.2 Revisar cómo se traducen los ejercicios

```bash
python hevy_sync_garmin.py map
```

- Descarga el catálogo de ejercicios de Garmin y muestra a qué ejercicio de Garmin corresponde cada uno de Hevy. La columna **HOW** (*cómo*) dice cómo lo decidió: `manual` (tu archivo de mapeo), `automatic` (*automático*), `category only` (*solo la categoría*) o `fallback` (*comodín*: no encontró nada).
- Si alguno está mal, copia la plantilla que acaba de generar y edítala:

```bash
cp ~/hevy-sync-garmin/suggested_mapping.json ~/hevy-sync-garmin/custom_mapping.json
nano ~/hevy-sync-garmin/custom_mapping.json
```

- `cp` copia el mapeo sugerido como tu mapeo personal.
- `nano` lo abre para editarlo. Cambia el valor de cada ejercicio con el formato `CATEGORIA/EJERCICIO` (o solo `CATEGORIA`). Guarda con **Ctrl+O** e Intro, y sal con **Ctrl+X**.
- Para encontrar el nombre válido de Garmin, usa `python hevy_sync_garmin.py search <palabras>` (*buscar*), por ejemplo `search cat camel`. Vuelve a ejecutar `map` hasta que todo te cuadre: los corregidos deben salir como `manual`.
- Guía completa, con ejemplos, en la sección **Ejercicios personalizados** del [README](README.md#ejercicios-personalizados-y-corregir-la-traducción).

### 4.3 Simulacro (no cambia nada)

```bash
python hevy_sync_garmin.py sync
```

- Busca cada entrenamiento de Hevy de los últimos 14 días, le asigna una actividad del reloj y enseña qué series escribiría y en qué modo: `fill` (*rellenar*: el reloj contó las mismas series que Hevy y se conservan sus tiempos) o `replace` (*reemplazar*: se reparten las series de Hevy por la sesión). **No toca Garmin**.
- Revisa que cada entreno se empareja con la actividad correcta. Para probar con uno solo, limita los días: `python hevy_sync_garmin.py sync --days 2`.

### 4.4 Escribir de verdad

```bash
python hevy_sync_garmin.py sync --apply --days 2
```

- Igual que el simulacro, pero esta vez guarda una copia de seguridad en `~/hevy-sync-garmin/backups/`, escribe las series en Garmin y vuelve a leer la actividad para comprobarlo.
- Empieza con `--days 2` para tocar una sola actividad en la primera prueba.
- Si todo va bien, verás `✓ Written and verified` (*escrito y comprobado*).
- Abre la actividad en Garmin Connect (web o app) y comprueba ejercicios, repeticiones y peso. Garmin muestra los nombres de los ejercicios en el idioma de tu cuenta.

### 4.5 Si algo sale mal: deshacer

```bash
python hevy_sync_garmin.py restore 1234567890
```

- Cambia el número por el id de la actividad (sale en la salida del script y en la URL de Garmin Connect). Recupera las series originales desde la copia más antigua de `backups/` y quita la actividad de `state.json` para que se pueda volver a sincronizar.

---

## Parte 5 — Automatizar con cron (opcional)

Solo cuando la parte 4 haya ido bien.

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

Para comprobarlo:

```bash
crontab -l
tail -n 20 ~/hevy-sync-garmin/sync.log
```

- `crontab -l` muestra tus tareas programadas.
- `tail -n 20` enseña las 20 últimas líneas del registro. Si el token caduca, aquí verás `No valid session`: repite `python hevy_sync_garmin.py login`.

**Ojo:** cron no puede descargar el CSV de Hevy por ti. Después de entrenar tienes que exportarlo y dejarlo en la carpeta de descargas; cron se encarga del resto. Los entrenamientos ya sincronizados se apuntan en `state.json` y no se repiten.

---

## Parte 6 — Mantenerlo al día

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

El script escribe sus mensajes en inglés. Estos son los más habituales:

| Mensaje | Significa | Qué hacer |
|---|---|---|
| `externally-managed-environment` (al usar pip) | El sistema no deja instalar en su Python | Activa el entorno virtual: `source .venv/bin/activate`. |
| `No valid session` | No hay sesión válida | Ejecuta `python hevy_sync_garmin.py login` otra vez. |
| `Missing library` | Falta la librería | Activa el entorno virtual e instala: `pip install -r requirements.txt`. |
| `Can't find any Hevy CSV` | No encuentro ningún CSV de Hevy | El CSV no está en la carpeta de descargas. Muévelo ahí o usa `--csv ~/ruta/archivo.csv`. |
| `no strength activity from the watch within ±90 min. Skipped.` | No hay actividad de fuerza del reloj a ±90 min; se omite | El reloj no grabó «Entrenamiento de fuerza» a esa hora, o la actividad aún no se ha sincronizado con Garmin Connect. |
| `Can't understand the date` | No entiendo la fecha | Hevy exportó la fecha en un formato nuevo: hay que añadirlo al script. |
| `✓ Written and verified` | Escrito y comprobado | Todo bien. |
| `⚠ Garmin answered, but the check failed` | Garmin respondió, pero la comprobación falló | Revisa la actividad en Garmin Connect y, si está mal, usa `restore <id>`. |
| `ERROR while writing` | Error al escribir | No se ha cambiado nada; la copia está en `backups`. |
| `Renamed .../hevy_a_garmin -> .../hevy-sync-garmin` y `Renamed estado.json -> state.json` | Carpeta y archivos renombrados | Solo sale una vez si venías de la versión anterior (`hevy_a_garmin`): tus datos se conservan con los nombres nuevos. |
