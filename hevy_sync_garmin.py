#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
hevy_sync_garmin.py (hevy-sync-garmin) — Copies your Hevy sets (CSV export) into the Strength
activity recorded by your Garmin watch, without creating new activities and
without losing heart rate data.

How it works:
  1. Reads the CSV you export from Hevy (one row per set).
  2. Groups the rows by workout (same start time).
  3. Looks in Garmin Connect for the "Strength Training" activity that
     started around the same time (±90 min by default).
  4. Reads the sets recorded by the watch, saves a BACKUP and writes the
     Hevy exercise, reps and weight over them, using the same service as the
     "Edit Sets" screen in Garmin Connect.
  5. Reads the activity again to check that Garmin saved the changes.

Commands:
  python hevy_sync_garmin.py login          -> log in to Garmin once and save the session token
  python hevy_sync_garmin.py logout         -> delete the saved session token
  python hevy_sync_garmin.py map            -> show how each exercise is translated
  python hevy_sync_garmin.py search <words> -> search Garmin's catalog for an exercise name
  python hevy_sync_garmin.py sync           -> DRY RUN: shows what it would do, changes nothing
  python hevy_sync_garmin.py sync --apply   -> really writes to Garmin
  python hevy_sync_garmin.py restore <id>   -> undoes the changes to an activity

  Add --ask-password to sync or restore to log in on that run only, without
  saving any session token (it can't be used from cron).

Spanish aliases: iniciar-sesion, cerrar-sesion, mapeo, buscar, sincronizar, restaurar,
--aplicar, --dias, --pedir-contrasena.

Uses Garmin Connect's UNOFFICIAL API (python-garminconnect library).
Garmin may change it without notice. Personal project, not affiliated with
Hevy or Garmin.
"""

import argparse
import atexit
import csv
import difflib
import getpass
import json
import os
import re
import shutil
import sys
import tempfile
import time
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

# ---------------------------------------------------------------------------
# SETTINGS (you can change these values)
# ---------------------------------------------------------------------------
def downloads_dir():
    """The user's downloads folder: ~/Downloads, ~/Descargas... as the desktop defines it."""
    home = Path.home()
    try:
        # Linux desktops store it in ~/.config/user-dirs.dirs (XDG_DOWNLOAD_DIR="$HOME/Descargas")
        text = (home / ".config" / "user-dirs.dirs").read_text(encoding="utf-8")
        m = re.search(r'^XDG_DOWNLOAD_DIR="(.+)"', text, re.MULTILINE)
        if m:
            path = Path(m.group(1).replace("$HOME", str(home)))
            if path.is_dir():
                return path
    except OSError:
        pass
    for name in ("Downloads", "Descargas"):
        if (home / name).is_dir():
            return home / name
    return home / "Downloads"


DATA_DIR = Path.home() / "hevy-sync-garmin"       # state, backups, tokens
CSV_DIR = downloads_dir()                         # where to look for the Hevy CSV
WINDOW_MINUTES = 90        # max difference between the Hevy and the watch start time
DAYS_BACK = 14             # only workouts from the last N days are touched
INCLUDE_WARMUP = True      # also copy warm-up sets?
RENAME_ACTIVITY = True     # give the activity the title of the Hevy workout?
CATALOG_URL = "https://connect.garmin.com/web-data/exercises/Exercises.json"

TOKENS = DATA_DIR / "tokens"
STATE = DATA_DIR / "state.json"
BACKUPS = DATA_DIR / "backups"
CATALOG_CACHE = DATA_DIR / "garmin_catalog.json"
CUSTOM_MAPPING = DATA_DIR / "custom_mapping.json"
SUGGESTED_MAPPING = DATA_DIR / "suggested_mapping.json"
LOG = DATA_DIR / "sync.log"

def log(msg):
    """Prints to the screen and appends to sync.log (useful for scheduled runs)."""
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line)
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


