# Run the visitor app on Windows

Use Python 3.10.11, Node.js 22 and npm, PostgreSQL with pgcrypto, and FFmpeg with FFprobe on PATH. The frontend contract tests run independently with a recent Node.js release. Live exhibit answers need a Groq API key. First use of Whisper requires network access or a populated Hugging Face model cache.

## 1. Install the application dependencies

Run from the project root in PowerShell. The ML requirements include a large PyTorch distribution. They are needed for voice inference.

```powershell
py -3.10 -m venv backend/.venv
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements_ml.txt
backend/.venv/Scripts/python.exe -m pip install -r backend/requirements_dev.txt
npm.cmd --prefix frontend ci
if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
if (!(Test-Path frontend/.env)) { Copy-Item frontend/.env.example frontend/.env }
```

Set DATABASE_URL in backend/.env to your PostgreSQL connection string and GROQ_API_KEY to your local key. The Vite dev server forwards /api to 127.0.0.1:8000. Keep ACCENT_ROUTING_ENABLED=false.

## 2. Supply exhibits and navigation

Supply the exhibit catalogue, its 31 text documents, the floor-plan PNG and exhibit photos from an authorized local copy. These assets are separate prerequisites for the complete visitor experience.

| Input relative to the root | Contents |
|---|---|
| backend/data/museum_items/items.json | Array of exhibit records keyed by item_id, with names, aliases, QR information and metadata |
| backend/data/museum_items/full_documents/ | One UTF-8 text document per item, named with its ID |
| frontend/public/map.png | 1664 × 2344 floor-plan coordinate system |
| frontend/public/item_images/ | One WebP per exhibit ID. The exhibit screens also have a placeholder |

Use the same item IDs as qr_codes/item_ids.txt and backend/data/map_nodes/map_nodes.csv. Each catalogue entry needs item_type (artifact or hall), name and qr_basic_info. Complete the other fields from your authorized catalogue. The seed script reads full_document from the text file with the matching ID. From backend/, check the supplied assets with `.venv/Scripts/python.exe -m scripts.validate_project_assets`.

For an existing populated project database, use its compatible schema and existing routes. For a **fresh, empty project database**, use the following order. Run SQL files in PostgreSQL’s query tool against that database. Run Python commands from backend/ using .venv/Scripts/python.exe. The seeding and path-generation steps write data and are specific to first-time provisioning.

1. Apply db/sql/00_create_schema.sql. Load the catalogue and documents with `-m scripts.seed_museum_items`.
2. Apply db/sql/03_seed_nodes.sql and db/sql/04_seed_edges.sql. Calculate routes with `-m scripts.generate_precomputed_paths`. This command replaces the route table.
3. Apply db/sql/07_extend_interaction_logging.sql, then 01_create_views.sql, 08_create_evaluation_view.sql and 09_finalize_interaction_lifecycle.sql from the same directory.
4. Inspect the queries in 05_validate_navigation.sql and 06_validate_tables.sql. The project dataset has 31 museum items, 80 map nodes, 85 edges and 1,271 stored routes.

## 3. Choose speech assets

The live recognizer uses openai/whisper-small. Keep the general model source set to settings. The optional accent preview needs the team’s compatible WavLM research bundle under backend/adapters/museum_asr/ or at SPEECH_MODEL_BUNDLE_DIR. The research LoRA adapters require openai/whisper-small.en. The human evaluation kept automatic routing disabled. The fixed example queries in the interface have preset predictions. Optional local example playback requires the corresponding recordings under frontend/public/audio-tests/ and VITE_SAMPLE_AUDIO_ENABLED=true.

## 4. Open the app

From the project root, start scripts/start_backend.ps1 and scripts/start_frontend.ps1 in separate PowerShell windows. Visit http://localhost:5173 and allow microphone or camera access when needed. The API exposes /api/readiness and /api/speech/status. For a phone, use an HTTPS origin that the phone can reach and configure the appropriate backend origin settings.

Generate QR codes for your own frontend origin with qr_codes/generate_qr.py and its requirements.txt. Pass your origin using --base-url. A localhost QR code only points back to the device scanning it.

## Checks

Run `npm.cmd --prefix frontend test` for frontend contracts, or `npm.cmd --prefix frontend run check` with the frontend dependencies installed. From backend/, run `.venv/Scripts/python.exe -m pytest tests` with backend requirements and applicable catalogue fixtures installed. The 452 text acceptance cases exercise query handling. The 168-transcript speech regression uses a separate input set. Its aggregate data is in [the query result file](../results/museum_query_regression.json).
