# hevy-sync-garmin

**Español** | [English](README.en.md)

Copia las series de tus entrenamientos de **Hevy** (ejercicio, repeticiones y peso) a la actividad de **Fuerza** que grabó tu reloj **Garmin**.

- **No crea actividades duplicadas**: rellena la que grabó el reloj, así que el pulso, las calorías y la carga de entrenamiento se quedan intactos.
- **No necesita Hevy Pro**: lee el CSV que exporta la app gratuita.
- **Funciona en Linux** con Python 3.12 o superior.

## Cómo funciona

1. Exportas tus entrenamientos de Hevy en un CSV.
2. Para cada entrenamiento, el script busca la actividad de fuerza del reloj que empezó a ±90 minutos.
3. Guarda una copia de las series del reloj, escribe encima las de Hevy y vuelve a leer la actividad para comprobar el resultado.

## Inicio rápido

```bash
git clone https://github.com/spaniart/hevy-sync-garmin.git ~/proyectos/hevy-sync-garmin
cd ~/proyectos/hevy-sync-garmin
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python hevy_sync_garmin.py login
python hevy_sync_garmin.py sync
```

La última orden es un simulacro: enseña qué escribiría sin cambiar nada. Guía paso a paso: **[INSTALACION.md](INSTALACION.md)**.

## Órdenes

El script está en inglés, pero **cada orden tiene también un nombre en español**: puedes usar la columna que prefieras.

| Orden | En español | Qué hace |
|---|---|---|
| `login` | `iniciar-sesion` | Conecta con Garmin Connect y guarda el token de sesión |
| `logout` | `cerrar-sesion` | Borra el token de sesión guardado |
| `map` | `mapeo` | Muestra cómo se traduce cada ejercicio de Hevy al catálogo de Garmin |
| `search <palabras>` | `buscar <palabras>` | Busca un nombre de ejercicio en el catálogo de Garmin |
| `sync` | `sincronizar` | Simulacro: enseña qué haría, sin cambiar nada |
| `sync --apply` | `sincronizar --aplicar` | Escribe las series en Garmin |
| `restore <id>` | `restaurar <id>` | Deshace los cambios en una actividad |

Se ejecutan como `python hevy_sync_garmin.py <orden>`, por ejemplo `python hevy_sync_garmin.py sincronizar --aplicar`. Opciones de `sync` y `map`: `--csv RUTA` (por defecto, el CSV de Hevy más reciente de tu carpeta de descargas) y `--days N` / `--dias N` (por defecto, 14).

## Iniciar sesión: sesión guardada o cada vez

- **Sesión guardada (por defecto):** ejecuta `login` una vez. El script guarda un token de sesión en `~/hevy-sync-garmin/tokens` y lo reutiliza. Es necesaria para cron.
- **Cada vez:** añade `--ask-password` (o `--pedir-contrasena`) a `sync` o `restore`. Escribes el email y la contraseña en esa ejecución y no se guarda nada. Usa `logout` para borrar un token guardado antes.

Tu contraseña de Garmin no se guarda nunca. Detalles en [INSTALACION.md, parte 3](INSTALACION.md#parte-3--elegir-cómo-iniciar-sesión-en-garmin).

## Ejercicios personalizados

Los ejercicios que creas tú en Hevy (sobre todo con nombre en español) no se pueden emparejar solos. Se corrigen una vez en `~/hevy-sync-garmin/custom_mapping.json` (*mapeo personal*):

```json
{ "Estiramiento gato camello": "WARM_UP/CAT_CAMEL" }
```

Usa `search` para encontrar el nombre de Garmin y `map` para comprobar el resultado. Guía completa en [INSTALACION.md, parte 4](INSTALACION.md#43-corregir-los-ejercicios-personalizados).

## Idiomas y limitaciones

- Funciona con Hevy y Garmin Connect en **inglés o español**, en cualquier combinación: las columnas del CSV siempre están en inglés, y el script envía a Garmin *códigos* de ejercicio, que Garmin Connect muestra en el idioma de tu cuenta.
- **Los ejercicios personalizados** necesitan un mapeo manual, salvo que su nombre use palabras en inglés.
- **Las fechas** solo se leen con los meses en inglés o en español.
- **El catálogo de Garmin no lo tiene todo** (por ejemplo, el press de pecho en máquina): usa solo la categoría.
- **El cardio dentro de un entreno de fuerza** puede no verse en la lista de series de Garmin Connect. Grábalo como una actividad aparte.
- **Los tiempos de cada serie** solo se conservan si el reloj contó las mismas series que Hevy; si no, las series se reparten por igual a lo largo de la sesión.

## Seguridad

- **Simulacro por defecto**: no se escribe nada sin `--apply`.
- **Copia de seguridad antes de cada escritura**, en `~/hevy-sync-garmin/backups/`; `restore` la recupera.
- **El token de sesión da acceso a tu cuenta de Garmin.** Está fuera del repositorio y, aun así, `.gitignore` lo bloquea. No lo compartas nunca.

## Comparado con hevy2garmin

[hevy2garmin](https://github.com/drkostas/hevy2garmin) es el proyecto de referencia para pasar entrenamientos de Hevy a Garmin: mucho más completo, con otros requisitos (según su documentación, diciembre de 2026).

| | hevy2garmin | hevy-sync-garmin |
|---|---|---|
| Datos de Hevy | API de Hevy: necesita **Hevy Pro** | CSV de la app **gratuita** |
| En Garmin | Por defecto **crea una actividad nueva**; fusionar con la del reloj es opcional | **Solo rellena** la actividad del reloj; nunca crea ni borra ninguna |
| Pulso y calorías | Calorías estimadas; puede añadir el pulso del reloj | Los del reloj, sin tocar |
| Automatización | Totalmente automática (Vercel, GitHub Actions, cron, Docker) | Exportas el CSV a mano; cron opcional |
| Instalación | Paquetes de Python y npm, panel web y base de datos para la versión en la nube | Un archivo de Python y dos librerías |

**Usa hevy2garmin** si tienes Hevy Pro y quieres que todo vaya solo. **Usa hevy-sync-garmin** si usas Hevy gratis, grabas siempre con el reloj y quieres conservar intacta esa actividad.

## Créditos

Código propio, inspirado en:

- [hevy2garmin](https://github.com/drkostas/hevy2garmin): sincroniza Hevy con Garmin Connect a partir de la API de Hevy.
- [strong-garmin-sync](https://github.com/3stacks/strong-garmin-sync): el mismo enfoque para la app Strong.
- [python-garminconnect](https://github.com/cyberjunky/python-garminconnect): la librería que usamos para conectar con Garmin Connect.

## Aviso

- Usa la API **no oficial** de Garmin Connect a través de python-garminconnect. Garmin puede cambiarla sin aviso.
- Proyecto personal sin relación con Hevy ni con Garmin.
- **Creado con la ayuda de [Claude](https://claude.ai), el asistente de IA de Anthropic**: el código, la documentación y las decisiones de diseño se desarrollaron conversando con él. Revisa el código antes de confiarle tu cuenta, como harías con cualquier script de terceros.
