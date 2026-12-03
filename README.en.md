# hevy-sync-garmin

[Español](README.md) | **English**

Copies the sets from your **Hevy** workouts (exercise, reps and weight) into the **Strength Training** activity recorded by your **Garmin** watch.

- **Doesn't create duplicate activities**: it fills in the one your watch recorded, so its heart rate, calories and training load stay intact.
- **No Hevy Pro needed**: it reads the CSV exported by the free app.
- **Runs on Linux** with Python 3.12 or later.

## How it works

1. You export your workouts from Hevy as a CSV.
2. For each workout, the script finds the watch's strength activity that started within ±90 minutes.
3. It backs up the watch's sets, writes the Hevy ones over them, and reads the activity back to check the result.

## Quick start

```bash
git clone https://github.com/spaniart/hevy-sync-garmin.git ~/proyectos/hevy-sync-garmin
cd ~/proyectos/hevy-sync-garmin
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python hevy_sync_garmin.py login
python hevy_sync_garmin.py sync
```

The last command is a dry run: it shows what it would write without changing anything. Step-by-step guide: **[INSTALL.md](INSTALL.md)**.

## Commands

| Command | What it does |
|---|---|
| `login` | Logs in to Garmin Connect and saves the session token |
| `logout` | Deletes the saved session token |
| `map` | Shows how each Hevy exercise is translated to Garmin's catalog |
| `search <words>` | Searches Garmin's catalog for an exercise name |
| `sync` | Dry run: shows what it would do, without changing anything |
| `sync --apply` | Writes the sets to Garmin |
| `restore <id>` | Undoes the changes to an activity |

Run them as `python hevy_sync_garmin.py <command>`. Options for `sync` and `map`: `--csv PATH` (by default, the newest Hevy CSV in your downloads folder) and `--days N` (default 14). Every command and option also has a Spanish name (`sincronizar --aplicar`, `mapeo`...): see the [Spanish README](README.md#órdenes).

## Logging in: saved session or every time

- **Saved session (default):** run `login` once. The script saves a session token in `~/hevy-sync-garmin/tokens` and reuses it. Needed for cron.
- **Every time:** add `--ask-password` to `sync` or `restore`. You type your email and password on that run, and nothing is saved. Use `logout` to delete a previously saved token.

Your Garmin password is never stored. Details in [INSTALL.md, Part 3](INSTALL.md#part-3--choose-how-to-log-in-to-garmin).

## Custom exercises

Exercises you create in Hevy (especially with non-English names) can't be matched automatically. Fix them once in `~/hevy-sync-garmin/custom_mapping.json`:

```json
{ "Estiramiento gato camello": "WARM_UP/CAT_CAMEL" }
```

Use `search` to find the right Garmin name, and `map` to check the result. Full guide in [INSTALL.md, Part 4](INSTALL.md#43-fix-custom-exercises).

## Languages and limits

- Works with Hevy and Garmin Connect in **English or Spanish**, in any combination: the CSV columns are always in English, and the script sends Garmin exercise *codes*, which Garmin Connect shows in your account's language.
- **Custom exercises** need a manual mapping unless their names use English words.
- **Dates** are read with English or Spanish month names only.
- **Garmin's catalog doesn't have everything** (for example, a machine chest press): use the category on its own.
- **Cardio inside a strength workout** may not show in Garmin Connect's list of sets. Record cardio as a separate activity.
- **Set timings** are only kept when the watch recorded the same number of sets as Hevy; otherwise the sets are spread evenly over the session.

## Safety

- **Dry run by default**: nothing is written without `--apply`.
- **Backup before every write**, in `~/hevy-sync-garmin/backups/`; `restore` brings it back.
- **The session token gives access to your Garmin account.** It lives outside the repository, and `.gitignore` blocks it anyway. Never share it.

## Compared with hevy2garmin

[hevy2garmin](https://github.com/drkostas/hevy2garmin) is the reference project for moving Hevy workouts to Garmin: far more complete, with different requirements (according to its documentation, December 2026).

| | hevy2garmin | hevy-sync-garmin |
|---|---|---|
| Hevy data | Hevy API: requires **Hevy Pro** | CSV from the **free** app |
| In Garmin | Creates a **new activity** by default; merging with the watch's is optional | **Only fills in** the watch's activity; never creates or deletes one |
| Heart rate and calories | Estimated calories; can add the watch's heart rate | The watch's own, untouched |
| Automation | Fully automatic (Vercel, GitHub Actions, cron, Docker) | Export the CSV by hand; optional cron |
| Setup | Python/npm packages, web dashboard, database for the cloud version | One Python file, two libraries |

**Use hevy2garmin** if you have Hevy Pro and want everything hands-off. **Use hevy-sync-garmin** if you use free Hevy, always record with your watch, and want to keep that activity intact.

## Credits

Original code, inspired by:

- [hevy2garmin](https://github.com/drkostas/hevy2garmin): syncs Hevy with Garmin Connect through the Hevy API.
- [strong-garmin-sync](https://github.com/3stacks/strong-garmin-sync): the same approach for the Strong app.
- [python-garminconnect](https://github.com/cyberjunky/python-garminconnect): the library used to connect to Garmin Connect.

## Disclaimer

- Uses Garmin Connect's **unofficial** API through python-garminconnect. Garmin may change it without notice.
- Personal project, not affiliated with Hevy or Garmin.
- **Built with the help of [Claude](https://claude.ai), Anthropic's AI assistant**: code, documentation and design decisions were developed in conversation with it. Review the code before trusting it with your account, as you would with any third-party script.
