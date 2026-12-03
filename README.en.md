# hevy-sync-garmin

[Español](README.md) | **English**

Copies the sets from your **Hevy** workouts (exercise, reps and weight) into the **Strength** activity recorded by your **Garmin** watch, without creating duplicate activities and keeping the heart rate, calories and training load.

No Hevy Pro needed: it uses the CSV exported by the free app.

Runs on **Linux** with Python 3.12 or later.

## How it works

1. You export the CSV from Hevy (Profile → Settings → Export & Import Data → Export Workouts) and save it in your downloads folder.
2. The script groups the sets by workout.
3. It looks in Garmin Connect for the strength activity that started around the same time (±90 min).
4. It saves a backup of the watch's sets and writes the Hevy sets over them, using the same service as the "Edit Sets" screen in Garmin Connect.
5. It reads the activity again to check that the change was saved.

## Installation

```bash
git clone https://github.com/spaniart/hevy-sync-garmin.git ~/proyectos/hevy-sync-garmin
cd ~/proyectos/hevy-sync-garmin
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python hevy_sync_garmin.py login
```

The virtual environment (`.venv`) keeps the libraries apart from the system Python, which many distributions (Debian, Ubuntu, Kali...) don't let you change with `pip`. Activate it with `source .venv/bin/activate` every time you open a new terminal.

Your Garmin password is not stored; only a session token in `~/hevy-sync-garmin/tokens`.

Used it under its old name, `hevy_a_garmin`? On its first run the script moves your `~/hevy_a_garmin` data folder to `~/hevy-sync-garmin` and renames its files: nothing is lost.

Step-by-step guide (in Spanish): [INSTALACION.md](INSTALACION.md).

## Usage

| Command | What it does |
|---|---|
| `python hevy_sync_garmin.py login` | Logs in to Garmin Connect (only once) |
| `python hevy_sync_garmin.py map` | Shows how each Hevy exercise is translated to Garmin's catalog |
| `python hevy_sync_garmin.py search <words>` | Searches Garmin's catalog for an exercise name |
| `python hevy_sync_garmin.py sync` | Dry run: shows what it would do, without changing anything |
| `python hevy_sync_garmin.py sync --apply` | Writes the sets to Garmin |
| `python hevy_sync_garmin.py restore <id>` | Undoes the changes to an activity |

Options: `--csv PATH` to choose the file (by default, the most recent Hevy CSV in your downloads folder, `~/Downloads` or whatever your desktop calls it) and `--days N` to limit to the last N days (default 14).

The commands of the first version, in Spanish (`mapeo`, `sincronizar`, `--aplicar`, `--dias`, `buscar`, `restaurar`), still work.

### Custom exercises (and fixing the translation)

The script translates each Hevy exercise to Garmin's catalog by looking for English words (*bench*, *press*, *curl*...). That works well for Hevy's built-in exercises, but **not for the exercises you create yourself** in Hevy, especially if you named them in another language: those end up as `fallback` (`TOTAL_BODY`). You fix them once in a mapping file, and from then on they're always copied correctly.

**1. See which exercises need fixing**

```bash
python hevy_sync_garmin.py map
```

Look at the **HOW** column. `fallback` (nothing found) and `category only` (only the muscle group) are the ones to fix. An `automatic` match can also be wrong (for example, a machine exercise matched to a band exercise), so check those too.

**2. Find the right Garmin name**

```bash
python hevy_sync_garmin.py search cat camel
python hevy_sync_garmin.py search bench press
```

`search` lists every entry in Garmin's catalog that contains all the words you give it, in the format `CATEGORY/EXERCISE`. Use English words and keep them short (`curl` rather than `curls`). If nothing fits exactly, a category alone (for example `WARM_UP` or `BENCH_PRESS`) is a valid choice.

**3. Write it in your mapping file**

The first time, start from the template that `map` generates:

```bash
cp ~/hevy-sync-garmin/suggested_mapping.json ~/hevy-sync-garmin/custom_mapping.json
nano ~/hevy-sync-garmin/custom_mapping.json
```

Each line is `"name in Hevy": "CATEGORY/EXERCISE"`:

```json
{
  "Estiramiento gato camello": "WARM_UP/CAT_CAMEL",
  "Rotacion de raquis": "WARM_UP/THORACIC_ROTATION",
  "Chest Press (Machine)": "BENCH_PRESS"
}
```

- The name on the left must match Hevy **exactly**: capitals, accents and spaces included. Copy it from `suggested_mapping.json`, not from the `map` table, which cuts long names.
- Save with **Ctrl+O** and Enter, exit with **Ctrl+X**.

