<div align="center">

# ⛏️ AA Belt Radar

**Belt survey analyser for [Alliance Auth](https://gitlab.com/allianceauth/allianceauth).**
Paste your Mining Survey scans and see how fast you mine your belt, how much is left and when it will be empty.

[![Release](https://img.shields.io/pypi/v/aa-beltradar?label=release)](https://pypi.org/project/aa-beltradar/)
[![Python](https://img.shields.io/pypi/pyversions/aa-beltradar)](https://pypi.org/project/aa-beltradar/)
[![Django](https://img.shields.io/pypi/frameworkversions/django/aa-beltradar.svg?label=django)](https://pypi.org/project/aa-beltradar/)
[![License](https://img.shields.io/github/license/geuthur/aa-beltradar)](LICENSE)
<br>
[![Checks](https://github.com/Geuthur/aa-beltradar/actions/workflows/autotester.yml/badge.svg)](https://github.com/Geuthur/aa-beltradar/actions/workflows/autotester.yml)
[![codecov](https://codecov.io/gh/Geuthur/aa-beltradar/graph/badge.svg?token=cwR63HffuI)](https://codecov.io/gh/Geuthur/aa-beltradar)
[![pre-commit.ci status](https://results.pre-commit.ci/badge/github/Geuthur/aa-beltradar/master.svg)](https://results.pre-commit.ci/latest/github/Geuthur/aa-beltradar/master)
[![Translation status](https://weblate.geuthur.de/widget/allianceauth/aa-beltradar/svg-badge.svg)](https://weblate.geuthur.de/engage/allianceauth/)

[Features](#-features) · [Screenshots](#-screenshots) · [Installation](#-installation) · [Permissions](#-permissions) · [Settings](#%EF%B8%8F-settings) · [Updating](#-updating) · [Translations](#-translations)

![Belt Radar Session](https://raw.githubusercontent.com/Geuthur/aa-beltradar/master/docs/images/aa-beltradar-view-session.png)

</div>

______________________________________________________________________

## ✨ Features

|     | Area                 | What you get                                                                                                                                                              |
| :-: | :------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 📋  | **Survey sessions**  | Paste the "Mining Survey" text to add a snapshot to a session. Sessions are private or public; everyone who can see a session can add snapshots                           |
| 📈  | **Mining analytics** | Mining speed in m³/s, remaining volume, progress, finish ETA and the expected belt type and size, per session and per snapshot                                            |
| 💰  | **Ore value**        | Price per unit and income per hour for raw and compressed ore, plus the compressed value left in the belt, based on the average market prices from ESI at snapshot time   |
| 📊  | **Charts**           | "Mined %" per ore, plus volume left (m³) as columns and mining speed (m³/s) as a line over time, with the compressed ISK value mined between two snapshots in the tooltip |
| ⏱️  | **Belt timers**      | Respawn timers for asteroid, array, mercoxit and ice belts. Created by hand, or automatically once 10% of the first snapshot's volume is left                             |
| 🔔  | **Notifications**    | Alliance Auth notification (plus Discord direct message if a Discord bot is installed) when your timer has respawned, optional Discord webhook for public timers          |

**Everywhere**

- 🔄 Session pages reload their data every 30 seconds
- 🔕 Per-user setting to disable all notifications
- 🌍 Translated into several languages via Weblate

## 📸 Screenshots

<table>
  <tr>
    <td align="center"><img src="https://raw.githubusercontent.com/Geuthur/aa-beltradar/master/docs/images/aa-beltradar-index.png" alt="Belt Radar Dashboard" width="400"><br><b>Dashboard</b></td>
    <td align="center"><img src="https://raw.githubusercontent.com/Geuthur/aa-beltradar/master/docs/images/aa-beltradar-my-sessions.png" alt="Belt Radar My Sessions" width="400"><br><b>My Sessions</b></td>
  </tr>
</table>

## 📦 Installation

> [!IMPORTANT]
> **Requirements:** Alliance Auth **5.5** or newer, Python 3.12 to 3.14.
> AA Belt Radar uses [django-eveonline-sde](https://pypi.org/project/django-eveonline-sde/) for EVE static data and [django-ninja](https://pypi.org/project/django-ninja/) for its API; both are installed automatically.

### 1. Install the package

Activate the virtual environment of your Alliance Auth, then:

```shell
pip install aa-beltradar
```

### 2. Add the apps to `local.py`

```python
INSTALLED_APPS += [
    "eve_sde",  # skip if already installed
    "beltradar",
]

# Required by eve_sde, skip if already present
INSTALLED_APPS = ["modeltranslation"] + INSTALLED_APPS
```

### 3. Add the scheduled tasks to `local.py`

```python
if "beltradar" in INSTALLED_APPS:
    CELERYBEAT_SCHEDULE["AA Belt Radar :: Update Belt Radar"] = {
        "task": "beltradar.tasks.update_all_belt_radar",
        "schedule": 600,  # every 10 minutes
    }
    CELERYBEAT_SCHEDULE["AA Belt Radar :: Update Market Price"] = {
        "task": "beltradar.tasks.update_market_prices",
        "schedule": 86400,  # daily
    }

# Skip if you already have it
if "eve_sde" in INSTALLED_APPS:
    CELERYBEAT_SCHEDULE["EVE SDE :: Check for SDE Updates"] = {
        "task": "eve_sde.tasks.check_for_sde_updates",
        "schedule": crontab(minute="0", hour="12"),  # daily 12:00 UTC
    }
```

### 4. Migrate, load the SDE and collect static files

```shell
python manage.py migrate eve_sde   # skip if already migrated
python manage.py migrate beltradar
python manage.py esde_load_sde   # once, skip if already loaded
python manage.py aabeltradar_migrate_market_data   # once, loads the market prices from ESI
python manage.py collectstatic --noinput
```

### 5. Restart Alliance Auth

Restart your supervisor services (or containers) so the workers pick up the new tasks.

### 6. Give permissions

Give your members `beltradar.basic_access` (see [Permissions](#-permissions)).

<details>
<summary><b>Optional: own log file</b></summary>

Make sure Alliance Auth can write to the `log` folder.

```python
LOGGING["handlers"]["beltradar_file"] = {
    "level": "INFO",
    "class": "logging.handlers.RotatingFileHandler",
    "filename": os.path.join(BASE_DIR, "log/beltradar.log"),
    "formatter": "verbose",
    "maxBytes": 1024 * 1024 * 5,
    "backupCount": 5,
}
LOGGING["loggers"]["extensions.beltradar"] = {
    "handlers": ["beltradar_file"],
    "level": "DEBUG",
}
```

</details>

## 🔐 Permissions

> [!NOTE]
> Without `basic_access` nobody can use the app or its API. `manage_access` and `admin_access` do not include it.

| Permission      | Who should get it | Grants                                                                                      |
| :-------------- | :---------------- | :------------------------------------------------------------------------------------------ |
| `basic_access`  | All members       | Use the app, see their own and all public sessions and timers, manage their own             |
| `manage_access` | Nobody needed     | Defined, but no page or endpoint currently checks it; it does not change what a user can do |
| `admin_access`  | Admins            | See and manage all sessions and timers, including private ones of other users               |

## ⚙️ Settings

All settings are optional and go into `local.py`.

| Setting                      | Default        | Description                                                                                              |
| :--------------------------- | :------------- | :------------------------------------------------------------------------------------------------------- |
| `BELT_RADAR_APP_NAME`        | `"Belt Radar"` | Name of the app in the menu                                                                              |
| `BELT_RADAR_TASK_TIME_LIMIT` | `1200`         | Time in seconds after which a task times out                                                             |
| `BELT_RADAR_BULK_BATCH_SIZE` | `500`          | Database rows per batch when storing market prices. Lower it (e.g. `250`) on `max_allowed_packet` errors |
| `BELT_RADAR_WEBHOOK_URL`     | `None`         | Discord webhook URL for respawn notifications of public timers; needs `dhooks-lite` to be installed      |

## 🔄 Updating

```shell
pip install -U aa-beltradar
python manage.py migrate beltradar
python manage.py collectstatic --noinput
```

Then restart Alliance Auth. Check the [CHANGELOG](CHANGELOG.md) for breaking changes first.

## 🌍 Translations

[![Translations](https://weblate.geuthur.de/widget/allianceauth/aa-beltradar/multi-auto.svg)](https://weblate.geuthur.de/engage/allianceauth/)

Help translate AA Belt Radar into your language on [Weblate](https://weblate.geuthur.de/engage/allianceauth/).

## 🤝 Contributing

Bug reports and ideas are welcome in the [issues](https://github.com/Geuthur/aa-beltradar/issues). Before a pull request, please read the [contribution guidelines](CONTRIBUTING.md).

If you like the app, you can support it here:

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/W7W810Q5J4)
