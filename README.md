# MahaCAP · Engineering cutoff explorer

Compare your percentile with published Maharashtra CAP cutoffs. Choose a round from 2026–27 or 2025–26 and select 1–6 seat types. Rank up to 6 cities and 12 branches, or choose **All** in either list. The app keeps your preference order and links each result to the source PDF. You can enable Ollama for the introductory wording.

**Important** – A past cutoff is a historical observation. It does not establish current eligibility, predict a seat, or account for tie-breaking, changes in intake or changes in counselling rules. Check the current admission brochure and seat matrix before advising students.

## 1. Start here

Use 64-bit Python 3.12 or 3.13 from [python.org](https://www.python.org/downloads/). On Windows enable “Add Python to PATH”. Stop any earlier copy with Ctrl+C. Extract the entire ZIP into a separate folder, then open the folder containing app.py in VS Code. Use a writable folder. The first install needs internet access. All eight PDFs, 204,677 cutoff records and the branch vectors are ready to use. You can skip the import in section 4. Docker, a Qdrant server, API keys and a GPU are optional.

- On Windows, double-click **start-windows.bat**.
- On macOS or Linux, open Terminal in the folder and run **sh start.sh**.
- Allow time to install packages and build the local index. Keep the terminal open. Once it says “Running on”, open **http://127.0.0.1:5050**. Use Ctrl+C in the terminal to stop the server.
- You can use the same launcher next time. To upgrade dependencies after editing requirements.txt, rerun the manual pip command.

### Manual setup in Windows PowerShell

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
~~~

### Manual setup on macOS or Linux

~~~sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python app.py
~~~

For the remaining commands, replace **python** with **.venv/bin/python** on macOS/Linux or **.\.venv\Scripts\python.exe** on Windows. Alternatively activate the environment first.

## 2. Try the five filters

1. Enter your CET percentile. Choose a year and CAP round. The dropdown lists rounds I–IV for 2026-27 first, followed by rounds I–IV for 2025-26. Selecting a report enables seat, city and branch choices.
2. In **Choose your Seat-Type**, select 1–6 different codes that apply to you. No code is preselected. At six, remove a code with × before adding another. Open **Code guide** to search by code or meaning. Verify eligibility using the current brochure.
3. For **City Preference**, pick 1–6 locations or **All**. For **Branch Preference**, pick 1–12 exact branch names or **All**. Use the arrows to change the order or × to remove a choice. Choosing **All** replaces that list. Choosing a specific option afterwards starts a new list in that field.
4. Click **Find cutoffs**. Results follow your city order, then your branch order, then the highest matching cutoff. Choosing **All** skips ranking for that field. If both are **All**, the highest matching cutoff appears first. The percentile, report and seat type still apply.
5. Read the five-digit **College code** above each college name. Expand the separate **Choice code** to see seat pool, university information where published and merit number. The plus value is the percentile-point margin. Click the page number to verify the original PDF. **Export CSV** includes all matching rows across pages. Import the institute and choice codes as text in spreadsheets to preserve leading zeros.
6. **Reset** clears all filters and results. The first two fields show “Enter your CET percentile...” and “Choose the year / CAP Round...”. The seat list stays empty after you select a report until you choose a code.

### Check the data with two examples

- Choose **2026-27 / III**, enter **88.56** and use **GOPENH** alone. Select Pune, then Baramati. Choose “Artificial Intelligence and Data Science” followed by “Artificial Intelligence (AI) and Data Science”. Expect seven matches. The first is Anantrao Pawar College of Engineering & Research, Pune, college code **06794**, choice code **0679499510**, cutoff **85.9241674** on page **1315**.
- Choose **2025-26 / I**, enter **92.50** and use **GOPENS**, Amravati and Civil Engineering. Government College of Engineering, Amravati has a cutoff of **88.9550679** on page **1**.

## 3. How the choices work

- Cities, branches and seat types reflect the selected report. Changing rounds keeps only choices present in the new report. A missing cutoff never counts as zero. Some combinations have no record.
- The printed seat code, pool and stage describe historical allocation. These may include conversion stages and do not decide eligibility. All applicable pool and stage rows for selected codes remain visible.
- **institute_cities.csv** maps 390 institute codes using report names and the [2025](https://fe2025.mahacet.org/StaticPages/frmInstituteList.aspx) and [2026](https://fe2026.mahacet.org/StaticPages/frmInstituteList.aspx) CET Cell directories. The reference name can differ from the earlier name in a PDF. Follow the directory link in the CSV to check an address. The directory uses curated search locations. For rural campuses a nearby town or taluka may be used. Mumbai and Navi Mumbai are separate choices. Institute 05682 has only a district-level label because the 2026 directory does not confirm a city.
- An explicit city in a JSONL record takes precedence. Institutes without a mapping appear under **City unlisted**, with details in **Data & sources**. Add or correct a row in the CSV, keep the code as five digits and restart. No PDF extraction is needed for a directory change.
- **preferences.py** builds per-round options and validates selections. **seat_guide.py** provides the searchable reference, including special codes absent from some years. The PDF legends identify PWDR and DEFR as common reserved seats. Check the current rules for EWS, orphan, minority and other special quotas.

## 4. Import your downloaded PDFs

Only follow this section when adding or replacing reports. All eight reports in this release are already processed. Back up the original project before experimenting.

1. Stop the server. Place trusted text-based Maharashtra first-year engineering cutoff PDFs in **pdfs/**. Use one report per academic year and round. Keep the original filenames of bundled reports unless rebuilding. Move duplicates and unrelated files outside the folder. The importer rebuilds from all PDFs in that folder.
2. Run the following commands from the project directory.

~~~sh
python extract.py
python engine.py
python app.py
~~~

The middle command is a diagnostic that builds the in-memory index and reports counts. The app builds it again at startup. New branch names may require the model download.

3. Inspect **data/last-import.json** for per-file counts and issues. The default importer stops before replacing the dataset when it detects an ambiguous page. Unsupported headers also stop the import. Review the error and original page. The parser uses the Crystal Reports geometry of the eight included files. Other years require revalidation. Scans, All India/JEE, diploma, seat matrices and unrelated formats need separate parsers.
4. For development only, after inspecting the listed pages, **python extract.py --allow-partial** allows incomplete results and displays a warning. Excluded pages can remove real matches. Never present this as complete coverage.
5. Spot-check the first and last course, wrapped codes, sparse rows, multiple stages and page continuations against each original. Ensure that stages, seat codes, ranks and percentiles stay paired. Run the tests below before sharing changes.

## 5. Follow one record through the code

| File | What it does |
| --- | --- |
| extract.py | Uses PyMuPDF word coordinates, validates cell pairing, annotates the source and writes one JSON line per cutoff. |
| data/cutoffs.jsonl | Stores course, institute, source, seat pool, stage, seat, merit and exact percentile. |
| data/report.json | Summarizes the currently indexed data. |
| data/branches.json | Caches 384-dimensional BGE embeddings for the branch names. |
| engine.py | Groups records by year, round and choice code. Creates one Qdrant point per group, with an array of cutoff cells. |
| app.py | Runs the Flask web app, search endpoint, PDF source links and optional prose generator. |
| templates and static | Render the interface, paginate the complete result set and export CSV. |

Grouping avoids embedding the same branch thousands of times. The embedded Qdrant database lives in RAM. It is recreated from the saved JSONL and vectors on each startup. No database server or account is needed.

A score like 92.5000000 becomes the integer 925000000. The form calls ordered_search with repeated city, branch and seat values. Qdrant filters by year and round, then checks that seat and percentile match within a single cutoff cell. It also checks city and branch membership for each field with an explicit list. Choosing All omits that field from filtering and ranking. Python rechecks the filters, applies the selected ranks and breaks cutoff ties deterministically. The form uses explicit choices and exhaustive retrieval. Semantic ranking remains available to programmatic callers of Search.search with a topic. It does not influence the five-field form.

## 6. Optional LLM for wording

Template mode works without a language model. To enable local generation, install [Ollama](https://ollama.com/), launch it, and run **ollama pull qwen2.5:1.5b**. This is a separate download. If the service is stopped, run **ollama serve** in a separate terminal. Stop the current web app before restarting it.

On Windows, use PowerShell.

~~~powershell
$env:OLLAMA_MODEL="qwen2.5:1.5b"
.\.venv\Scripts\python.exe app.py
~~~

On macOS or Linux, use Terminal.

~~~sh
OLLAMA_MODEL=qwen2.5:1.5b .venv/bin/python app.py
~~~

After a successful search the footer should read “Summary by Ollama”. The model receives approved sentence patterns and chooses wording through a constrained JSON schema. Python fills in counts. No student profile or college table goes into the prompt. Unavailable, slow or invalid model responses fall back to a template. Clear the environment variable or open a fresh terminal for template mode.

## 7. Test and troubleshoot

~~~sh
python -m unittest -v
~~~

Web tests exercise your active dataset, including preference checks, ordering and result completeness. The release tests expect the eight included reports. If you intentionally change the reports, update the expected rounds and reference cases in test_web.py. Ollama responses are simulated in the tests.

| Symptom | Action |
| --- | --- |
| Python or pip missing | Install 64-bit Python 3.12 and reopen the terminal. On Debian-based systems install python3-venv if needed. |
| Model download fails | Check access to Hugging Face and disk space. Retry after reconnecting. |
| Address already in use | Stop the other process or set the PORT environment variable to 5051 before launching and open that port. |
| Empty results | Check the round and seat type, then try an additional city or branch. |
| Source page missing | Restore the PDF in pdfs/ under the source filename recorded in JSONL. |

## 8. Data sources and limitations

The eight supplied Maharashtra & Minority PDFs are linked below. Each count represents cutoff cells. Multiple records can belong to a single course. For current guidance, visit the [State CET Cell](https://cetcell.mahacet.org/).

| Academic year / CAP round | PDF pages | Cutoff records |
| --- | ---: | ---: |
| [2026-27 / I](pdfs/MH-CAP-I-2026-27.pdf) | 1,580 | 36,059 |
| [2026-27 / II](pdfs/MH-CAP-II-2026-27.pdf) | 1,540 | 34,391 |
| [2026-27 / III](pdfs/MH-CAP-III-2026-27.pdf) | 1,415 | 19,839 |
| [2026-27 / IV](pdfs/MH-CAP-IV-2026-27.pdf) | 1,275 | 14,764 |
| [2025-26 / I](pdfs/MH-CAP-I-2025-26.pdf) | 1,566 | 34,433 |
| [2025-26 / II](pdfs/MH-CAP-II-2025-26.pdf) | 1,516 | 33,463 |
| [2025-26 / III](pdfs/MH-CAP-III-2025-26.pdf) | 1,359 | 17,983 |
| [2025-26 / IV](pdfs/MH-CAP-IV-2025-26.pdf) | 1,234 | 13,745 |
| **Total** | **11,485** | **204,677** |

This independent project has no official affiliation. Before public deployment, verify current admission rules, data reuse permissions and dependency licences including PyMuPDF. The local Flask development server is intended for your own computer. Do not expose it directly to the internet. For a full eligibility service, add a reviewed rules layer for academic qualifications, candidature, home university, reservations and special routes before filtering.
