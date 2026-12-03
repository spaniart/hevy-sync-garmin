# hevy-sync-garmin

**Español** | [English](README.en.md)

Copia las series de tus entrenamientos de **Hevy** (ejercicio, repeticiones y peso) a la actividad de **Fuerza** que grabó tu reloj **Garmin**, sin crear actividades duplicadas y conservando el pulso, las calorías y la carga de entrenamiento.

No necesita Hevy Pro: usa el CSV que exporta la app gratuita.

Funciona en **Linux** con Python 3.12 o superior.

## Cómo funciona

1. Exportas el CSV desde Hevy (Perfil → Ajustes → Exportar e importar datos → Exportar entrenamientos) y lo guardas en tu carpeta de descargas.
2. El script agrupa las series por entrenamiento.
3. Busca en Garmin Connect la actividad de fuerza que empezó cerca de esa hora (±90 min).
4. Guarda una copia de las series del reloj y escribe encima las de Hevy, usando el mismo servicio que la pantalla «Editar series» de Garmin Connect.
5. Vuelve a leer la actividad para comprobar que se guardó bien.

## Instalación

```bash
git clone https://github.com/spaniart/hevy-sync-garmin.git ~/proyectos/hevy-sync-garmin
cd ~/proyectos/hevy-sync-garmin
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python hevy_sync_garmin.py login
```

El entorno virtual (`.venv`) separa las librerías del Python del sistema, que muchas distribuciones (Debian, Ubuntu, Kali...) no dejan modificar con `pip`. Actívalo con `source .venv/bin/activate` cada vez que abras una terminal nueva.

La contraseña de Garmin no se guarda; solo un token de sesión en `~/hevy-sync-garmin/tokens`.

¿Lo usabas con su nombre anterior, `hevy_a_garmin`? La primera vez que lo ejecutes, el script mueve tu carpeta de datos `~/hevy_a_garmin` a `~/hevy-sync-garmin` y renombra sus archivos: no pierdes nada.

Guía paso a paso: [INSTALACION.md](INSTALACION.md).

## Uso

El script está en inglés. Esto es lo que significa cada orden:

| Orden | Significa | Qué hace |
|---|---|---|
| `python hevy_sync_garmin.py login` | iniciar sesión | Conecta con tu cuenta de Garmin Connect (solo la primera vez) |
| `python hevy_sync_garmin.py map` | mapear | Muestra cómo se traduce cada ejercicio de Hevy al catálogo de Garmin |
| `python hevy_sync_garmin.py search <palabras>` | buscar | Busca un nombre de ejercicio en el catálogo de Garmin |
| `python hevy_sync_garmin.py sync` | sincronizar | Simulacro: enseña qué haría, sin cambiar nada |
| `python hevy_sync_garmin.py sync --apply` | sincronizar, aplicando | Escribe las series en Garmin |
| `python hevy_sync_garmin.py restore <id>` | restaurar | Deshace los cambios en una actividad |

Opciones: `--csv RUTA` para indicar el archivo (por defecto, el CSV de Hevy más reciente de tu carpeta de descargas, `~/Descargas` o `~/Downloads` según tu escritorio) y `--days N` (*días*) para limitar a los últimos N días (por defecto, 14).

Las órdenes de la primera versión, en español, siguen funcionando: `mapeo`, `sincronizar`, `--aplicar`, `--dias`, `buscar` y `restaurar`.

En pantalla, la columna **HOW** (*cómo*) de `map` indica cómo se decidió cada ejercicio: `manual` (tu archivo de mapeo), `automatic` (*automático*, por parecido con el catálogo), `category only` (*solo la categoría*) o `fallback` (*comodín*: no encontró nada). En `sync`, **DRY RUN** es el simulacro, **APPLY** la escritura de verdad, y los modos son `fill` (*rellenar*: conserva los tiempos del reloj) y `replace` (*reemplazar*: reparte las series por la sesión).

### Ejercicios personalizados (y corregir la traducción)

