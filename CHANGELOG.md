# Changelog

## [In Development] - Unreleased

<!--
> [!NOTE]
>

> [!TIP]
>

> [!IMPORTANT]
>

> [!WARNING]
>

> [!CAUTION]
>

Section Order:

### Added
### Fixed
### Changed

-->

<!-- AI Changes -->

<!-- Your changes go here -->

### Fixed

- Development dependencies: `minimatch` 11.0.10 → 11.0.31 in the root lockfile (Dependabot alert GHSA-p9q2-3w37-w9wr, CPU DoS); the app itself is not affected

## [2.5.3] - 2026-12-29

### Fixed

- Belt timer: ice belts respawn after 6 hours instead of 8

## [2.5.2] - 2026-12-27

### Changed

- ESI compatibility date raised to `2026-11-19`
- The translation scanner strips TypeScript with Vite; the unmaintained `i18next-scanner-typescript` is removed
- CI: pull requests test the required combinations and Python 3.14 (6 jobs instead of 16); all combinations and Alliance Auth 6 run weekly, by hand and in release pull requests
- Ruff replaces flake8, isort, black, pyupgrade, yesqa, black-disable-checker, pygrep-hooks and the pre-commit hooks `check-ast`, `debug-statements` and `check-builtin-literals`; `.flake8` and `.isort.cfg` move to `.ruff.toml`; pylint runs on all CPU cores (`--jobs=0`)

## [2.5.1] - 2026-12-20

### Changed

- Frontend: aa-geuthur-react 2.1.0, more contrast for small texts, tables can be sorted with the keyboard

## [2.5.0] - 2026-12-20

### Fixed

- Weblate project slug in `.make/config.ini` is `allianceauth` (was `alliance-auth`), so `Report-Msgid-Bugs-To` in the translation files points to the right Weblate page

### Changed

- Frontend: aa-geuthur-react 2.0.1, the language files are revalidated on every page load, so new translations show up without a hard reload

## [2.4.0] - 2026-12-12

### Added

- Mining Speed chart shows the compressed ISK value mined since the previous snapshot in the tooltip

### Fixed

- Income (ISK/h) and Income Compressed (ISK/h) showed ISK per second instead of ISK per hour

### Changed

- Ore snapshot shows prices per unit and the compressed value left in the belt
- README: new session screenshot, features list the unit prices, the compressed value left and the ISK mined between snapshots

## [2.3.0] - 2026-12-09

### Added

- Test: the English translation template must not contain `_plural` keys or a plain key next to its `_one`/`_other` forms (Weblate reports them as duplicate strings)

### Fixed

- Compressed price per m³ was 100 times too high (one unit of ore compresses to one compressed unit), and snapshots keep the market prices from snapshot time instead of current prices
- Security (dev only): `i18next-scanner` uses the app's i18next through `overrides` instead of its bundled i18next 23 (GHSA-6jcc-5g8w-32mx); new plural keys get `_one`/`_other` instead of `_plural`; minimatch 11.0.10 (GHSA-3924-r96c-gp9w)
- Log entries show the calling module again (e.g. `beltradar.tasks:45`) instead of `beltradar.providers` for every message: `AppLogger` names each entry after the module it comes from

### Changed

- Requires Alliance Auth 5.5 or newer and django-eveonline-sde 2.0 or newer
- Frontend: aa-geuthur-react 2.0.0
- README: new layout with feature table, screenshot grid, step-by-step installation, permission and settings tables with current defaults and an update guide; translation details for developers moved to CONTRIBUTING.md
- Frontend: `formatEta` and `renderHtml` live in `frontend/src/Utils/format.tsx` instead of aa-geuthur-react, which drops them (only this app used them)
- CI: checks run only on pull requests and pushes to `master`; the separate PyPI build test workflow is removed, `release.yml` builds the package on release
- CI: Python tests run on 3.12 to 3.14 (3.10 and 3.11 dropped) and also against MySQL 9.7
- Requires Python 3.12 or newer
- pre-commit targets Python 3.12 (pyupgrade, black, blacken-docs, pylint), `tox.ini` no longer lists Python 3.11
- API: the unreachable `basic_access` checks in `api/helpers/actions.py` are removed, `basic_access_required` already guards every endpoint
- Tests: new tox environment `allianceauth-development` (`make tox-tests-development`) and non-blocking CI job "AA Development" test against Alliance Auth 6 / Django 6

### Removed

- Unused legacy bundles: `aa-beltradar.js`, `aa-beltradar.css` and the templates in `templates/beltradar/bundles/`. React pages did not need them, and their `{% sri_static %}` fails under Alliance Auth 6 (django-sri 1.0). The shake animation of the error icon is now inline in `react_base.html`.