**4. Check it**

Run `map` again. The exercises you fixed should say `manual`. If one says `manual (NOT in Garmin's catalog!)`, the name on the right has a typo: look it up again with `search`.

When you create a new exercise in Hevy later, repeat these steps for that exercise only: add one line to `custom_mapping.json`.

### Automating with cron

```bash
crontab -e
```

and add this line (adjust the path if you cloned it somewhere else):

```
0 */3 * * * $HOME/proyectos/hevy-sync-garmin/.venv/bin/python $HOME/proyectos/hevy-sync-garmin/hevy_sync_garmin.py sync --apply >/dev/null 2>&1
```

It runs every 3 hours with the virtual environment's Python (no need to activate it) and logs what it does to `~/hevy-sync-garmin/sync.log`. You still have to export the Hevy CSV to your downloads folder by hand.

## Languages and limits

**Languages:** it works with Hevy and Garmin Connect in English or Spanish, in any combination. The CSV columns are always in English, Hevy exports its built-in exercises with their English names, and the script sends Garmin exercise *codes*, which Garmin Connect shows in your account's language.

**Known limits:**

- **Custom exercises** (the ones you create in Hevy) are only matched automatically if their names use English words. Otherwise they need a line in `custom_mapping.json` (see [Custom exercises](#custom-exercises-and-fixing-the-translation)).
- **Dates** are read with English or Spanish month names only. A CSV exported with month names in another language will fail with `Can't understand the date`.
- **Garmin's catalog doesn't have everything.** Some exercises have no equivalent (for example, a machine chest press): use the category alone.
- **Cardio inside a strength workout** (running, rowing machine...) is written to Garmin, but Garmin Connect may not show it in the list of sets. Record cardio as a separate activity on your watch.
- **Set timings** are only kept when the watch recorded the same number of sets as Hevy (`fill` mode). Otherwise, the sets are spread evenly over the session (`replace` mode).

## Safety

- The `~/hevy-sync-garmin/tokens` folder gives access to your Garmin account: never share it. It lives outside the repository, and `.gitignore` blocks it anyway.
- A backup is saved in `~/hevy-sync-garmin/backups/` before every write, and `restore` brings it back.

## Differences from hevy2garmin

[hevy2garmin](https://github.com/drkostas/hevy2garmin), by drkostas, is the reference project for moving Hevy workouts to Garmin. It is far more complete, but has different requirements. This table summarizes the differences according to its documentation (December 2026):

| | hevy2garmin | hevy-sync-garmin |
|---|---|---|
| **Hevy data** | Official Hevy API: requires **Hevy Pro** | CSV exported by the **free** app |
| **What it does in Garmin** | By default it **creates a new activity** (FIT file). Merging with the watch activity is optional, and one of its strategies replaces the watch activity with another one | **Never creates or deletes activities**: it only writes the sets inside the strength activity recorded by the watch |
| **Heart rate and calories** | Estimates calories with a formula and can add the watch's heart rate | The watch's own, untouched (training effect too) |
| **Matching the watch** | At least 70% time overlap | Start time within ±90 minutes |
| **Automation** | Syncs on its own (Vercel, GitHub Actions, cron, Docker) | Manual: export the CSV and run the script (or schedule it with cron) |
| **Setup** | Python and npm packages, web dashboard (Next.js) and a database for the cloud version | A single Python file and two libraries |
| **Exercises** | 433+ ready-made mappings | Automatic translation against Garmin's catalog + `custom_mapping.json` to fix it |
| **Write safety** | `--dry-run` mode | Dry run by default, backup before every write, check afterwards and a `restore` command |

**Which one to use?**

- **hevy2garmin** if you have Hevy Pro and want everything to sync on its own, hands-off.
- **hevy-sync-garmin** if you use free Hevy, always record the workout with your watch, and want to keep that activity intact (heart rate, calories and training load) with a small script you can read from start to finish.

## Credits

Original code, inspired by the ideas of these projects:

- [hevy2garmin](https://github.com/drkostas/hevy2garmin): syncs Hevy with Garmin Connect through the Hevy API (requires Hevy Pro), creating new activities or enhancing the watch's.
- [strong-garmin-sync](https://github.com/3stacks/strong-garmin-sync): the same approach for the Strong app.
- [python-garminconnect](https://github.com/cyberjunky/python-garminconnect): the library we use to connect to Garmin Connect.

## Disclaimer

Uses Garmin Connect's **unofficial** API through [python-garminconnect](https://github.com/cyberjunky/python-garminconnect). Garmin may change it without notice. Personal project, not affiliated with Hevy or Garmin.
