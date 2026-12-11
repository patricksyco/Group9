# Group 9 - Library Usage Data Warehouse (FA1)

| Folder / file | What it is |
|---|---|
| `Group09_LibraryDW/` | **The submission** (structure required by the brief); see its README |
| `Group09_LibraryDW.zip` | The same folder zipped, for eLearning upload |
| `build_tools/` | Generators for the synthetic source data, diagrams, PDF documents and the presentation |
| `run_all.py` | Rebuilds everything and re-creates the zip (`--new-data` also regenerates the sources) |

Quick start (warehouse, analytics, dashboards, tests):
```powershell
cd Group09_LibraryDW
python run_pipeline.py
```
Full rebuild including documents (needs Microsoft Word) and slides (needs Node.js; run `npm install` in `build_tools` once):
```powershell
python run_all.py
```
Backups and the backup encryption key (`07_Security_Documentation/scripts/backups/`, `backup.key`) are created locally
and are excluded from Git and from the zip on purpose.