# ---------------------------------------------------------------------------
# 1. READ THE HEVY CSV
# ---------------------------------------------------------------------------
SPANISH_MONTHS = {"ene": "Jan", "feb": "Feb", "mar": "Mar", "abr": "Apr", "may": "May",
                  "jun": "Jun", "jul": "Jul", "ago": "Aug", "sep": "Sep", "sept": "Sep",
                  "oct": "Oct", "nov": "Nov", "dic": "Dec"}

DATE_FORMATS = ["%d %b %Y, %H:%M", "%d %b %Y %H:%M", "%Y-%m-%dT%H:%M:%S",
                "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M",
                "%b %d, %Y, %I:%M %p", "%b %d, %Y %I:%M %p"]


def parse_date(text):
    """Turns a Hevy date ('1 Dec 2026, 18:05') into a datetime object."""
    t = (text or "").strip().replace(".", "")
    t = re.sub(r"(Z|[+-]\d{2}:?\d{2})$", "", t)       # drop the time zone, if any
    t = re.sub(r"\.\d+$", "", t)
    # Hevy in Spanish may write "1 dic 2026": translate the month to English
    t = re.sub(r"\b([A-Za-zñ]{3,4})\b",
               lambda m: SPANISH_MONTHS.get(m.group(1).lower(), m.group(1)), t)
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(t, fmt)
        except ValueError:
            continue
    raise ValueError(f"Can't understand the date '{text}'")


def number(text):
    """'62,5' or '62.5' -> 62.5 ; empty -> None"""
    t = (text or "").strip().replace(",", ".")
    if not t:
        return None
    try:
        return float(t)
    except ValueError:
        return None


def read_hevy_csv(path):
    """Returns a list of workouts: [{title, start, end, sets:[...]}]"""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or "exercise_title" not in rows[0]:
        raise SystemExit(f"{path} doesn't look like a Hevy workouts CSV.")

    workouts = {}
    for row in rows:
        key = (row.get("title", ""), row["start_time"])
        if key not in workouts:
            workouts[key] = {
                "title": row.get("title", "Workout"),
                "start": parse_date(row["start_time"]),
                "end": parse_date(row["end_time"]) if row.get("end_time") else None,
                "sets": [],
            }
        set_type = (row.get("set_type") or "normal").strip().lower()
        if set_type == "warmup" and not INCLUDE_WARMUP:
            continue

        # Weight: Hevy uses weight_kg or weight_lbs depending on your units
        kg = number(row.get("weight_kg"))
        if kg is None and number(row.get("weight_lbs")) is not None:
            kg = number(row.get("weight_lbs")) * 0.45359237
        reps = number(row.get("reps"))

        workouts[key]["sets"].append({
            "exercise": row["exercise_title"].strip(),
            "kg": kg,
            "reps": int(reps) if reps is not None else None,
            "seconds": number(row.get("duration_seconds")),
            "type": set_type,
        })
    result = [w for w in workouts.values() if w["sets"]]
    result.sort(key=lambda w: w["start"])
    return result


def find_latest_csv(folder):
    """Finds the newest Hevy CSV in the folder (by modification date)."""
    candidates = []
    for p in Path(folder).glob("*.csv"):
        try:
            with open(p, encoding="utf-8-sig") as f:
                header = f.readline()
            if "exercise_title" in header and "set_index" in header:
                candidates.append(p)
        except OSError:
            continue
    return max(candidates, key=lambda p: p.stat().st_mtime) if candidates else None