El script traduce cada ejercicio de Hevy al catálogo de Garmin buscando palabras en inglés (*bench*, *press*, *curl*...). Funciona bien con los ejercicios propios de Hevy, pero **no con los que creas tú** en Hevy, sobre todo si les pusiste nombre en español: esos acaban como `fallback` (*comodín*, `TOTAL_BODY`). Se corrigen una sola vez en un archivo de mapeo y, a partir de ahí, se copian siempre bien.

**1. Ver qué ejercicios hay que corregir**

```bash
python hevy_sync_garmin.py map
```

Mira la columna **HOW** (*cómo*). Hay que corregir los `fallback` (*comodín*: no encontró nada) y los `category only` (*solo la categoría*: solo acertó el grupo muscular). Un `automatic` (*automático*) también puede fallar (por ejemplo, un ejercicio de máquina emparejado con uno de goma), así que revísalos también.

**2. Buscar el nombre correcto en Garmin**

```bash
python hevy_sync_garmin.py search cat camel
python hevy_sync_garmin.py search bench press
```

`search` (*buscar*) lista todas las entradas del catálogo de Garmin que contienen todas las palabras que le des, con el formato `CATEGORIA/EJERCICIO`. Usa palabras en inglés y cortas (`curl` mejor que `curls`). Si no hay ninguna exacta, la categoría sola (por ejemplo `WARM_UP` o `BENCH_PRESS`) también vale.

**3. Escribirlo en tu archivo de mapeo**

La primera vez, parte de la plantilla que genera `map`:

```bash
cp ~/hevy-sync-garmin/suggested_mapping.json ~/hevy-sync-garmin/custom_mapping.json
nano ~/hevy-sync-garmin/custom_mapping.json
```

- `cp` copia el mapeo sugerido como tu mapeo personal.
- `nano` lo abre para editarlo.

Cada línea es `"nombre en Hevy": "CATEGORIA/EJERCICIO"`:

```json
{
  "Estiramiento gato camello": "WARM_UP/CAT_CAMEL",
  "Rotacion de raquis": "WARM_UP/THORACIC_ROTATION",
  "Chest Press (Machine)": "BENCH_PRESS"
}
```

- El nombre de la izquierda tiene que ser **exactamente** el de Hevy: mayúsculas, tildes y espacios incluidos. Cópialo de `suggested_mapping.json`, no de la tabla de `map`, que corta los nombres largos.
- Guarda con **Ctrl+O** e Intro, y sal con **Ctrl+X**.

**4. Comprobarlo**

Ejecuta otra vez `map`. Los ejercicios corregidos deben salir como `manual`. Si alguno dice `manual (NOT in Garmin's catalog!)` (*no está en el catálogo de Garmin*), el nombre de la derecha tiene una errata: vuelve a buscarlo con `search`.

Cuando más adelante crees un ejercicio nuevo en Hevy, repite estos pasos solo para ese ejercicio: basta con añadir una línea a `custom_mapping.json`.

### Automatizar con cron

```bash
crontab -e
```

y añade esta línea (cambia la ruta si lo clonaste en otro sitio):

```
0 */3 * * * $HOME/proyectos/hevy-sync-garmin/.venv/bin/python $HOME/proyectos/hevy-sync-garmin/hevy_sync_garmin.py sync --apply >/dev/null 2>&1
```

Se ejecuta cada 3 horas con el Python del entorno virtual (no hace falta activarlo) y deja lo que hace en `~/hevy-sync-garmin/sync.log` (*registro*). El CSV de Hevy hay que seguir exportándolo a mano a la carpeta de descargas.

## Idiomas y limitaciones

**Idiomas:** funciona con Hevy y Garmin Connect en inglés o en español, en cualquier combinación. Las columnas del CSV siempre están en inglés, Hevy exporta sus ejercicios propios con el nombre en inglés, y el script envía a Garmin *códigos* de ejercicio, que Garmin Connect muestra en el idioma de tu cuenta.

**Limitaciones conocidas:**