## [2.2.0] - 2026-11-24

### Added

- Updated translations from Weblate.

### Fixed

- Security: every API endpoint and the app page require `beltradar.basic_access`, checked centrally by `basic_access_required` (`api/auth.py`). Changing or deleting a session, its snapshots and its belt timer is limited to the owner and admins, and `modify_session` only accepts `is_public`.
- The app page (`react_base`) no longer fails with a server error for users without a main character; the unused `character_id` route is removed.
- Belt timers: only snapshots of the session owner or an admin set the automatic timer, a second session timer returns 400 instead of 500, and a session timer always belongs to the session owner.
- Security: a failed Discord webhook no longer logs the webhook URL (token). Invalid messages (`ValueError`/`TypeError` of `dhooks_lite`) are logged by type and not retried, and a webhook that still fails after the last retry ends with a warning instead of a failed task.
- Modals show the error text of the API again instead of "Unknown error" (`aa-geuthur-react` `^1.6.0`), and React Query no longer retries 4xx answers three times (`createQueryClient`, `^1.7.0`).
- Dev dependencies: `minimatch` 11 (GHSA-g3hv-75wg-m249) and `zod` 4.6.7 (GHSA-mrhx-c7xc-m3w5).
- Tests use their own Redis cache `KEY_PREFIX`, so ESI responses cached by a running testauth no longer override the pook responses.

### Changed

- `UserSettings.user` is now a `OneToOneField`. The migration `0014_remove_invalid_usersettings` keeps only the newest settings row per user and deletes rows without a user, `0015_alter_usersettings_user` changes the field (migration required).
- Every error response of the API (4xx) has the body `{"error": "<text>"}` (`ErrorSchema` in the OpenAPI schema) instead of `{"success": false, "message": ...}`; status codes and success answers are unchanged, and the interface shows the message of the API.
- Permissions are checked only through `General.objects` (new `has_basic_access`, `has_admin_access`, `has_management_access`), and a test compares every permission string in the code with `General.Meta.permissions`. `managers.py` is now the package `beltradar/managers/` with the access classes of the repository template; the access rules are unchanged.
- Discord notifications follow the aa-example building block: `send_user_notification` skips users with `disable_notifications` itself, and `UserSettings` moved to `models/general.py` (no migration).
- The create modals of the section headers are defined in the frontend (`modalConfig.tsx`); the menu endpoint no longer sends `modals`.
- Frontend on `aa-geuthur-react` 1.7 (`initI18n`, `useUserSettings`, badges, live status and design tokens from the package) with action buttons as `ButtonGroup`s; the live status tooltip "Last Fetch" is translated now.
- Frontend on `i18next` 27 and `react-i18next` 18: a missing or empty plural form falls back to the `_other` form of the same language instead of English.
- Tooling: Node 26 in CI and pre-commit, npm updates in root and `frontend/` (jsdom 31, jest-dom 8, stylelint 18). Stylelint now checks the source CSS in `frontend/src/` (the panel blur now also works in Chrome and Firefox), and eslint enforces the import order.
- Internal: `providers.py` aligned with the repository template (`ESI_RETRY_STATUS_CODES`, `is_retryable_esi_error`) and its tests taken over, the `AppLogger` is created only in `providers.py` (logger name now `beltradar.providers`), and the frontend API calls are split by area under `Api/calls/`.

### Removed

- The unused module `beltradar/decorators.py`.

## [2.1.0] - 2026-11-10

### Added

- Updated translations from Weblate.

### Fixed

- Admin access to all survey sessions and belt timers (`visible_to` and `manage_to`) now checks `beltradar.admin_access` instead of `taxsystem.admin_access`, which was a copy error from aa-taxsystem. Users with `beltradar.admin_access` now get the admin view as intended.
- Re-applied the real Weblate translations (about 21 to 24 per language, plus `cs` and `sk`) that were lost when the bundled package translations emptied the pre-filled values, so Weblate can rebase its branch again. Untranslated strings stay empty.
- Market price update no longer fails or stores `0.00` when an ESI entry has no `adjusted_price`; `EveMarketPrice.adjusted_price` is now nullable (migration required)
- Market price update no longer aborts when ESI returns a type missing from the local SDE; these types are skipped and logged as a warning, all other prices are still stored.
- Fixed `make coverage` exiting with 0 when tests failed. The reports are still created, and the target now exits with the status of the test run, or with the status of `coverage report` if the tests passed.
- Bumped the dev dependency `brace-expansion` in the root `package-lock.json` from 5.0.9 to 5.0.12 to close a Dependabot security alert (affected: >= 4.0.0, < 5.0.12). Only the lockfile changed.