# ---------------------------------------------------------------------------
# 2. GARMIN EXERCISE CATALOG AND NAME TRANSLATION
# ---------------------------------------------------------------------------
def download_catalog():
    """Downloads Garmin's official list of valid categories/exercises."""
    data = None
    try:
        req = urllib.request.Request(CATALOG_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception:
        try:  # plan B: curl_cffi (installed with garminconnect) impersonates Chrome
            from curl_cffi import requests as creq
            data = creq.get(CATALOG_URL, impersonate="chrome", timeout=30).json()
        except Exception as e:
            log(f"Couldn't download Garmin's catalog: {e}")
    return data


def parse_catalog(data):
    """Turns Garmin's JSON into {CATEGORY: set(EXERCISES)}."""
    catalog = {}
    if isinstance(data, dict) and isinstance(data.get("categories"), dict):
        for cat, info in data["categories"].items():
            exercises = info.get("exercises", {}) if isinstance(info, dict) else {}
            catalog[cat.upper()] = {e.upper() for e in exercises}
    return catalog


def load_catalog():
    if CATALOG_CACHE.exists() and time.time() - CATALOG_CACHE.stat().st_mtime < 30 * 86400:
        cat = parse_catalog(json.loads(CATALOG_CACHE.read_text(encoding="utf-8")))
        if cat:
            return cat
    data = download_catalog()
    cat = parse_catalog(data)
    if cat:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        CATALOG_CACHE.write_text(json.dumps(data), encoding="utf-8")
    return cat


# Hevy words -> hints for Garmin
SYNONYMS = {
    "dumbbells": "dumbbell", "db": "dumbbell", "bb": "barbell", "ez": "ez_bar",
    "pulldown": "pulldown", "chinup": "chin", "chin-up": "chin", "pull-up": "pull",
    "pullup": "pull", "push-up": "push", "pushup": "push", "sit-up": "sit",
    "situp": "sit", "bicep": "biceps", "triceps": "triceps",
    "tricep": "triceps", "fly": "flye", "flys": "flye", "flyes": "flye",
    "skullcrusher": "lying triceps extension", "rdl": "romanian deadlift",
    "ohp": "overhead press",
}

# If there's no exact match, at least get the category right
CATEGORY_KEYWORDS = [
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
FALLBACK_CATEGORIES = ["TOTAL_BODY", "UNKNOWN"]


def hevy_words(title):
    """'Bench Press (Barbell)' -> ['bench', 'press', 'barbell']"""
    t = title.lower().replace("(", " ").replace(")", " ").replace("-", " ")
    words = []
    for w in re.findall(r"[a-z_]+", t):
        words.extend(SYNONYMS.get(w, w).replace("_", " ").split())
    return words


def translate_exercise(title, catalog, custom):
    """Returns (CATEGORY, NAME or None, how_it_was_decided)."""
    # a) Your manual mapping always wins
    if title in custom:
        cat, _, name = custom[title].upper().partition("/")
        if catalog and (cat not in catalog or (name and name not in catalog[cat])):
            return cat, (name or None), "manual (NOT in Garmin's catalog!)"
        return cat, (name or None), "manual"

    words = hevy_words(title)
    text = " ".join(words)

    # b) Look for the Garmin exercise with the most words in common
    if catalog:
        target = set(words)
        best, best_score = None, 0.0
        for cat, names in catalog.items():
            for name in names:
                name_words = set(name.lower().split("_"))
                common = len(target & name_words)
                if not common:
                    continue
                # Jaccard + tie-break by text similarity
                score = common / len(target | name_words)
                score += 0.1 * difflib.SequenceMatcher(None, text, name.lower().replace("_", " ")).ratio()
                if score > best_score:
                    best, best_score = (cat, name), score
        if best and best_score >= 0.55:
            return best[0], best[1], f"automatic ({best_score:.2f})"

    # c) Category only, by keyword
    for keyword, cat in CATEGORY_KEYWORDS:
        # \b = whole word ("chin" must not match inside "machine")
        if re.search(rf"\b{keyword}\b", text) and (not catalog or cat in catalog):
            return cat, None, "category only"

    # d) Fallback
    for cat in FALLBACK_CATEGORIES:
        if not catalog or cat in catalog:
            return cat, None, "fallback"
    return "UNKNOWN", None, "fallback"


def load_custom_mapping():
    if CUSTOM_MAPPING.exists():
        return json.loads(CUSTOM_MAPPING.read_text(encoding="utf-8"))
    return {}


# ---------------------------------------------------------------------------
# 3. CONNECTING TO GARMIN CONNECT
# ---------------------------------------------------------------------------
def connect(interactive=False, ask_password=False):
    """Returns a logged-in Garmin client.

    - default:               reuses the session token saved by `login`
    - interactive=True:      asks for email/password and SAVES the token (the `login` command)
    - ask_password=True:     asks for email/password every time and saves NOTHING:
                             the token only lives in a temporary folder that is
                             deleted when the script ends (the --ask-password option)
    """
    try:
        from garminconnect import Garmin
    except ImportError:
        raise SystemExit("Missing library. Run: python -m pip install --upgrade garminconnect curl_cffi")

    if ask_password:
        if not sys.stdin.isatty():
            raise SystemExit("--ask-password needs a terminal to type the password in "
                             "(it can't be used from cron). Use the saved session instead.")
        temp_tokens = tempfile.mkdtemp(prefix="hevy-sync-garmin-")
        atexit.register(shutil.rmtree, temp_tokens, ignore_errors=True)
        os.environ["GARMINTOKENS"] = temp_tokens   # keep the library away from its default folder
        g = _login_with_password(Garmin, temp_tokens)
        log("Logged in for this run only; no session token was saved.")
        return g

    if not interactive:
        try:
            g = Garmin()
            g.login(str(TOKENS))      # reuses the saved session; does NOT store your password
            return g
        except Exception as e:
            raise SystemExit(f"No valid session ({e}). Run: python hevy_sync_garmin.py login "
                             f"(or add --ask-password to log in just for this run)")

    TOKENS.mkdir(parents=True, exist_ok=True)
    g = _login_with_password(Garmin, str(TOKENS))
    # Depending on the library version, save the tokens explicitly
    for attr in ("garth", "client"):
        obj = getattr(g, attr, None)
        if obj is not None and hasattr(obj, "dump"):
            try:
                obj.dump(str(TOKENS))
            except Exception:
                pass
    return g


def _login_with_password(Garmin, tokenstore):
    email = input("Garmin email: ").strip()
    password = getpass.getpass("Garmin password (not shown, not stored): ")
    g = Garmin(email=email, password=password, prompt_mfa=lambda: input("MFA code: ").strip())
    g.login(tokenstore)
    return g


def strength_activities(g, since, until):
    """Lists the strength activities between two dates."""
    acts = g.get_activities_by_date(since.strftime("%Y-%m-%d"), until.strftime("%Y-%m-%d"))
    result = []
    for a in acts or []:
        type_key = (a.get("activityType") or {}).get("typeKey", "")
        if type_key == "strength_training":
            a["_local_start"] = datetime.strptime(a["startTimeLocal"][:19], "%Y-%m-%d %H:%M:%S")
            result.append(a)
    return result


def read_sets(g, activity_id):
    return g.get_activity_exercise_sets(activity_id) or {}


def write_sets(g, activity_id, payload):
    """PUT /activity-service/activity/{id}/exerciseSets (same as 'Edit Sets')."""
    path = f"/activity-service/activity/{activity_id}/exerciseSets"
    attempts = []
    client = getattr(g, "client", None)
    if client is not None and hasattr(client, "request"):
        attempts.append(lambda: client.request("PUT", "connectapi", path, json=payload))
    garth = getattr(g, "garth", None)
    if garth is not None and hasattr(garth, "request"):
        attempts.append(lambda: garth.request("PUT", "connectapi", path, json=payload, api=True))
    errors = []
    for attempt in attempts:
        try:
            return attempt()
        except TypeError as e:          # signature differs between versions: try the next one
            errors.append(str(e))
    raise RuntimeError("Couldn't find how to send the PUT with this garminconnect version: "
                       + " | ".join(errors))


# ---------------------------------------------------------------------------
# 4. BUILDING THE SETS FOR GARMIN
# ---------------------------------------------------------------------------
def to_grams(kg):
    """Garmin stores weight in grams; -1 means 'bodyweight'."""
    return -1 if not kg else round(kg * 1000.0, 1)


def exercise_block(cat, name):
    # Garmin leaves the name as null when it matches the category
    if name == cat:
        name = None
    return [{"category": cat, "name": name, "probability": 100.0}]


def fmt_time(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.0")


def build_payload(activity, existing, workout, catalog, custom):
    """Returns (payload, mode). mode = 'fill' or 'replace'."""
    watch_sets = existing.get("exerciseSets") or []
    active = [s for s in watch_sets if s.get("setType") == "ACTIVE"]
    hevy = workout["sets"]
    translated = [translate_exercise(s["exercise"], catalog, custom) for s in hevy]

    # FILL MODE: the watch recorded the same number of sets -> keep its timings
    if len(active) == len(hevy):
        new_sets = json.loads(json.dumps(watch_sets))       # deep copy
        i = 0
        for s in new_sets:
            if s.get("setType") != "ACTIVE":
                continue
            cat, name, _ = translated[i]
            s["exercises"] = exercise_block(cat, name)
            s["repetitionCount"] = hevy[i]["reps"]
            s["weight"] = to_grams(hevy[i]["kg"])
            i += 1
        return {"activityId": activity["activityId"], "exerciseSets": new_sets}, "fill"

    # REPLACE MODE: spread the Hevy sets across the activity
    start = datetime.strptime(activity["startTimeGMT"][:19], "%Y-%m-%d %H:%M:%S")
    duration = float(activity.get("duration") or 3600)
    slot = duration / len(hevy)
    new_sets, t = [], start
    for i, (s, (cat, name, _)) in enumerate(zip(hevy, translated)):
        work = s["seconds"] or min(45.0, slot * 0.4)
        work = min(work, slot * 0.9)
        new_sets.append({
            "exercises": exercise_block(cat, name),
            "duration": round(work, 1),
            "repetitionCount": s["reps"],
            "weight": to_grams(s["kg"]),
            "setType": "ACTIVE",
            "startTime": fmt_time(t),
            "wktStepIndex": None,
            "messageIndex": len(new_sets),
        })
        t += timedelta(seconds=work)
        if i < len(hevy) - 1:
            rest = slot - work
            new_sets.append({"setType": "REST", "startTime": fmt_time(t),
                             "duration": round(rest, 1), "messageIndex": len(new_sets),
                             "exercises": []})
            t += timedelta(seconds=rest)
    return {"activityId": activity["activityId"], "exerciseSets": new_sets}, "replace"


def verify(g, activity_id, payload):
    """Reads the activity again and checks that Garmin saved reps and exercises."""
    after = read_sets(g, activity_id).get("exerciseSets") or []
    expected = [s for s in payload["exerciseSets"] if s.get("setType") == "ACTIVE"]
    actual = [s for s in after if s.get("setType") == "ACTIVE"]
    if len(actual) != len(expected):
        return False, f"Garmin has {len(actual)} active sets, expected {len(expected)}"
    for e, a in zip(expected, actual):
        if e.get("repetitionCount") != a.get("repetitionCount"):
            return False, "reps don't match"
        expected_cat = e["exercises"][0]["category"]
        actual_cats = [x.get("category") for x in (a.get("exercises") or [])]
        if expected_cat not in actual_cats:
            return False, f"Garmin didn't save exercise {expected_cat} (it may ignore it for this activity)"
    return True, "ok"


# ---------------------------------------------------------------------------
# 5. STATE (to avoid repeating workouts) AND BACKUPS
# ---------------------------------------------------------------------------
def load_state():
    if STATE.exists():
        state = json.loads(STATE.read_text(encoding="utf-8"))
        state.setdefault("synced", {})
        return state
    return {"synced": {}}


def save_state(state):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def save_backup(activity_id, data):
    BACKUPS.mkdir(parents=True, exist_ok=True)
    path = BACKUPS / f"{activity_id}_{datetime.now():%Y%m%d_%H%M%S}.json"
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# 6. COMMANDS
# ---------------------------------------------------------------------------
def cmd_login(_args):
    g = connect(interactive=True)
    name = None
    try:
        name = g.get_full_name()
    except Exception:
        pass
    log(f"Logged in{(' as ' + name) if name else ''}. Session token saved in {TOKENS}")


def cmd_logout(_args):
    """Deletes the saved session token, so the next run needs a new login."""
    if TOKENS.exists():
        shutil.rmtree(TOKENS)
        log(f"Saved session deleted ({TOKENS}).")
    else:
        print("There was no saved session.")
    legacy = Path.home() / ".garminconnect"
    if legacy.exists():
        print(f"NOTE: {legacy} also holds Garmin tokens (the library's default folder). "
              f"Delete it too if you don't use it for anything else: rm -r {legacy}")
    print("From now on, use --ask-password to log in on each run, or `login` to save a session again.")


def get_csv(args):
    path = Path(args.csv) if args.csv else find_latest_csv(CSV_DIR)
    if not path or not path.exists():
        raise SystemExit(f"Can't find any Hevy CSV in {CSV_DIR}. Use --csv PATH")
    return path


def cmd_map(args):
    path = get_csv(args)
    catalog = load_catalog()
    custom = load_custom_mapping()
    if not catalog:
        print("WARNING: no Garmin catalog; I can only guess categories.\n")
    titles = sorted({s["exercise"] for w in read_hevy_csv(path) for s in w["sets"]})
    template = {}
    print(f"{'HEVY EXERCISE':40} -> {'GARMIN':45} HOW")
    for t in titles:
        cat, name, how = translate_exercise(t, catalog, custom)
        target = f"{cat}/{name}" if name else cat
        print(f"{t[:40]:40} -> {target[:45]:45} {how}")
        template[t] = target
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SUGGESTED_MAPPING.write_text(json.dumps(template, indent=2, ensure_ascii=False), encoding="utf-8")
    if CUSTOM_MAPPING.exists():
        print(f"\nTo fix any of them, edit {CUSTOM_MAPPING}. "
              f"Find valid Garmin names with: python hevy_sync_garmin.py search <words>")
    else:
        print(f"\nTo fix any of them, copy {SUGGESTED_MAPPING.name} as {CUSTOM_MAPPING.name} "
              f"(in {DATA_DIR}) and edit the values.")


def cmd_search(args):
    """Searches Garmin's catalog, to find the right name for custom_mapping.json."""
    catalog = load_catalog()
    if not catalog:
        raise SystemExit("No Garmin catalog: check your internet connection and try again.")
    words = [w.upper() for w in args.words]
    hits = sorted(f"{cat}/{name}" for cat, names in catalog.items() for name in names
                  if all(w in f"{cat}/{name}" for w in words))
    hits += sorted(cat for cat in catalog if all(w in cat for w in words))
    for h in hits:
        print(h)
    if hits:
        print(f"\n{len(hits)} result(s). Use one of them as the value in {CUSTOM_MAPPING}")
    else:
        print("No results. Try fewer or shorter words (e.g. 'curl' instead of 'curls').")


def cmd_sync(args):
    path = get_csv(args)
    log(f"CSV: {path}  |  mode: {'APPLY' if args.apply else 'DRY RUN'}")
    workouts = read_hevy_csv(path)
    limit = datetime.now() - timedelta(days=args.days)
    workouts = [w for w in workouts if w["start"] >= limit]
    if not workouts:
        log(f"No workouts in the last {args.days} days.")
        return

    state = load_state()
    catalog = load_catalog()
    if not catalog:
        log("WARNING: no Garmin catalog; only generic categories will be sent.")
    custom = load_custom_mapping()
    g = connect(ask_password=args.ask_password)

    acts = strength_activities(g, limit - timedelta(days=1), datetime.now() + timedelta(days=1))
    used = set(state["synced"].values())

    for w in workouts:
        key = f"{w['title']}|{w['start']:%Y-%m-%d %H:%M}"
        if key in state["synced"]:
            continue
        candidates = [a for a in acts if str(a["activityId"]) not in used
                      and abs((a["_local_start"] - w["start"]).total_seconds()) <= WINDOW_MINUTES * 60]
        if not candidates:
            log(f"· {key}: no strength activity from the watch within ±{WINDOW_MINUTES} min. Skipped.")
            continue
        act = min(candidates, key=lambda a: abs((a["_local_start"] - w["start"]).total_seconds()))
        aid = act["activityId"]
        existing = read_sets(g, aid)
        payload, mode = build_payload(act, existing, w, catalog, custom)
        n_active = len([s for s in payload["exerciseSets"] if s.get("setType") == "ACTIVE"])
        log(f"· {key} -> activity {aid} ({act.get('activityName')}), "
            f"{n_active} sets, mode {mode}")
        for s in w["sets"]:
            cat, name, how = translate_exercise(s["exercise"], catalog, custom)
            weight = f"{s['kg']:.1f} kg" if s["kg"] else "bodyweight"
            log(f"     {s['exercise'][:32]:32} {s['reps'] or '-':>3} reps  {weight:>14}  -> {name or cat} [{how}]")

        if not args.apply:
            continue

        backup = save_backup(aid, existing)
        try:
            write_sets(g, aid, payload)
        except Exception as err:
            log(f"  ERROR while writing: {err}. The activity was not changed (backup in {backup.name}).")
            continue
        time.sleep(2)
        ok, reason = verify(g, aid, payload)
        if ok:
            log(f"  ✓ Written and verified. Backup of the original: {backup.name}")
            if RENAME_ACTIVITY and hasattr(g, "set_activity_name"):
                try:
                    g.set_activity_name(aid, w["title"])
                except Exception:
                    pass
            state["synced"][key] = str(aid)
            used.add(str(aid))
            save_state(state)
        else:
            log(f"  ⚠ Garmin answered, but the check failed: {reason}. "
                f"You can undo it with: python hevy_sync_garmin.py restore {aid}")

    if not args.apply:
        log("Dry run finished: nothing was changed. Add --apply to write.")


def cmd_restore(args):
    backups = sorted(BACKUPS.glob(f"{args.activity_id}_*.json"))
    if not backups:
        raise SystemExit(f"No backups of activity {args.activity_id} in {BACKUPS}")
    original = json.loads(backups[0].read_text(encoding="utf-8"))   # the oldest = the original
    payload = {"activityId": int(args.activity_id),
               "exerciseSets": original.get("exerciseSets") or []}
    g = connect(ask_password=args.ask_password)
    write_sets(g, args.activity_id, payload)
    state = load_state()
    state["synced"] = {k: v for k, v in state["synced"].items()
                       if v != str(args.activity_id)}
    save_state(state)
    log(f"Activity {args.activity_id} restored from {backups[0].name}")


def main():
    p = argparse.ArgumentParser(description="Copies your Hevy sets into your Garmin watch's strength activity.")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("login", aliases=["iniciar-sesion"], help="Log in to Garmin Connect and save the session token")
    sub.add_parser("logout", aliases=["cerrar-sesion"],
                   help="Delete the saved session token").set_defaults(func=cmd_logout)
    ask_help = "Ask for your Garmin email and password on this run and save no session token"
    for name, alias, help_text in (("map", "mapeo", "Show how exercises are translated"),
                                   ("sync", "sincronizar", "Copy Hevy sets to Garmin")):
        sp = sub.add_parser(name, aliases=[alias], help=help_text)
        sp.add_argument("--csv", help="Path to the CSV (default: the newest one in your downloads folder)")
        sp.add_argument("--days", "--dias", type=int, default=DAYS_BACK, help="Only the last N days")
        sp.set_defaults(func=cmd_map if name == "map" else cmd_sync)
        if name == "sync":
            sp.add_argument("--apply", "--aplicar", action="store_true",
                            help="Really write (without it, it's a dry run)")
            sp.add_argument("--ask-password", "--pedir-contrasena", action="store_true", help=ask_help)
    ss = sub.add_parser("search", aliases=["buscar"], help="Search Garmin's exercise catalog")
    ss.add_argument("words", nargs="+", help="Words to look for, e.g.: search cat camel")
    ss.set_defaults(func=cmd_search)
    sr = sub.add_parser("restore", aliases=["restaurar"], help="Undo the changes to an activity")
    sr.add_argument("activity_id")
    sr.add_argument("--ask-password", "--pedir-contrasena", action="store_true", help=ask_help)
    sr.set_defaults(func=cmd_restore)
    sub.choices["login"].set_defaults(func=cmd_login)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
