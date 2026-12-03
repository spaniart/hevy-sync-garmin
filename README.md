# hevy_a_garmin

Copia las series de tus entrenamientos de **Hevy** (ejercicio, repeticiones y peso) a la actividad de **Fuerza** que grabó tu reloj **Garmin**, sin crear actividades duplicadas y conservando el pulso, las calorías y la carga de entrenamiento.

No necesita Hevy Pro: usa el CSV que exporta la app gratuita.

## Cómo funciona

1. Exportas el CSV desde Hevy (Perfil → Ajustes → Exportar e importar datos → Exportar entrenamientos).
2. El script agrupa las series por entrenamiento.
3. Busca en Garmin Connect la actividad de fuerza que empezó cerca de esa hora (±90 min).
4. Guarda una copia de las series del reloj y escribe encima las de Hevy, usando el mismo servicio que la pantalla «Editar series» de Garmin Connect.
5. Vuelve a leer la actividad para comprobar que se guardó bien.

## Instalación

Requiere Python 3.12 o superior.

```bash
python -m pip install -r requirements.txt
python hevy_a_garmin.py login
```

La contraseña no se guarda; solo un token de sesión en `~/hevy_a_garmin/tokens`.

## Uso

| Orden | Qué hace |
|---|---|
| `python hevy_a_garmin.py mapeo` | Muestra cómo se traduce cada ejercicio de Hevy al catálogo de Garmin |
| `python hevy_a_garmin.py sincronizar` | Simulacro: enseña qué haría, sin cambiar nada |
| `python hevy_a_garmin.py sincronizar --aplicar` | Escribe las series en Garmin |
| `python hevy_a_garmin.py restaurar <id>` | Deshace los cambios en una actividad |

Opciones: `--csv RUTA` para indicar el archivo (por defecto, el CSV de Hevy más reciente de Descargas) y `--dias N` para limitar a los últimos N días (por defecto, 14).

### Corregir la traducción de ejercicios

`mapeo` genera `~/hevy_a_garmin/mapeo_sugerido.json`. Cópialo como `mapeo_personal.json` y cambia los valores con el formato `CATEGORIA/EJERCICIO` (o solo `CATEGORIA`). Los nombres válidos están en el catálogo de Garmin:
https://connect.garmin.com/web-data/exercises/Exercises.json

### Automatizar en Windows

Averigua la ruta de `pythonw.exe` (Python sin ventana) con `where pythonw` y crea la tarea desde el **Símbolo del sistema** (`cmd`, no PowerShell), cambiando esa ruta por la tuya:

```bat
schtasks /Create /SC HOURLY /MO 3 /TN "HevyAGarmin" /TR "\"C:\ruta\a\pythonw.exe\" \"%USERPROFILE%\hevy_a_garmin\hevy_a_garmin.py\" sincronizar --aplicar"
```

Se ejecuta cada 3 horas y deja lo que hace en `registro.log`. El CSV de Hevy hay que seguir exportándolo a mano a Descargas. Más detalles en [INSTALACION.md](INSTALACION.md#parte-4--automatizar-con-una-tarea-programada-windows).

## Seguridad

- La carpeta `tokens/` da acceso a tu cuenta de Garmin: está en `.gitignore`, no la subas nunca.
- Antes de cada escritura se guarda una copia en `backups/`, y `restaurar` la recupera.

## Diferencias con hevy2garmin

[hevy2garmin](https://github.com/drkostas/hevy2garmin), de drkostas, es el proyecto de referencia para pasar entrenamientos de Hevy a Garmin. Es mucho más completo, pero tiene otros requisitos. Esta tabla resume las diferencias según su documentación (diciembre de 2026):

| | hevy2garmin | hevy_a_garmin |
|---|---|---|
| **Datos de Hevy** | API oficial de Hevy: necesita **Hevy Pro** | CSV que exporta la app **gratuita** |
| **Qué hace en Garmin** | Por defecto **crea una actividad nueva** (archivo FIT). Fusionar con la actividad del reloj es opcional y una de sus estrategias sustituye la actividad del reloj por otra | **Nunca crea ni borra actividades**: solo escribe las series dentro de la actividad de fuerza que grabó el reloj |
| **Pulso y calorías** | Calcula las calorías con una fórmula y puede añadir el pulso del reloj | Los del reloj, sin tocar (también el efecto de entrenamiento) |
| **Emparejar con el reloj** | Solapamiento en el tiempo de al menos el 70 % | Hora de inicio a ±90 minutos |
| **Automatización** | Sincroniza sola (Vercel, GitHub Actions, cron, Docker) | Manual: exportas el CSV y ejecutas el script (o lo programas con cron o `schtasks`) |
| **Instalación** | Paquete de Python y de npm, panel web (Next.js) y base de datos para la versión en la nube | Un solo archivo de Python y dos librerías |
| **Ejercicios** | Más de 433 equivalencias ya preparadas | Traducción automática contra el catálogo de Garmin + `mapeo_personal.json` para corregirla |
| **Seguridad al escribir** | Modo `--dry-run` | Simulacro por defecto, copia de seguridad antes de cada escritura, comprobación posterior y orden `restaurar` |

**¿Cuál usar?**

- **hevy2garmin** si tienes Hevy Pro y quieres que todo se sincronice solo, sin tocar nada.
- **hevy_a_garmin** si usas Hevy gratis, grabas siempre el entrenamiento con el reloj y quieres conservar intacta esa actividad (pulso, calorías y carga de entrenamiento) con un script pequeño que puedes leer de principio a fin.

## Créditos

Código propio, inspirado en las ideas de estos proyectos:

- [hevy2garmin](https://github.com/drkostas/hevy2garmin): sincroniza Hevy con Garmin Connect a partir de la API de Hevy (requiere Hevy Pro), creando actividades nuevas o mejorando las del reloj.
- [strong-garmin-sync](https://github.com/3stacks/strong-garmin-sync): el mismo enfoque para la app Strong.
- [python-garminconnect](https://github.com/cyberjunky/python-garminconnect): la librería que usamos para conectar con Garmin Connect.

## Aviso

Usa la API **no oficial** de Garmin Connect a través de [python-garminconnect](https://github.com/cyberjunky/python-garminconnect). Garmin puede cambiarla sin aviso. Proyecto personal sin relación con Hevy ni con Garmin.
