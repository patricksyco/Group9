# Metabase dashboards - Group 9 Library DW

Web-based versions of the dashboards, built with **Metabase** (open-source edition, v0.65) on the same warehouse
(`03_Database_Files/library_dw.db`). Everything is created automatically through Metabase's REST API, so it can be
rebuilt at any time.

| Dashboard | For | Filters |
|---|---|---|
| 1. Executive dashboard | Library Director | Year |
| 2. Department dashboard | Heads of department | Department, Year |
| 3. Operational dashboard | Library staff | Month |
| 4. OLAP and analytics | Committee, analysts | - |
| My department - Computer Science / Engineering | Each head of department (own department only) | Year |

Screenshots are in `screenshots/`.

## Logins: each user has their own credentials
Every dashboard needs a login; public (no-login) links are switched off. `setup_metabase.py` creates one
Metabase account per warehouse user (`sec_app_user`), with the **same password as the library portal**:

| Metabase login | Role | Group | Sees |
|---|---|---|---|
| `dw_admin@group9.local` | admin | Administrators | everything |
| `director@group9.local`, `lib_analyst@group9.local` | analyst | DW Analysts | dashboards 1-4; may write SQL |
| `head_cs@group9.local` | dept_head | Dept head - Computer Science | only "My department - Computer Science" |
| `head_eng@group9.local` | dept_head | Dept head - Engineering | only "My department - Engineering" |

* The built-in **All Users** group has no access to any collection and may not write queries, so a new account
  sees nothing until it is put in a group.
* A head of department's dashboard has the department fixed in its SQL, and the group may not create queries,
  so it cannot be switched to another department (Metabase's open-source edition has no row-level sandboxing,
  so this is how row-level security is done here).
* To see the passwords (team only):
  ```powershell
  cd ..\..\07_Security_Documentation\scripts; python manage_users.py show
  ```
  They are stored in `user_credentials.json` (git-ignored, not in the submission zip). On a new computer,
  `python manage_users.py init` creates new ones; then run `python setup_metabase.py --accounts`.
* The setup administrator `admin@group9.local` (login in `tools\metabase\admin_login.json`) is used only by the
  scripts.

## Files
| File | Purpose |
|---|---|
| `start_metabase.ps1` | Starts Metabase on http://localhost:3000 |
| `setup_metabase.py` | Connects the warehouse; builds the collections, questions and dashboards; creates the user accounts and permissions (re-running rebuilds them). `--accounts` redoes only accounts and permissions |
| `take_screenshots.py` | Saves PNG screenshots of the dashboards (headless Microsoft Edge; public links exist only during the screenshots) |
| `metabase_links.json` | Dashboard addresses and the account list, without passwords (written by the setup script) |

## One-time installation (no admin rights needed)
1. Create the folder `D:\Bachelors\Data Mining\tools` with two sub-folders:
   * `jre\` - unzip the **Eclipse Temurin Java 21 JRE** for Windows x64 (https://adoptium.net) into it;
   * `metabase\` - put **metabase.jar** (open-source edition, https://www.metabase.com/start/oss/jar) into it.
2. Start Metabase (the first start takes 1-2 minutes):
   ```powershell
   powershell -ExecutionPolicy Bypass -File start_metabase.ps1
   ```
3. In a second terminal, build the dashboards:
   ```powershell
   python setup_metabase.py
   ```
   The first run creates a local administrator account. Its login is saved in `tools\metabase\admin_login.json`,
   outside this repository.
4. Open http://localhost:3000 and sign in with your own login (see the table above).

## After each ETL run
```powershell
python setup_metabase.py --refresh
```
Metabase reads a **snapshot copy** of the warehouse (`tools\metabase\data\library_dw_snapshot.db`), so it never locks
the file that the ETL rebuilds. `--refresh` takes a new snapshot and re-syncs.

## Notes
* The question SQL is the same portable SQL as `05_Analytics_Package/business_queries.sql`.
* Colours match the Excel dashboards: blue = physical loans, orange = digital downloads, green = room bookings.
  Metabase's open-source edition does not allow custom fonts or logos, so the Metabase screens use Metabase's own
  font; the group details are in each dashboard's header card.
* If Java fails with `SocketException: Invalid argument: connect`, keep the `-Djdk.net.unixdomain.tmpdir` option in
  `start_metabase.ps1`. It gives Java a short temporary path for its internal sockets.
