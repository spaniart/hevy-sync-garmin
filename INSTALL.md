# hevy-sync-garmin: installation and usage guide (Linux)

[Español](INSTALACION.md) | **English**

Step-by-step guide to install and use the script on Linux. The commands are tested on Kali Linux and work the same on Debian, Ubuntu and their derivatives.

The order is: **1)** prepare the system, **2)** download and install, **3)** choose how to log in to Garmin, **4)** check your exercises, **5)** sync, **6)** automate (optional) and **7)** keep it up to date.

---

## Part 1 — Prepare the system

### 1.1 Check Python and git

```bash
python3 --version
git --version
```

- `python3 --version` shows your Python version. You need **3.12 or later**.
- `git --version` shows your git version; git is what you'll download the repository with. If either says `command not found`, install it in the next step.

### 1.2 Install what's missing

```bash
sudo apt update
sudo apt install git python3-venv
```

- `sudo apt update` downloads the up-to-date list of packages. It doesn't install anything.
- `sudo apt install git python3-venv` installs git and the module that creates Python virtual environments. If you already have them, apt says so and does nothing.

---

## Part 2 — Download and install

### 2.1 Download the repository

```bash
git clone https://github.com/spaniart/hevy-sync-garmin.git ~/proyectos/hevy-sync-garmin
cd ~/proyectos/hevy-sync-garmin
```

- `git clone` downloads the repository into `~/proyectos/hevy-sync-garmin`. You can choose another folder, but don't use `~/hevy-sync-garmin`: that's where the script keeps its data (session token, backups, log), and it's better to keep the two apart.
- `cd` moves into the folder. Everything below is run from here.

### 2.2 Create and activate the virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

- `python3 -m venv .venv` creates a separate Python inside the `.venv` folder. You need it because many distributions don't let you install libraries with `pip` into the system Python (you'd see the error `externally-managed-environment`).
- `source .venv/bin/activate` activates it: `(.venv)` appears in front of your prompt. **Activate it every time you open a new terminal.** To leave it, run `deactivate`.

### 2.3 Install the libraries

```bash
pip install -r requirements.txt
```