- **Ejercicios personalizados** (los que creas tú en Hevy): solo se emparejan solos si su nombre usa palabras en inglés. Si no, necesitan una línea en `custom_mapping.json` (ver [Ejercicios personalizados](#ejercicios-personalizados-y-corregir-la-traducción)).
- **Fechas:** solo se leen con los meses en inglés o en español. Un CSV con los meses en otro idioma fallará con `Can't understand the date` (*no entiendo la fecha*).
- **El catálogo de Garmin no lo tiene todo.** Algunos ejercicios no tienen equivalente (por ejemplo, el press de pecho en máquina): usa solo la categoría.
- **Cardio dentro de un entreno de fuerza** (carrera, remo...): se escribe en Garmin, pero puede que Garmin Connect no lo muestre en la lista de series. Graba el cardio como una actividad aparte en el reloj.
- **Los tiempos de cada serie** solo se conservan si el reloj contó las mismas series que Hevy (modo `fill`, *rellenar*). Si no, las series se reparten por igual a lo largo de la sesión (modo `replace`, *reemplazar*).

## Seguridad

- La carpeta `~/hevy-sync-garmin/tokens` da acceso a tu cuenta de Garmin: no la compartas nunca. Está fuera del repositorio y, aun así, `.gitignore` la bloquea.
- Antes de cada escritura se guarda una copia en `~/hevy-sync-garmin/backups/`, y `restore` la recupera.

## Diferencias con hevy2garmin

[hevy2garmin](https://github.com/drkostas/hevy2garmin), de drkostas, es el proyecto de referencia para pasar entrenamientos de Hevy a Garmin. Es mucho más completo, pero tiene otros requisitos. Esta tabla resume las diferencias según su documentación (diciembre de 2026):

| | hevy2garmin | hevy-sync-garmin |
|---|---|---|
| **Datos de Hevy** | API oficial de Hevy: necesita **Hevy Pro** | CSV que exporta la app **gratuita** |
| **Qué hace en Garmin** | Por defecto **crea una actividad nueva** (archivo FIT). Fusionar con la actividad del reloj es opcional y una de sus estrategias sustituye la actividad del reloj por otra | **Nunca crea ni borra actividades**: solo escribe las series dentro de la actividad de fuerza que grabó el reloj |
| **Pulso y calorías** | Calcula las calorías con una fórmula y puede añadir el pulso del reloj | Los del reloj, sin tocar (también el efecto de entrenamiento) |
| **Emparejar con el reloj** | Solapamiento en el tiempo de al menos el 70 % | Hora de inicio a ±90 minutos |
| **Automatización** | Sincroniza sola (Vercel, GitHub Actions, cron, Docker) | Manual: exportas el CSV y ejecutas el script (o lo programas con cron) |
| **Instalación** | Paquete de Python y de npm, panel web (Next.js) y base de datos para la versión en la nube | Un solo archivo de Python y dos librerías |
| **Ejercicios** | Más de 433 equivalencias ya preparadas | Traducción automática contra el catálogo de Garmin + `custom_mapping.json` para corregirla |
| **Seguridad al escribir** | Modo `--dry-run` | Simulacro por defecto, copia de seguridad antes de cada escritura, comprobación posterior y orden `restore` |

**¿Cuál usar?**

- **hevy2garmin** si tienes Hevy Pro y quieres que todo se sincronice solo, sin tocar nada.
- **hevy-sync-garmin** si usas Hevy gratis, grabas siempre el entrenamiento con el reloj y quieres conservar intacta esa actividad (pulso, calorías y carga de entrenamiento) con un script pequeño que puedes leer de principio a fin.

## Créditos

Código propio, inspirado en las ideas de estos proyectos:

- [hevy2garmin](https://github.com/drkostas/hevy2garmin): sincroniza Hevy con Garmin Connect a partir de la API de Hevy (requiere Hevy Pro), creando actividades nuevas o mejorando las del reloj.
- [strong-garmin-sync](https://github.com/3stacks/strong-garmin-sync): el mismo enfoque para la app Strong.
- [python-garminconnect](https://github.com/cyberjunky/python-garminconnect): la librería que usamos para conectar con Garmin Connect.

## Aviso

Usa la API **no oficial** de Garmin Connect a través de [python-garminconnect](https://github.com/cyberjunky/python-garminconnect). Garmin puede cambiarla sin aviso. Proyecto personal sin relación con Hevy ni con Garmin.
