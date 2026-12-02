# Instrucciones de montaje de hevy_a_garmin

Hay dos máquinas y cada una tiene su papel:

- **Linux**: aquí está el repositorio de GitHub (se crea, se sube y se actualiza desde aquí).
- **Windows**: aquí se ejecuta el script (y la tarea programada).

El orden es: **1)** publicar el repositorio desde Linux, **2)** descargarlo e instalarlo en Windows, **3)** primera prueba real, **4)** automatizar.

---

## Parte 1 — Publicar el repositorio en GitHub (Linux)

### 1.1 Instalar git y gh

```bash
sudo apt update
sudo apt install git gh
```

- `sudo apt update`: actualiza la lista de paquetes disponibles (no instala nada).
- `sudo apt install git gh`: instala **git** (control de versiones) y **gh** (la herramienta oficial de GitHub para la terminal). Si tu distribución no trae `gh`, sigue las instrucciones de https://cli.github.com.

### 1.2 Decirle a git quién eres (solo la primera vez)

```bash
git config --global user.name "Tu Nombre"
git config --global user.email "tu-email@ejemplo.com"
```

- Cada commit lleva un autor; estas dos órdenes lo guardan para todos tus repositorios (`--global`). Usa el email de tu cuenta de GitHub (o el `...@users.noreply.github.com` si no quieres que se vea el tuyo).

### 1.3 Iniciar sesión en GitHub

```bash
gh auth login
```

- Abre un asistente: elige **GitHub.com**, protocolo **HTTPS**, responde **Yes** a usar tus credenciales con git, y **Login with a web browser**. Te da un código, lo pegas en el navegador y listo. Desde ese momento `git push` funciona sin pedir contraseña.

### 1.4 Crear la carpeta del proyecto con los archivos

```bash
mkdir -p ~/proyectos/hevy_a_garmin
cd ~/proyectos/hevy_a_garmin
```

- `mkdir -p`: crea la carpeta (y las intermedias si faltan; no da error si ya existe).
- `cd`: entra en ella.

Copia dentro los 5 archivos: `hevy_a_garmin.py`, `requirements.txt`, `README.md`, `.gitignore` y `INSTALACION.md` (este documento). `CONTEXTO_PROYECTO.md` es opcional.

Comprueba que están (el `-a` muestra también los ocultos, como `.gitignore`):

```bash
ls -a
```

### 1.5 Convertir la carpeta en repositorio y revisar qué se va a subir

```bash
git init -b main
git add .
git status
```

- `git init -b main`: crea el repositorio (la carpeta oculta `.git`) con la rama principal llamada `main`.
- `git add .`: prepara todos los archivos para el commit, **excepto** los que excluye `.gitignore` (tokens, copias, CSV...).
- `git status`: lista lo que entrará en el commit. **Revísalo**: solo deben salir los archivos del 1.4. Si aparece un `.csv`, una carpeta `tokens/` o `backups/`, para y avísame.

### 1.6 Primer commit

```bash
git commit -m "Primera versión de hevy_a_garmin"
```

- Guarda una «foto» de los archivos preparados, con ese mensaje. De momento solo existe en tu ordenador.

### 1.7 Crear el repositorio en GitHub y subirlo

```bash
gh repo create hevy_a_garmin --public --source=. --remote=origin --push
```

- `gh repo create hevy_a_garmin`: crea el repositorio en tu cuenta de GitHub.
- `--public`: visible para todos. Usa `--private` si prefieres que solo lo veas tú.
- `--source=.`: usa la carpeta actual como origen.
- `--remote=origin`: la conecta con GitHub bajo el nombre habitual `origin`.
- `--push`: sube el commit en el mismo paso.

Para verlo en el navegador: `gh repo view --web`.

---

## Parte 2 — Instalar en Windows

Todo en **PowerShell** (botón Inicio → escribe «PowerShell»), salvo donde se diga lo contrario.

### 2.1 Instalar Python y Git

```powershell
winget install -e --id Python.Python.3.12
winget install -e --id Git.Git
```

- `winget` es el instalador de programas de Windows. `-e --id` instala exactamente ese paquete.
- Python 3.12 o superior es obligatorio (lo exige `garminconnect`). Git hace falta para descargar el repositorio y actualizarlo.

**Cierra PowerShell y ábrelo de nuevo** para que reconozca los programas nuevos, y comprueba:

```powershell
python --version
git --version
```