- Installs what `requirements.txt` lists: `garminconnect` (the connection to Garmin) and `curl_cffi` (makes the requests look like Chrome's). It should end with `Successfully installed ...`.

---

## Part 3 — Choose how to log in to Garmin

The script can work in two ways. **Your Garmin password is never stored in either.**

| | Option A: saved session (default) | Option B: log in every time |
|---|---|---|
| How | Log in once with `login`; the script saves a **session token** | Add `--ask-password` to `sync` and `restore` |
| What's stored on disk | The token in `~/hevy-sync-garmin/tokens` | Nothing |
| Password and MFA code | Only once, until the token expires | On every run |
| Works with cron | Yes | No (there's nobody to type the password) |

### Option A: saved session

```bash
python hevy_sync_garmin.py login
```

- Asks for your Garmin email and password. The password isn't shown while you type and **isn't stored**. If you use two-step verification, it asks for the MFA code.
- Saves a **session token** in `~/hevy-sync-garmin/tokens`. That token gives access to your account: treat it like a password and never share it.
- If it works, you'll see `Logged in as Your Name`. From then on, `sync` and `restore` use the token without asking anything.

### Option B: log in every time

```bash
python hevy_sync_garmin.py sync --ask-password
```

- `--ask-password` asks for your email, password (and MFA code if needed) on that run only. The session lives in a temporary folder that is **deleted when the script ends**, so nothing is left on disk.
- It also works with `restore`: `python hevy_sync_garmin.py restore <id> --ask-password`.
- Logging in very often can make Garmin slow you down temporarily (error `429 Too Many Requests`). If that happens, wait a while before trying again.

### Switching from A to B: delete the saved session

```bash
python hevy_sync_garmin.py logout
```

- Deletes `~/hevy-sync-garmin/tokens`. From then on, use `--ask-password`, or run `login` again to go back to option A.
- If it mentions a `~/.garminconnect` folder, that's the default token folder of the Garmin library, possibly from other tools. Delete it too (`rm -r ~/.garminconnect`) if you don't use it for anything else.

---

## Part 4 — Check your exercises

### 4.1 Export the CSV from Hevy

In the Hevy app: **Profile → Settings → Export & Import Data → Export Workouts**. Move the file to your Linux **downloads folder** (`~/Downloads`, or `~/Descargas` on a desktop set up in Spanish): by email, Google Drive, or from Hevy's website in the browser. The script automatically picks the newest Hevy CSV in that folder.

Check it's there:

```bash
ls -l ~/Downloads/*.csv ~/Descargas/*.csv 2>/dev/null
```

- Lists the CSV files in both possible folders. `2>/dev/null` hides the warning for the folder that doesn't exist.

The workout must also be recorded on the watch as **Strength Training**, and must have started no more than 90 minutes before or after the Hevy one.

### 4.2 See how each exercise is translated

```bash
python hevy_sync_garmin.py map
```

- Downloads Garmin's exercise catalog and shows the Garmin exercise chosen for each Hevy exercise. The **HOW** column says how it was chosen:
  - `manual`: from your mapping file.
  - `automatic (0.xx)`: by similarity with the catalog (1.0 or more is a very good match).
  - `category only`: only the muscle group was found.
  - `fallback`: nothing was found; it goes to `TOTAL_BODY`.
- It doesn't connect to your Garmin account or change anything.

### 4.3 Fix custom exercises

The automatic translation looks for **English words** (*bench*, *press*, *curl*...). It works well for Hevy's built-in exercises, but not for exercises you created yourself in Hevy, especially if you named them in another language. You fix those once, in a mapping file.

**Which ones to fix:** every `fallback` and `category only`. Check the `automatic` ones too: a machine exercise can be matched with a band exercise, for example.

**1. Find the right Garmin name**

```bash
python hevy_sync_garmin.py search cat camel
python hevy_sync_garmin.py search bench press
```

- `search` lists every catalog entry containing all the words you give it, as `CATEGORY/EXERCISE`. Use short English words (`curl` rather than `curls`).
- If nothing fits exactly, a category on its own (for example `WARM_UP` or `BENCH_PRESS`) is a valid choice.

**2. Write it in your mapping file**

The first time, start from the template that `map` generates:

```bash
cp ~/hevy-sync-garmin/suggested_mapping.json ~/hevy-sync-garmin/custom_mapping.json
nano ~/hevy-sync-garmin/custom_mapping.json
```

- `cp` copies the suggested mapping as your own mapping. Do this only once: later, edit `custom_mapping.json` directly, or you'll overwrite your fixes.
- `nano` opens it for editing. Save with **Ctrl+O** and Enter, exit with **Ctrl+X**.

Each line is `"name in Hevy": "CATEGORY/EXERCISE"`:

```json
{
  "Estiramiento gato camello": "WARM_UP/CAT_CAMEL",
  "Rotacion de raquis": "WARM_UP/THORACIC_ROTATION",
  "Chest Press (Machine)": "BENCH_PRESS"
}
```

- The name on the left must match Hevy **exactly**: capitals, accents and spaces included. Copy it from `suggested_mapping.json`, not from the `map` table, which cuts long names.

**3. Check it**

Run `map` again. The exercises you fixed should say `manual`. If one says `manual (NOT in Garmin's catalog!)`, the name on the right has a typo: look it up again with `search`.

When you create a new exercise in Hevy later, repeat these steps for that exercise only.

---

## Part 5 — Sync

### 5.1 Dry run (changes nothing)

```bash
python hevy_sync_garmin.py sync
```

- Matches each Hevy workout from the last 14 days with a watch activity and shows which sets it would write and in which mode:
  - `fill`: the watch recorded the same number of sets as Hevy, so its timings are kept.
  - `replace`: the numbers differ, so the Hevy sets are spread evenly over the session.
- **It doesn't touch Garmin.** Check that each workout is matched with the right activity. To try just one, limit the days: `python hevy_sync_garmin.py sync --days 2`.

### 5.2 Write for real

```bash
python hevy_sync_garmin.py sync --apply --days 2
```

- Same as the dry run, but this time it saves a backup to `~/hevy-sync-garmin/backups/`, writes the sets to Garmin and reads the activity again to check it.
- Start with `--days 2` so your first test touches a single activity.
- If everything works, you'll see `✓ Written and verified`.
- Open the activity in Garmin Connect (web or app) and check exercises, reps and weights. Garmin shows the exercise names in your account's language.
- With option B, add `--ask-password`: `python hevy_sync_garmin.py sync --apply --ask-password`.

### 5.3 If something goes wrong: undo

```bash
python hevy_sync_garmin.py restore 1234567890
```

- Replace the number with the activity id (it's in the script's output and in the Garmin Connect URL). It writes back the original sets from the oldest backup in `backups/`, and removes the activity from `state.json` so it can be synced again.

---

## Part 6 — Automate with cron (optional)

Only with **option A (saved session)**, and once Part 5 has gone well.

```bash
crontab -e
```

- Opens your list of scheduled tasks (*crontab*). The first time, it asks which editor to use: choose `nano`.

Add this line at the end, save (**Ctrl+O**, Enter) and exit (**Ctrl+X**):

```
0 */3 * * * $HOME/proyectos/hevy-sync-garmin/.venv/bin/python $HOME/proyectos/hevy-sync-garmin/hevy_sync_garmin.py sync --apply >/dev/null 2>&1
```

- `0 */3 * * *`: at minute 0, every 3 hours, every day.
- `.venv/bin/python`: uses the virtual environment's Python directly, so it doesn't need activating.
- `sync --apply`: syncs and writes.
- `>/dev/null 2>&1`: discards the screen output, since everything is already logged to `~/hevy-sync-garmin/sync.log`.
- If you cloned the repository somewhere else, change both paths. Paths are case-sensitive: `~/Proyectos` and `~/proyectos` are different folders.

To check it:

```bash
crontab -l
tail -n 20 ~/hevy-sync-garmin/sync.log
```

- `crontab -l` lists your scheduled tasks.
- `tail -n 20` shows the last 20 lines of the log. If the token expires, you'll see `No valid session` there: run `python hevy_sync_garmin.py login` again.

**Note:** cron can't export the Hevy CSV for you. After training, export it and leave it in your downloads folder; cron does the rest. Workouts already synced are recorded in `state.json` and never repeated.

---

## Part 7 — Keep it up to date

**To get the latest version:**

```bash
cd ~/proyectos/hevy-sync-garmin
git pull
source .venv/bin/activate
pip install --upgrade -r requirements.txt
```

- `git pull` downloads the changes from GitHub. Your data in `~/hevy-sync-garmin` (token, backups, `state.json`, mapping) lives outside the repository and isn't touched.
- The last line updates `garminconnect`, in case Garmin changes something and the library fixes it.

**If you change the code** (and the repository is yours):

```bash
git status
git add .
git commit -m "What I changed"
git push
```

- `git status`: what has changed (review it before going on). `git add .`: stages the changes. `git commit`: saves them with a message. `git push`: uploads them to GitHub.

---

## Troubleshooting

| Message | What to do |
|---|---|
| `externally-managed-environment` (when using pip) | Activate the virtual environment: `source .venv/bin/activate`. |
| `No valid session` | Run `python hevy_sync_garmin.py login` again, or add `--ask-password`. |
| `--ask-password needs a terminal` | `--ask-password` can't be used from cron. Use the saved session (option A) for cron. |
| `429 Too Many Requests` (when logging in) | Garmin is limiting logins. Wait a while; with option B, log in less often or switch to option A. |
| `Missing library` | Activate the virtual environment and install: `pip install -r requirements.txt`. |
| `Can't find any Hevy CSV` | The CSV isn't in your downloads folder. Move it there or use `--csv ~/path/file.csv`. |
| `no strength activity from the watch within ±90 min. Skipped.` | The watch didn't record "Strength Training" at that time, or the activity hasn't synced to Garmin Connect yet. |
| `Can't understand the date` | Hevy exported the date in a new format (for example, month names in a language other than English or Spanish): it has to be added to the script. |
| `✓ Written and verified` | All good. |
| `⚠ Garmin answered, but the check failed` | Check the activity in Garmin Connect and, if it's wrong, use `restore <id>`. |
| `ERROR while writing` | Nothing was changed; the backup is in `backups`. |