### Changed

- Language files hold only real translations as Weblate writes them, missing keys fall back to English. `i18next-scanner` now maintains only `frontend/i18n/en/translation.json`; the empty placeholder values were removed from all other languages.
- Removed the unused property `EveMarketPrice.get_compressed_price`.
- Replaced `pook` with `pookx` in the test dependencies.
- Test factories for Alliance Auth (`UserFactory`, `EveCharacterFactory`, `add_character_to_user`, ...) now come only from `aa-evesde-factory`; the repo keeps just its own `UserMainFactory` and the Belt Radar model factories. Fixed the import section order of the test data module.
- Tables migrated to TanStack Table v9.
- Updated `vitest` and `@vitest/coverage-v8` to 5.0.5 (includes the security fix in `@vitest/mocker`).
- The ESI client now loads a bundled OpenAPI spec (`beltradar/openapi_2026-08-18.json`) instead of downloading it at runtime.
- Updated the ESI compatibility date from `2025-12-16` to `2026-08-18`.
- Removed the unused forms `UserSettingsForm`, `DeleteSnapshotForm`, `DeleteSessionForm`, `ModifySessionForm`, `DeleteBeltTimerForm`, `CreateTimerForm` and `ModifyBeltTimerForm`.
- Test base classes in `beltradar/tests/__init__.py` now match the repository template: `BeltRadarTestCase` was renamed to `AuthTestCase`.
- `aa-geuthur-react` raised to `^1.3.0`. The package bundles its own translations and registers them with i18next through `AaReactProvider`, so `Main.tsx` lists only the namespace `translation`, the copies under `beltradar/static/beltradar/i18n/<lng>/aa-geuthur-react.json` are removed and `make react-copy-translations` no longer copies them. Untranslated strings in `frontend/i18n/<lng>/translation.json` are empty instead of English (`i18next-scanner` writes the key as value only for `en`); `returnEmptyString: false` shows the English fallback at runtime. Translate on Weblate as before.
- The React frontend now uses the shared npm package [aa-geuthur-react](https://github.com/Geuthur/aa-geuthur-react) (1.2.0) instead of its own copies of the table, modal, loader, header, menu and util modules. The app structure follows the repository template (`Main.tsx`, `Routing.tsx`, `constants.ts`), the pages are wrapped by `AuthBase` of the package (`aa-react container`, 640 to 1280 px, `fluidOnSmallScreens` on phones), the navigation menu is the menu of the package, and the stylesheet and the ESLint import rule come from the package. Visible differences: the table footer of the package (page size, status and paging next to each other), flat section headers in the session view, and spinner and error icons in package size.
- API: the menu, user and settings endpoints follow the contract of `aa-geuthur-react`. `view/menu/` is now `menu/` and delivers `left_links` and `right_links` (the `modals` stay), `view/user/` is now `user/` and additionally delivers `corporation_id`, `corporation_name`, `alliance_id`, `alliance_name` and `is_admin` (the superuser flag; `notification` was removed), and `modify/user/settings/` was replaced by `GET settings/` and `PUT settings/` with a JSON body `{"disable_notifications": bool}`. The data endpoints (`view/session/...`, `view/public-sessions/` and so on) are unchanged.

### Removed

- CI: dropped the obsolete `libbz2-dev` install step.

## [2.0.1] - 2026-10-18

### Changed

- Replaced `<main>` and `<section>` layout elements with `react-bootstrap` `Card` and theme-compatible containers across all pages, headers, dashboards, and session components.
- Added comprehensive CSS design tokens and theme overrides in `index.css` and `beltradar.css` for full Flatly and Darkly Alliance Auth compatibility.

## [2.0.0] - 2026-10-06

> [!CAUTION]
> Please note that this release involves structural changes.
> All Survey Entries and Sessions will be removed.

### Added

- Survey snapshots can now be created and managed with raw Survey Scanner data via a dedicated modal.
- Snapshot selector and action buttons for managing mining survey snapshots in the session view.
- Dynamic belt size selection in the belt timer creation form based on the selected belt type.
- User settings page with notification preferences.
- Belt timer creation and deletion functionality directly in the session view header and dashboard.
- Automatic locale detection matching Django's language settings for date, time, and duration formatting.

### Changed

- Modernized user interface using the Alliance Auth design system (`aa-panel`, `aa-table`, and status badges).
- Session view refreshes automatically every 30 seconds with a live status indicator.
- Belt timers are now automatically created once only 10% of the initial belt volume remains.
- Redesigned User Settings page with modern panel styling.
- Standalone belt timers can now be edited with dynamic ETA recalculation, while session-linked timers support visibility toggling (`is_public`).
- Updated and expanded German translations across all forms and views.

### Fixed

- Mining speed per snapshot was calculated against the first snapshot instead of the directly preceding one.
- Session speed, ETA and income calculations were distorted by pauses between snapshots; they are now calculated based on active mining intervals.
- Fixed inaccurate belt type and size resolution in the session view.
- Prevented duplicate session data reloads.

## [1.0.1] - 2026-09-05

## [1.0.0] - 2026-09-05

> [!CAUTION]
> Please note that this release involves structural changes.
> All Survey Entries and Sessions will be removed.

### Fixed

- Session management icons with permission checks for modify and delete actions
- TrafficContainer Error Response
- AttributeError if User has no Main Character
- Permission Issues

### Added

- Session and BeltTimer modification functionality, including forms and modals
- Public Icon in Session Views
- "is_public" field for Session Model
- Dynamic Belt & Snapshot Management
- Belt Timer Creation Triggered by 4 Submitted Surveys (Auto Timer)
- `BeltSurveySnapshot` Model
- BeltTimer Filter for expired timers
- Belt Type & Belt Size Expection
- Bootstrap5 Tooltip to Progress Bar
- "Export to CSV" function

### Changed

- Public Session will only display if `is_public` is `true`
- Create Timer & Session now are interactive
- Optimized DataTables CSS
- Refactor Belt Radar Models & Managers
- Convert Raw Numbers to Int for better readability
- ETA will display 'Done' if it is in the past
- permission checks to return None for not found cases and update related error handling in API endpoints
- Belt Respawn Timers Can Now Be Created Without a Session Assignment

## [0.5.1] - 2026-08-08

### Added

- Traffic Chart

### Changed

- Moved Chart Generation from API Endpoint to Helper Function

## [0.5.0] - 2026-08-05

### Added

- `dhook-lite` dependency
- Discord Webhook support for Belt Timer Respawn
  - `BELT_RADAR_WEBHOOK_URL` Setting for Webhook Support

### Changed

- `DownTimeError` Will no longer send out warning logs
- Refactor templates & url viewnames
- Added `User` Field in Belt Timer Model
- Optimized JS Function `updateBeltSizeChoices`
- Belt Timer no longer assign to a session
- Renamed `All Sessions` to `Belt Radar`
- Renamed `My Sessions` to `My Belt Radar`
- Refactor `BeltSurveySession`
- Moved "Estimated Finish" time to ETA:

### Removed

- `session` field from Belt Timer Model

## [0.2.0] - 2026-08-02

### Added

- Belt Respawn Timer
  - Belt timer display in Session view showing estimated respawn time
  - Persistent timer state across sessions
  - Optional Discord Notification (default: true) can be disabled by user
- User Settings
  - Turnable Notification

### Changed

- pin `allianceauth` to `>=5.2`
- Update Authentication Foreign from AA v5.2
- `update_all_belt_radar` task interval from 12 Hours to 10 Minutes

## [0.1.0] - 2026-07-13

### Fixed

- Delete Session redirect
- 1406, "Data too long for column 'public_id' at row 1"
- Delete Session in "All Sessions" View

### Changed

- public_id has been shortened to 12 letters

## [0.0.9] - 2026-06-10

### Added

- Validate required fields in the survey form

### Changed

- Enhance survey form validation

## [0.0.8] - 2026-06-03

### Added

- User Sessions View
- Python 3.13 Support
- Compatibility to Alliance Auth v5

### Fixed

- Users not seeing Sessions from other users with permission

### Changed

- Enhance market price update task with retry mechanism

### Removed

- Compatibility to Alliance Auth v4

## [0.0.7] - 2026-05-25

### Added

- EveMarketPrice Model
- Update Market Price Task
- API Response Handling for Modals
- Shake Animation for Errors
- Custom AllianceAuth’s fetchGet & fetchPost implementations and added unified error response handling.
- Migration for EveMarketPrice

### Changed

- Unified Timestamp per Snapshot
- Optimized Charts
- Add Survey button now loads data interactively without page reload
- Performance Optimation for "Add Survey"
- Add Survey Button minimized and moved to Survey Table

### Fixed

- BS5 Tooltip in EvE Render Function
- Decimal Issue
- Empty Session Name

### Removed

- Add Survey view is now handled via modal

## [0.0.6] - 2026-05-17

### Added

- Back to Session button in "Add Survey" view
- many propterties for `BeltSurveySession`
- Loading Animation for new Data in "View Session"
- ApexCharts v5.12.0 for visualisation of Mining Data

### Changed

- Moved `mining_stats` function to managers
- Optimized Stats Calculation
- Optimized CSS

### Fixed

- Error Handling in API
- `get_owner_or_none` Error
- DataTable Issues
- Wrong deletion for "Delete Snapshot" button

## [0.0.5] - 2026-05-16

### Added

- `last_entry`, `last_entry_snapshot` to `BeltSurveySession` Model

### Changed

- Refine ore data parsing logic and improve error handling
- View Session now display only last Snapshot

### Fixed

- MultipleObjectsReturned in `get_owner_or_none`
- Overlapping Snapshot Hash

### Removed

- `latest_entries` from `BeltSurveySession` Model

## [0.0.4] - 2026-05-16

### Added

- Translation Files

## [0.0.3] - 2026-05-16

### Added

- Display estimated completion time for belt mining
- Display remaining volume and belt size information
- Show mining speed in m³/s
- Permission System to view and manage Survey Sessions
- Prepared Task Function

## [0.0.1] - 2026-05-14

### Added

- Initial public release

<!-- Links -->

[0.0.1]: https://github.com/Geuthur/aa-beltradar/compare/v0.0.1...v0.0.1 "v0.0.1"
[0.0.3]: https://github.com/Geuthur/aa-beltradar/compare/v0.0.1...v0.0.3 "v0.0.3"
[0.0.4]: https://github.com/Geuthur/aa-beltradar/compare/v0.0.3...v0.0.4 "v0.0.4"
[0.0.5]: https://github.com/Geuthur/aa-beltradar/compare/v0.0.4...v0.0.5 "v0.0.5"
[0.0.6]: https://github.com/Geuthur/aa-beltradar/compare/v0.0.5...v0.0.6 "v0.0.6"
[0.0.7]: https://github.com/Geuthur/aa-beltradar/compare/v0.0.6...v0.0.7 "v0.0.7"
[0.0.8]: https://github.com/Geuthur/aa-beltradar/compare/v0.0.7...v0.0.8 "v0.0.8"
[0.0.9]: https://github.com/Geuthur/aa-beltradar/compare/v0.0.8...v0.0.9 "v0.0.9"
[0.1.0]: https://github.com/Geuthur/aa-beltradar/compare/v0.0.9...v0.1.0 "v0.1.0"
[0.2.0]: https://github.com/Geuthur/aa-beltradar/compare/v0.1.0...v0.2.0 "v0.2.0"
[0.5.0]: https://github.com/Geuthur/aa-beltradar/compare/v0.2.0...v0.5.0 "v0.5.0"
[0.5.1]: https://github.com/Geuthur/aa-beltradar/compare/v0.5.0...v0.5.1 "v0.5.1"
[1.0.0]: https://github.com/Geuthur/aa-beltradar/compare/v0.5.1...v1.0.0 "v1.0.0"
[1.0.1]: https://github.com/Geuthur/aa-beltradar/compare/v1.0.0...v1.0.1 "v1.0.1"
[2.0.0]: https://github.com/Geuthur/aa-beltradar/compare/v1.0.1...v2.0.0 "v2.0.0"
[2.0.1]: https://github.com/Geuthur/aa-beltradar/compare/v2.0.0...v2.0.1 "v2.0.1"
[2.1.0]: https://github.com/Geuthur/aa-beltradar/compare/v2.0.1...v2.1.0 "v2.1.0"
[2.2.0]: https://github.com/Geuthur/aa-beltradar/compare/v2.1.0...v2.2.0 "v2.2.0"
[2.3.0]: https://github.com/Geuthur/aa-beltradar/compare/v2.2.0...v2.3.0 "v2.3.0"
[2.4.0]: https://github.com/Geuthur/aa-beltradar/compare/v2.3.0...v2.4.0 "v2.4.0"
[2.5.0]: https://github.com/Geuthur/aa-beltradar/compare/v2.4.0...v2.5.0 "v2.5.0"
[2.5.1]: https://github.com/Geuthur/aa-beltradar/compare/v2.5.0...v2.5.1 "v2.5.1"
[2.5.2]: https://github.com/Geuthur/aa-beltradar/compare/v2.5.1...v2.5.2 "v2.5.2"
[2.5.3]: https://github.com/Geuthur/aa-beltradar/compare/v2.5.2...v2.5.3 "v2.5.3"
[in development]: https://github.com/Geuthur/aa-beltradar/compare/v2.5.3...HEAD "In Development"
