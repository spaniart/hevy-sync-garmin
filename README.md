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

## Créditos

Código propio, inspirado en las ideas de estos proyectos:

- [hevy2garmin](https://github.com/drkostas/hevy2garmin): fusiona entrenamientos de Hevy con la actividad del reloj mediante el endpoint `exerciseSets` (requiere Hevy Pro).
- [strong-garmin-sync](https://github.com/3stacks/strong-garmin-sync): el mismo enfoque para la app Strong.
- [python-garminconnect](https://github.com/cyberjunky/python-garminconnect): la librería que usamos para conectar con Garmin Connect.

## Aviso

Usa la API **no oficial** de Garmin Connect a través de [python-garminconnect](https://github.com/cyberjunky/python-garminconnect). Garmin puede cambiarla sin aviso. Proyecto personal sin relación con Hevy ni con Garmin.