- Deben mostrar `Python 3.12.x` (o superior) y una versión de git. Si `python` abre la Microsoft Store, ve a *Configuración → Aplicaciones → Configuración avanzada de aplicaciones → Alias de ejecución de aplicaciones* y desactiva `python.exe` y `python3.exe`.

### 2.2 Descargar el repositorio

```powershell
git clone https://github.com/TU_USUARIO/hevy_a_garmin.git "$env:USERPROFILE\hevy_a_garmin"
cd "$env:USERPROFILE\hevy_a_garmin"
```

- `git clone`: descarga el repositorio en `C:\Users\<tú>\hevy_a_garmin`. Cambia `TU_USUARIO` por tu usuario de GitHub. Si el repositorio es privado, se abrirá el navegador para que inicies sesión.
- `$env:USERPROFILE` es tu carpeta de usuario. Usamos esa ruta porque es **la misma carpeta donde el script guarda sus datos** (tokens, copias, registro) y la que usa la tarea programada. El `.gitignore` evita que esos datos acaben en git.
- Si la carpeta ya existe (por ejemplo, de una prueba anterior), `git clone` fallará: renómbrala antes.

### 2.3 Instalar las librerías

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

- La primera actualiza `pip` (el instalador de librerías de Python).
- La segunda instala lo que dice `requirements.txt`: `garminconnect` (conexión con Garmin) y `curl_cffi` (hace que las peticiones parezcan de Chrome).

### 2.4 Iniciar sesión en Garmin (una sola vez)

```powershell
python hevy_a_garmin.py login
```

- Te pide email y contraseña de Garmin (la contraseña no se ve al escribir y **no se guarda**). Si tienes verificación en dos pasos, te pedirá el código MFA.
- Guarda un **token de sesión** en `hevy_a_garmin\tokens`. Ese token da acceso a tu cuenta: no lo compartas ni lo subas (ya está en `.gitignore`).

---

## Parte 3 — Primera prueba real

### 3.1 Exportar el CSV de Hevy

En la app de Hevy: **Perfil → Ajustes → Exportar e importar datos → Exportar entrenamientos**. Lleva el archivo a la carpeta **Descargas** del PC con Windows (por correo, OneDrive, Drive...). El script coge automáticamente el CSV de Hevy más reciente de Descargas.

Requisito: el entrenamiento también debe estar grabado en el reloj como **Entrenamiento de fuerza**, y haber empezado como mucho 90 minutos antes o después que en Hevy.

### 3.2 Revisar cómo se traducen los ejercicios

```powershell
python hevy_a_garmin.py mapeo
```

- Descarga el catálogo de ejercicios de Garmin y muestra a qué ejercicio de Garmin corresponde cada uno de Hevy, y cómo lo decidió (`manual`, `automático`, `solo categoría` o `comodín`).
- Si alguno está mal: copia `mapeo_sugerido.json` como `mapeo_personal.json` (en la misma carpeta), ábrelo con el Bloc de notas y cambia el valor con el formato `CATEGORIA/EJERCICIO` (o solo `CATEGORIA`). Vuelve a ejecutar `mapeo` hasta que te guste.

```powershell
Copy-Item mapeo_sugerido.json mapeo_personal.json
notepad mapeo_personal.json
```

### 3.3 Simulacro (no cambia nada)

```powershell
python hevy_a_garmin.py sincronizar
```

- Busca cada entrenamiento de Hevy de los últimos 14 días, le asigna una actividad del reloj y enseña qué series escribiría y en qué modo (`rellenar` o `reemplazar`). **No toca Garmin**.
- Revisa que cada entreno se empareja con la actividad correcta. Para probar con uno solo, limita los días: `python hevy_a_garmin.py sincronizar --dias 2`.

### 3.4 Escribir de verdad

```powershell
python hevy_a_garmin.py sincronizar --aplicar --dias 2
```

