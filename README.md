# BI Guardian

Checks your Power BI files and data files, finds problems, and explains how to fix them.
Everything runs on your own computer.

## How to run (easy way)
Double-click `run.bat`. The first time it installs what it needs (1 to 2 minutes).
The dashboard opens in your browser: http://127.0.0.1:8000/dashboard

## How to run (manual way, VS Code terminal)
```powershell
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env
python -m uvicorn app.main:app --reload
```
Next time you only need the last 2 lines (activate, then uvicorn).
Stop the server with Ctrl+C.

## What you can import
| File | What BI Guardian does |
|---|---|
| .pbix / .pbit | Checks pages, visuals, slicers and Power Query code (your data is not read) |
| CSV / Excel / JSON data files | Checks missing values, duplicates, wrong spelling, text in number columns |
| Refresh history, pipeline runs, capacity files | Finds failed refreshes, failed pipelines, high capacity use |

## Dashboard buttons
Import file, Export CSV, Print / PDF, Dark mode, Clear data, Refresh.

## Folders
- app/            the program
- app/static/     the dashboard page
- data/import/    imported results are kept here (Clear data empties it)
- tests/          automatic tests: python -m unittest discover tests

## Settings (.env file)
- DATA_MODE=csv     use imported files (default)
- USE_AI=false      no AI is used (safe). Set true only if your company allows it.
