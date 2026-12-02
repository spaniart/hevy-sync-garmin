#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hevy_a_garmin.py — Copia tus series de Hevy (CSV) a la actividad de Fuerza
que grabó tu reloj Garmin, sin crear actividades nuevas y sin perder el pulso.

Cómo funciona:
  1. Lee el CSV que exportas desde Hevy (una fila por serie).
  2. Agrupa las filas por entrenamiento (misma hora de inicio).
  3. Busca en Garmin Connect la actividad de "Entrenamiento de fuerza" que
     empezó cerca de esa hora (±90 min por defecto).
  4. Lee las series que grabó el reloj, guarda una COPIA DE SEGURIDAD y
     escribe encima el ejercicio, las repeticiones y el peso de Hevy, usando
     el mismo servicio que la pantalla "Editar series" de Garmin Connect.
  5. Vuelve a leer la actividad para comprobar que Garmin guardó los cambios.

Órdenes:
  python hevy_a_garmin.py login                  -> inicia sesión en Garmin (una vez)
  python hevy_a_garmin.py mapeo                  -> muestra cómo se traduce cada ejercicio
  python hevy_a_garmin.py sincronizar            -> SIMULACRO: enseña qué haría, no cambia nada
  python hevy_a_garmin.py sincronizar --aplicar  -> escribe de verdad en Garmin
  python hevy_a_garmin.py restaurar <id>         -> deshace los cambios de una actividad