- Igual que el simulacro, pero esta vez guarda una copia de seguridad en `backups\`, escribe las series en Garmin y vuelve a leer la actividad para comprobarlo.
- Empieza con `--dias 2` para tocar una sola actividad en la primera prueba.
- Abre la actividad en Garmin Connect (web o app) y comprueba ejercicios, repeticiones y peso. **Atención** si sale `⚠ ... Garmin no guardó el ejercicio`: es el riesgo conocido de que Garmin ignore el nombre del ejercicio en actividades del reloj.

### 3.5 Si algo sale mal: deshacer

```powershell
python hevy_a_garmin.py restaurar 1234567890
```

- Cambia el número por el id de la actividad (sale en el registro y en la URL de Garmin Connect). Recupera las series originales desde la copia más antigua de `backups\` y la quita de `estado.json` para que se pueda volver a sincronizar.

---

## Parte 4 — Automatizar con una tarea programada (Windows)

Solo cuando la parte 3 haya ido bien.

### 4.1 Averiguar la ruta de pythonw

```powershell
where.exe pythonw
```

- `pythonw` es Python **sin ventana** (para que la tarea no te abra una consola cada vez). Esta orden muestra su ruta completa; cópiala. (En PowerShell hay que escribir `where.exe`, porque `where` a secas es otra cosa.)

### 4.2 Crear la tarea

Esta orden, en **Símbolo del sistema** (`cmd`), no en PowerShell, porque así `%USERPROFILE%` y las comillas funcionan sin sorpresas. Sustituye la ruta de `pythonw` por la tuya:

```bat
schtasks /Create /SC HOURLY /MO 3 /TN "HevyAGarmin" /TR "\"C:\Users\TU_USUARIO\AppData\Local\Programs\Python\Python312\pythonw.exe\" \"%USERPROFILE%\hevy_a_garmin\hevy_a_garmin.py\" sincronizar --aplicar"
```

- `schtasks /Create`: crea una tarea en el Programador de tareas de Windows.
- `/SC HOURLY /MO 3`: se repite cada 3 horas.
- `/TN "HevyAGarmin"`: nombre de la tarea.
- `/TR "..."`: lo que ejecuta: pythonw + el script + `sincronizar --aplicar`. Los `\"` son comillas dentro de las comillas, por si tu ruta tiene espacios.
- Por defecto la tarea se ejecuta con tu usuario y solo cuando tienes la sesión de Windows iniciada.

### 4.3 Probarla y vigilarla

```bat
schtasks /Run /TN "HevyAGarmin"
schtasks /Query /TN "HevyAGarmin" /V /FO LIST
type "%USERPROFILE%\hevy_a_garmin\registro.log"
```

- `/Run`: la lanza ahora mismo, sin esperar 3 horas.
- `/Query ... /V /FO LIST`: muestra su estado y el resultado de la última ejecución (`0` = bien).
- `type registro.log`: como pythonw no tiene ventana, todo lo que hace queda en este archivo. Si el token caduca, aquí verás «No hay sesión válida»: repite `python hevy_a_garmin.py login`.

Para borrarla: `schtasks /Delete /TN "HevyAGarmin" /F` (`/F` = sin pedir confirmación).

**Ojo:** la tarea no puede descargar el CSV de Hevy por ti. Después de entrenar tienes que exportarlo y dejarlo en Descargas; la tarea se encarga del resto. Los entrenamientos ya sincronizados se apuntan en `estado.json` y no se repiten.

---

## Parte 5 — Mantener el proyecto al día

**Si cambias el código (en Linux):**

```bash
cd ~/proyectos/hevy_a_garmin
git status
git add .
git commit -m "Describe aquí el cambio"
git push
```

- `git status`: qué ha cambiado. `git add .`: prepara los cambios. `git commit`: los guarda con un mensaje. `git push`: los sube a GitHub.

**Para recibir los cambios en Windows:**

```powershell
cd "$env:USERPROFILE\hevy_a_garmin"
git pull
python -m pip install --upgrade -r requirements.txt
```

- `git pull`: descarga la última versión desde GitHub. Tus tokens, copias y `estado.json` no se tocan (están en `.gitignore`).
- La última línea actualiza `garminconnect`, por si Garmin cambia algo y la librería lo corrige.

---

## Problemas frecuentes

| Mensaje | Qué hacer |
|---|---|
| `No hay sesión válida` | Ejecuta `python hevy_a_garmin.py login` otra vez. |
| `Falta la librería` | `python -m pip install --upgrade garminconnect curl_cffi` |
| `No encuentro ningún CSV de Hevy` | El CSV no está en Descargas. Muévelo ahí o usa `--csv "C:\ruta\archivo.csv"`. |
| `no hay actividad de fuerza del reloj a ±90 min` | El reloj no grabó «Entrenamiento de fuerza» a esa hora, o la actividad aún no se ha sincronizado con Garmin Connect. |
| `No entiendo la fecha` | Hevy exportó la fecha en un formato nuevo: pásame una línea del CSV y lo añadimos. |
| `⚠ ... la comprobación falló` | Revisa la actividad en Garmin Connect y, si está mal, usa `restaurar <id>`. |
