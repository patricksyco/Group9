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

Screenshots of all four are in `screenshots/`.

## Files
| File | Purpose |
|---|---|
| `start_metabase.ps1` | Starts Metabase on http://localhost:3000 |
| `setup_metabase.py` | Connects the warehouse and builds the collection, 37 questions and 4 dashboards (re-running rebuilds them) |
| `take_screenshots.py` | Saves PNG screenshots of the dashboards (headless Microsoft Edge) |
| `metabase_links.json` | Links to the dashboards on this computer (written by the setup script) |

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
4. Open the links printed by the script, or http://localhost:3000.

## After each ETL run
```powershell
python setup_metabase.py --refresh
```
Metabase reads a **snapshot copy** of the warehouse (`tools\metabase\data\library_dw_snapshot.db`), so it never locks
the file that the ETL rebuilds. `--refresh` takes a new snapshot and re-syncs.

## Notes
* The public links are read-only and open without logging in, but only on this computer (localhost).
* The question SQL is the same portable SQL as `05_Analytics_Package/business_queries.sql`.
* Colours match the Excel dashboards: blue = physical loans, orange = digital downloads, green = room bookings.
  Metabase's open-source edition does not allow custom fonts or logos, so the Metabase screens use Metabase's own
  font; the group details are in each dashboard's header card.
* If Java fails with `SocketException: Invalid argument: connect`, keep the `-Djdk.net.unixdomain.tmpdir` option in
  `start_metabase.ps1`. It gives Java a short temporary path for its internal sockets.