Usa la API NO OFICIAL de Garmin Connect (librería python-garminconnect).
Garmin puede cambiarla sin aviso. Proyecto personal, sin relación con Hevy ni Garmin.
"""

import argparse
import csv
import difflib
import getpass
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

# ---------------------------------------------------------------------------
# CONFIGURACIÓN (puedes cambiar estos valores)
# ---------------------------------------------------------------------------
CARPETA_DATOS = Path.home() / "hevy_a_garmin"          # estado, copias, tokens
CARPETA_CSV = Path.home() / "Downloads"                 # dónde buscar el CSV de Hevy
VENTANA_MINUTOS = 90       # diferencia máxima entre la hora de Hevy y la del reloj
DIAS_ATRAS = 14            # solo se tocan entrenamientos de los últimos N días
INCLUIR_CALENTAMIENTO = True   # ¿copiar también las series de calentamiento?
RENOMBRAR_ACTIVIDAD = True     # ¿poner a la actividad el título del entreno de Hevy?
URL_CATALOGO = "https://connect.garmin.com/web-data/exercises/Exercises.json"

TOKENS = CARPETA_DATOS / "tokens"
ESTADO = CARPETA_DATOS / "estado.json"
BACKUPS = CARPETA_DATOS / "backups"
CACHE_CATALOGO = CARPETA_DATOS / "catalogo_garmin.json"
MAPEO_PERSONAL = CARPETA_DATOS / "mapeo_personal.json"
LOG = CARPETA_DATOS / "registro.log"


def log(msg):
    """Escribe en pantalla y en el archivo registro.log (útil para la tarea programada)."""
    linea = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(linea)
    try:
        CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(linea + "\n")
    except OSError:
        pass


# ---------------------------------------------------------------------------
# 1. LEER EL CSV DE HEVY
# ---------------------------------------------------------------------------
MESES_ES = {"ene": "Jan", "feb": "Feb", "mar": "Mar", "abr": "Apr", "may": "May",
            "jun": "Jun", "jul": "Jul", "ago": "Aug", "sep": "Sep", "sept": "Sep",
            "oct": "Oct", "nov": "Nov", "dic": "Dec"}

FORMATOS_FECHA = ["%d %b %Y, %H:%M", "%d %b %Y %H:%M", "%Y-%m-%dT%H:%M:%S",
                  "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M",
                  "%b %d, %Y, %I:%M %p", "%b %d, %Y %I:%M %p"]


def leer_fecha(texto):
    """Convierte la fecha de Hevy ('1 Dec 2026, 18:05') en un objeto datetime."""
    t = (texto or "").strip().replace(".", "")
    t = re.sub(r"(Z|[+-]\d{2}:?\d{2})$", "", t)       # quita zona horaria si viene
    t = re.sub(r"\.\d+$", "", t)
    # Hevy en español puede escribir "1 dic 2026": traducimos el mes a inglés
    t = re.sub(r"\b([A-Za-zñ]{3,4})\b",
               lambda m: MESES_ES.get(m.group(1).lower(), m.group(1)), t)
    for fmt in FORMATOS_FECHA:
        try:
            return datetime.strptime(t, fmt)
        except ValueError:
            continue
    raise ValueError(f"No entiendo la fecha '{texto}'")


def numero(texto):
    """'62,5' o '62.5' -> 62.5 ; vacío -> None"""
    t = (texto or "").strip().replace(",", ".")
    if not t:
        return None
    try:
        return float(t)
    except ValueError:
        return None


def leer_csv_hevy(ruta):
    """Devuelve una lista de entrenamientos: [{titulo, inicio, fin, series:[...]}]"""
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        filas = list(csv.DictReader(f))
    if not filas or "exercise_title" not in filas[0]:
        raise SystemExit(f"{ruta} no parece un CSV de entrenamientos de Hevy.")

    entrenos = {}
    for fila in filas:
        clave = (fila.get("title", ""), fila["start_time"])
        if clave not in entrenos:
            entrenos[clave] = {
                "titulo": fila.get("title", "Entrenamiento"),
                "inicio": leer_fecha(fila["start_time"]),
                "fin": leer_fecha(fila["end_time"]) if fila.get("end_time") else None,
                "series": [],
            }
        tipo = (fila.get("set_type") or "normal").strip().lower()
        if tipo == "warmup" and not INCLUIR_CALENTAMIENTO:
            continue

        # Peso: Hevy usa weight_kg o weight_lbs según tus unidades
        kg = numero(fila.get("weight_kg"))
        if kg is None and numero(fila.get("weight_lbs")) is not None:
            kg = numero(fila.get("weight_lbs")) * 0.45359237
        reps = numero(fila.get("reps"))

        entrenos[clave]["series"].append({
            "ejercicio": fila["exercise_title"].strip(),
            "kg": kg,
            "reps": int(reps) if reps is not None else None,
            "segundos": numero(fila.get("duration_seconds")),
            "tipo": tipo,
        })
    lista = [e for e in entrenos.values() if e["series"]]
    lista.sort(key=lambda e: e["inicio"])
    return lista


def buscar_csv_mas_reciente(carpeta):
    """Busca en la carpeta el CSV de Hevy más nuevo (por fecha de modificación)."""
    candidatos = []
    for p in Path(carpeta).glob("*.csv"):
        try:
            with open(p, encoding="utf-8-sig") as f:
                cabecera = f.readline()
            if "exercise_title" in cabecera and "set_index" in cabecera:
                candidatos.append(p)
        except OSError:
            continue
    return max(candidatos, key=lambda p: p.stat().st_mtime) if candidatos else None


# ---------------------------------------------------------------------------
# 2. CATÁLOGO DE EJERCICIOS DE GARMIN Y TRADUCCIÓN DE NOMBRES
# ---------------------------------------------------------------------------
def descargar_catalogo():
    """Descarga la lista oficial de categorías/ejercicios válidos de Garmin."""
    datos = None
    try:
        req = urllib.request.Request(URL_CATALOGO, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            datos = json.loads(r.read().decode("utf-8"))
    except Exception:
        try:  # plan B: curl_cffi (se instala junto a garminconnect) imita a Chrome
            from curl_cffi import requests as creq
            datos = creq.get(URL_CATALOGO, impersonate="chrome", timeout=30).json()
        except Exception as e:
            log(f"No pude descargar el catálogo de Garmin: {e}")
    return datos


def interpretar_catalogo(datos):
    """Convierte el JSON de Garmin en {CATEGORIA: set(EJERCICIOS)}."""
    catalogo = {}
    if isinstance(datos, dict) and isinstance(datos.get("categories"), dict):
        for cat, info in datos["categories"].items():
            ejercicios = info.get("exercises", {}) if isinstance(info, dict) else {}
            catalogo[cat.upper()] = {e.upper() for e in ejercicios}
    return catalogo


def cargar_catalogo():
    if CACHE_CATALOGO.exists() and time.time() - CACHE_CATALOGO.stat().st_mtime < 30 * 86400:
        cat = interpretar_catalogo(json.loads(CACHE_CATALOGO.read_text(encoding="utf-8")))
        if cat:
            return cat
    datos = descargar_catalogo()
    cat = interpretar_catalogo(datos)
    if cat:
        CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
        CACHE_CATALOGO.write_text(json.dumps(datos), encoding="utf-8")
    return cat


# Palabras de Hevy -> pistas para Garmin
SINONIMOS = {
    "dumbbells": "dumbbell", "db": "dumbbell", "bb": "barbell", "ez": "ez_bar",
    "pulldown": "pulldown", "chinup": "chin", "chin-up": "chin", "pull-up": "pull",
    "pullup": "pull", "push-up": "push", "pushup": "push", "sit-up": "sit",
    "situp": "sit", "bicep": "biceps", "triceps": "triceps",
    "tricep": "triceps", "fly": "flye", "flys": "flye", "flyes": "flye",
    "skullcrusher": "lying triceps extension", "rdl": "romanian deadlift",
    "ohp": "overhead press",
}

# Si no hay coincidencia exacta, al menos acertar la categoría
CATEGORIAS_POR_PALABRA = [
    ("leg press", "SQUAT"), ("hip thrust", "HIP_RAISE"), ("glute bridge", "HIP_RAISE"),
    ("leg curl", "LEG_CURL"),
    ("lateral raise", "LATERAL_RAISE"), ("front raise", "LATERAL_RAISE"),
    ("calf", "CALF_RAISE"), ("bench press", "BENCH_PRESS"), ("chest press", "BENCH_PRESS"),
    ("shoulder press", "SHOULDER_PRESS"), ("overhead press", "SHOULDER_PRESS"),
    ("military", "SHOULDER_PRESS"), ("deadlift", "DEADLIFT"), ("squat", "SQUAT"),
    ("lunge", "LUNGE"), ("split squat", "LUNGE"), ("pulldown", "PULL_UP"),
    ("pull", "PULL_UP"), ("chin", "PULL_UP"), ("row", "ROW"), ("shrug", "SHRUG"),
    ("triceps", "TRICEPS_EXTENSION"), ("pushdown", "TRICEPS_EXTENSION"),
    ("dip", "TRICEPS_EXTENSION"), ("curl", "CURL"), ("flye", "FLYE"),
    ("push", "PUSH_UP"), ("crunch", "CRUNCH"), ("sit", "SIT_UP"), ("plank", "PLANK"),
    ("press", "SHOULDER_PRESS"),
]
CATEGORIA_COMODIN = ["TOTAL_BODY", "UNKNOWN"]


def palabras_hevy(titulo):
    """'Bench Press (Barbell)' -> ['barbell', 'bench', 'press']"""
    t = titulo.lower().replace("(", " ").replace(")", " ").replace("-", " ")
    salida = []
    for w in re.findall(r"[a-z_]+", t):
        salida.extend(SINONIMOS.get(w, w).replace("_", " ").split())
    return salida


def traducir_ejercicio(titulo, catalogo, personal):
    """Devuelve (CATEGORIA, NOMBRE o None, cómo_se_decidió)."""
    # a) Tu mapeo manual manda siempre
    if titulo in personal:
        cat, _, nom = personal[titulo].upper().partition("/")
        return cat, (nom or None), "manual"

    palabras = palabras_hevy(titulo)
    texto = " ".join(palabras)

    # b) Buscar el ejercicio de Garmin con más palabras en común
    if catalogo:
        objetivo = set(palabras)
        mejor, mejor_puntos = None, 0.0
        for cat, nombres in catalogo.items():
            for nom in nombres:
                p_nom = set(nom.lower().split("_"))
                comunes = len(objetivo & p_nom)
                if not comunes:
                    continue
                # Jaccard + desempate por parecido de texto
                puntos = comunes / len(objetivo | p_nom)
                puntos += 0.1 * difflib.SequenceMatcher(None, texto, nom.lower().replace("_", " ")).ratio()
                if puntos > mejor_puntos:
                    mejor, mejor_puntos = (cat, nom), puntos
        if mejor and mejor_puntos >= 0.55:
            return mejor[0], mejor[1], f"automático ({mejor_puntos:.2f})"

    # c) Solo categoría, por palabras clave
    for clave, cat in CATEGORIAS_POR_PALABRA:
        # \b = palabra completa ("chin" no debe coincidir dentro de "machine")
        if re.search(rf"\b{clave}\b", texto) and (not catalogo or cat in catalogo):
            return cat, None, "solo categoría"

    # d) Comodín
    for cat in CATEGORIA_COMODIN:
        if not catalogo or cat in catalogo:
            return cat, None, "comodín"
    return "UNKNOWN", None, "comodín"


def cargar_mapeo_personal():
    if MAPEO_PERSONAL.exists():
        return json.loads(MAPEO_PERSONAL.read_text(encoding="utf-8"))
    return {}


# ---------------------------------------------------------------------------
# 3. CONEXIÓN CON GARMIN CONNECT
# ---------------------------------------------------------------------------
def conectar(interactivo=False):
    try:
        from garminconnect import Garmin
    except ImportError:
        raise SystemExit("Falta la librería. Ejecuta: python -m pip install --upgrade garminconnect curl_cffi")

    TOKENS.mkdir(parents=True, exist_ok=True)
    if not interactivo:
        try:
            g = Garmin()
            g.login(str(TOKENS))      # reutiliza la sesión guardada; NO guarda tu contraseña
            return g
        except Exception as e:
            raise SystemExit(f"No hay sesión válida ({e}). Ejecuta: python hevy_a_garmin.py login")

    email = input("Email de Garmin: ").strip()
    clave = getpass.getpass("Contraseña de Garmin (no se muestra ni se guarda): ")
    g = Garmin(email=email, password=clave, prompt_mfa=lambda: input("Código MFA: ").strip())
    g.login(str(TOKENS))
    # Según la versión de la librería, guardamos los tokens explícitamente
    for nombre in ("garth", "client"):
        obj = getattr(g, nombre, None)
        if obj is not None and hasattr(obj, "dump"):
            try:
                obj.dump(str(TOKENS))
            except Exception:
                pass
    return g


def actividades_fuerza(g, desde, hasta):
    """Lista las actividades de fuerza entre dos fechas."""
    acts = g.get_activities_by_date(desde.strftime("%Y-%m-%d"), hasta.strftime("%Y-%m-%d"))
    salida = []
    for a in acts or []:
        tipo = (a.get("activityType") or {}).get("typeKey", "")
        if tipo == "strength_training":
            a["_inicio_local"] = datetime.strptime(a["startTimeLocal"][:19], "%Y-%m-%d %H:%M:%S")
            salida.append(a)
    return salida


def leer_series(g, activity_id):
    return g.get_activity_exercise_sets(activity_id) or {}


def escribir_series(g, activity_id, payload):
    """PUT /activity-service/activity/{id}/exerciseSets (lo mismo que 'Editar series')."""
    ruta = f"/activity-service/activity/{activity_id}/exerciseSets"
    intentos = []
    cliente = getattr(g, "client", None)
    if cliente is not None and hasattr(cliente, "request"):
        intentos.append(lambda: cliente.request("PUT", "connectapi", ruta, json=payload))
    garth = getattr(g, "garth", None)
    if garth is not None and hasattr(garth, "request"):
        intentos.append(lambda: garth.request("PUT", "connectapi", ruta, json=payload, api=True))
    errores = []
    for intento in intentos:
        try:
            return intento()
        except TypeError as e:          # firma distinta según versión: probamos la siguiente
            errores.append(str(e))
    raise RuntimeError("No encontré cómo enviar el PUT con esta versión de garminconnect: "
                       + " | ".join(errores))


# ---------------------------------------------------------------------------
# 4. CONSTRUIR LAS SERIES PARA GARMIN
# ---------------------------------------------------------------------------
def a_gramos(kg):
    """Garmin guarda el peso en gramos; -1 significa 'peso corporal'."""
    return -1 if not kg else round(kg * 1000.0, 1)


def bloque_ejercicio(cat, nom):
    # Garmin deja el nombre a null cuando coincide con la categoría
    if nom == cat:
        nom = None
    return [{"category": cat, "name": nom, "probability": 100.0}]


def fmt_hora(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.0")


def preparar_payload(actividad, existentes, entreno, catalogo, personal):
    """Devuelve (payload, modo). modo = 'rellenar' o 'reemplazar'."""
    series_reloj = existentes.get("exerciseSets") or []
    activas = [s for s in series_reloj if s.get("setType") == "ACTIVE"]
    hevy = entreno["series"]
    traducidas = [traducir_ejercicio(s["ejercicio"], catalogo, personal) for s in hevy]

    # MODO RELLENAR: el reloj marcó el mismo número de series -> conservamos sus tiempos
    if len(activas) == len(hevy):
        nuevas = json.loads(json.dumps(series_reloj))       # copia profunda
        i = 0
        for s in nuevas:
            if s.get("setType") != "ACTIVE":
                continue
            cat, nom, _ = traducidas[i]
            s["exercises"] = bloque_ejercicio(cat, nom)
            s["repetitionCount"] = hevy[i]["reps"]
            s["weight"] = a_gramos(hevy[i]["kg"])
            i += 1
        return {"activityId": actividad["activityId"], "exerciseSets": nuevas}, "rellenar"

    # MODO REEMPLAZAR: repartimos las series de Hevy a lo largo de la actividad
    inicio = datetime.strptime(actividad["startTimeGMT"][:19], "%Y-%m-%d %H:%M:%S")
    duracion = float(actividad.get("duration") or 3600)
    hueco = duracion / len(hevy)
    nuevas, t = [], inicio
    for i, (s, (cat, nom, _)) in enumerate(zip(hevy, traducidas)):
        trabajo = s["segundos"] or min(45.0, hueco * 0.4)
        trabajo = min(trabajo, hueco * 0.9)
        nuevas.append({
            "exercises": bloque_ejercicio(cat, nom),
            "duration": round(trabajo, 1),
            "repetitionCount": s["reps"],
            "weight": a_gramos(s["kg"]),
            "setType": "ACTIVE",
            "startTime": fmt_hora(t),
            "wktStepIndex": None,
            "messageIndex": len(nuevas),
        })
        t += timedelta(seconds=trabajo)
        if i < len(hevy) - 1:
            descanso = hueco - trabajo
            nuevas.append({"setType": "REST", "startTime": fmt_hora(t),
                           "duration": round(descanso, 1), "messageIndex": len(nuevas),
                           "exercises": []})
            t += timedelta(seconds=descanso)
    return {"activityId": actividad["activityId"], "exerciseSets": nuevas}, "reemplazar"


def comprobar(g, activity_id, payload):
    """Relee la actividad y mira si Garmin guardó reps y ejercicios."""
    despues = leer_series(g, activity_id).get("exerciseSets") or []
    esperadas = [s for s in payload["exerciseSets"] if s.get("setType") == "ACTIVE"]
    reales = [s for s in despues if s.get("setType") == "ACTIVE"]
    if len(reales) != len(esperadas):
        return False, f"Garmin tiene {len(reales)} series activas, esperaba {len(esperadas)}"
    for e, r in zip(esperadas, reales):
        if e.get("repetitionCount") != r.get("repetitionCount"):
            return False, "las repeticiones no coinciden"
        cat_e = e["exercises"][0]["category"]
        cats_r = [x.get("category") for x in (r.get("exercises") or [])]
        if cat_e not in cats_r:
            return False, f"Garmin no guardó el ejercicio {cat_e} (puede que lo ignore en esta actividad)"
    return True, "ok"


# ---------------------------------------------------------------------------
# 5. ESTADO (para no repetir entrenamientos) Y COPIAS DE SEGURIDAD
# ---------------------------------------------------------------------------
def cargar_estado():
    if ESTADO.exists():
        return json.loads(ESTADO.read_text(encoding="utf-8"))
    return {"sincronizados": {}}


def guardar_estado(estado):
    CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
    ESTADO.write_text(json.dumps(estado, indent=2, ensure_ascii=False), encoding="utf-8")


def guardar_backup(activity_id, datos):
    BACKUPS.mkdir(parents=True, exist_ok=True)
    ruta = BACKUPS / f"{activity_id}_{datetime.now():%Y%m%d_%H%M%S}.json"
    ruta.write_text(json.dumps(datos, indent=2), encoding="utf-8")
    return ruta


# ---------------------------------------------------------------------------
# 6. ÓRDENES
# ---------------------------------------------------------------------------
def orden_login(_args):
    g = conectar(interactivo=True)
    nombre = None
    try:
        nombre = g.get_full_name()
    except Exception:
        pass
    log(f"Sesión iniciada{(' como ' + nombre) if nombre else ''}. Tokens en {TOKENS}")


def obtener_csv(args):
    ruta = Path(args.csv) if args.csv else buscar_csv_mas_reciente(CARPETA_CSV)
    if not ruta or not ruta.exists():
        raise SystemExit(f"No encuentro ningún CSV de Hevy en {CARPETA_CSV}. Usa --csv RUTA")
    return ruta


def orden_mapeo(args):
    ruta = obtener_csv(args)
    catalogo = cargar_catalogo()
    personal = cargar_mapeo_personal()
    if not catalogo:
        print("AVISO: sin catálogo de Garmin; solo puedo adivinar categorías.\n")
    titulos = sorted({s["ejercicio"] for e in leer_csv_hevy(ruta) for s in e["series"]})
    plantilla = {}
    print(f"{'EJERCICIO HEVY':40} -> {'GARMIN':45} CÓMO")
    for t in titulos:
        cat, nom, como = traducir_ejercicio(t, catalogo, personal)
        destino = f"{cat}/{nom}" if nom else cat
        print(f"{t[:40]:40} -> {destino[:45]:45} {como}")
        plantilla[t] = destino
    ejemplo = CARPETA_DATOS / "mapeo_sugerido.json"
    CARPETA_DATOS.mkdir(parents=True, exist_ok=True)
    ejemplo.write_text(json.dumps(plantilla, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSi quieres corregir alguno, copia {ejemplo.name} como {MAPEO_PERSONAL.name} "
          f"(en {CARPETA_DATOS}) y edita los valores.")


def orden_sincronizar(args):
    ruta = obtener_csv(args)
    log(f"CSV: {ruta}  |  modo: {'APLICAR' if args.aplicar else 'SIMULACRO'}")
    entrenos = leer_csv_hevy(ruta)
    limite = datetime.now() - timedelta(days=args.dias)
    entrenos = [e for e in entrenos if e["inicio"] >= limite]
    if not entrenos:
        log(f"No hay entrenamientos en los últimos {args.dias} días.")
        return

    estado = cargar_estado()
    catalogo = cargar_catalogo()
    if not catalogo:
        log("AVISO: no hay catálogo de Garmin; se enviarán solo categorías genéricas.")
    personal = cargar_mapeo_personal()
    g = conectar()

    acts = actividades_fuerza(g, limite - timedelta(days=1), datetime.now() + timedelta(days=1))
    usadas = set(estado["sincronizados"].values())

    for e in entrenos:
        clave = f"{e['titulo']}|{e['inicio']:%Y-%m-%d %H:%M}"
        if clave in estado["sincronizados"]:
            continue
        candidatas = [a for a in acts if str(a["activityId"]) not in usadas
                      and abs((a["_inicio_local"] - e["inicio"]).total_seconds()) <= VENTANA_MINUTOS * 60]
        if not candidatas:
            log(f"· {clave}: no hay actividad de fuerza del reloj a ±{VENTANA_MINUTOS} min. Se omite.")
            continue
        act = min(candidatas, key=lambda a: abs((a["_inicio_local"] - e["inicio"]).total_seconds()))
        aid = act["activityId"]
        existentes = leer_series(g, aid)
        payload, modo = preparar_payload(act, existentes, e, catalogo, personal)
        n_activas = len([s for s in payload["exerciseSets"] if s.get("setType") == "ACTIVE"])
        log(f"· {clave} -> actividad {aid} ({act.get('activityName')}), "
            f"{n_activas} series, modo {modo}")
        for s in e["series"]:
            cat, nom, como = traducir_ejercicio(s["ejercicio"], catalogo, personal)
            peso = f"{s['kg']:.1f} kg" if s["kg"] else "peso corporal"
            log(f"     {s['ejercicio'][:32]:32} {s['reps'] or '-':>3} reps  {peso:>14}  -> {nom or cat} [{como}]")

        if not args.aplicar:
            continue

        copia = guardar_backup(aid, existentes)
        try:
            escribir_series(g, aid, payload)
        except Exception as err:
            log(f"  ERROR al escribir: {err}. La actividad no se ha cambiado (copia en {copia.name}).")
            continue
        time.sleep(2)
        ok, motivo = comprobar(g, aid, payload)
        if ok:
            log(f"  ✓ Escrito y comprobado. Copia del original: {copia.name}")
            if RENOMBRAR_ACTIVIDAD and hasattr(g, "set_activity_name"):
                try:
                    g.set_activity_name(aid, e["titulo"])
                except Exception:
                    pass
            estado["sincronizados"][clave] = str(aid)
            usadas.add(str(aid))
            guardar_estado(estado)
        else:
            log(f"  ⚠ Garmin respondió, pero la comprobación falló: {motivo}. "
                f"Puedes deshacer con: python hevy_a_garmin.py restaurar {aid}")

    if not args.aplicar:
        log("Simulacro terminado: no se ha cambiado nada. Añade --aplicar para escribir.")


def orden_restaurar(args):
    copias = sorted(BACKUPS.glob(f"{args.activity_id}_*.json"))
    if not copias:
        raise SystemExit(f"No hay copias de la actividad {args.activity_id} en {BACKUPS}")
    original = json.loads(copias[0].read_text(encoding="utf-8"))   # la más antigua = original
    payload = {"activityId": int(args.activity_id),
               "exerciseSets": original.get("exerciseSets") or []}
    g = conectar()
    escribir_series(g, args.activity_id, payload)
    estado = cargar_estado()
    estado["sincronizados"] = {k: v for k, v in estado["sincronizados"].items()
                               if v != str(args.activity_id)}
    guardar_estado(estado)
    log(f"Actividad {args.activity_id} restaurada desde {copias[0].name}")


def main():
    p = argparse.ArgumentParser(description="Copia tus series de Hevy a la actividad de fuerza del reloj Garmin.")
    sub = p.add_subparsers(dest="orden", required=True)
    sub.add_parser("login", help="Iniciar sesión en Garmin Connect")
    for nombre, ayuda in (("mapeo", "Ver la traducción de ejercicios"),
                          ("sincronizar", "Copiar series de Hevy a Garmin")):
        sp = sub.add_parser(nombre, help=ayuda)
        sp.add_argument("--csv", help="Ruta del CSV (por defecto, el más nuevo de Descargas)")
        sp.add_argument("--dias", type=int, default=DIAS_ATRAS, help="Solo los últimos N días")
        if nombre == "sincronizar":
            sp.add_argument("--aplicar", action="store_true", help="Escribir de verdad (sin esto es un simulacro)")
    sr = sub.add_parser("restaurar", help="Deshacer los cambios en una actividad")
    sr.add_argument("activity_id")
    args = p.parse_args()
    {"login": orden_login, "mapeo": orden_mapeo,
     "sincronizar": orden_sincronizar, "restaurar": orden_restaurar}[args.orden](args)


if __name__ == "__main__":
    main()
