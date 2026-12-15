# ResearchVault v0.5

A local, single-user PDF collection with page-level evidence for literature reviews.

The React workspace at http://127.0.0.1:8000 and classic Streamlit library at http://127.0.0.1:8501 use the same local PostgreSQL database.

### Upgrade from v0.4

In the existing project directory with the v0.4 database running, use PowerShell 7 and choose an unused backup filename.

    git pull --ff-only
    ./VaultData.ps1 backup ../before-v05.dump
    docker compose up -d --build --wait

For NVIDIA acceleration replace the last command with `docker compose -f compose.yaml -f compose.gpu.yaml up -d --build --wait`. Keep the existing project directory, database selection and volumes. The upgrade creates chat_turns and an index. Existing PDFs, notes, metadata and embeddings remain in place.

### One workspace, five tabs

- **Library** — Drop text PDFs or browse for files. Select a paper to read, save notes, edit tags and collection, fetch DOI metadata, download a BibTeX draft or summarize up to seven sampled passages. Sidebar filtering narrows the visible list. Select one paper or All papers to set search and chat scope.
- **Search** — Start with keywords. Use Index missing passages after pulling nomic-embed-text for hybrid retrieval. Expand sources to highlight matched passages or inspect the original page. The browser PDF viewer may download the file depending on your settings.
- **Chat** — Pull llama3.2:3b first. Each paper has one continuing thread, with a separate thread for All papers. The model receives up to three prior turns with truncated answers. Short follow-ups can reuse previous evidence. Messages and source snapshots persist in PostgreSQL and backups. History loads 20 turns at a time. There is no automatic expiry or in-app deletion. Verify claims against the source.
- **Compare** — Select two to four papers independently of sidebar scope. Generate a keyword matrix, investigate possible gaps with Ollama and export CSV or a LaTeXuno project.
- **Citations** — Verify each paper's DOI and fetch metadata in Library. Follow incoming and outgoing links by selecting nodes. The graph only shows matches inside your library using available Crossref references.

Only use trusted PDFs. This is a single-user desktop deployment. Keep both ports local. Chat and indexing run locally. Metadata lookup contacts external providers when requested.

### Windows quick start and upgrade

Install Docker Desktop with Linux containers. From a fresh checkout, double-click **Start-ResearchVault.cmd** to build and open the workspace. Model downloads are optional. The launcher uses the CPU configuration by default. For GPU startup use the Compose override below.

From v0.3 keep the same directory and volumes. Pull the code, back up the running database before rebuilding, then launch. In PowerShell 7 run

    git pull --ff-only
    ./VaultData.ps1 backup ../before-v04.dump
    docker compose up -d --build --wait

Startup adds a nullable metadata column. Neither model needs to be downloaded again if you retained its volume.

### Search and metadata

1. Import text PDFs in Library. Click **Index missing passages** for semantic search.
2. Search all papers or select one. Hybrid retrieval combines top-five BM25 and cosine lists using reciprocal rank fusion with k=60, returning up to seven passages. Unindexed passages compete by keyword only. Turn hybrid off to use only BM25.
3. **Generate questions** uses the local chat model to propose questions with source numbers. Check metrics, citations and novelty yourself.
4. Select a paper, verify or enter its bare DOI, then choose **Fetch metadata**. Repeat for related papers. Click neighbors to move through the citation graph. Edges require Crossref reference DOIs and matching records in your library. Missing data can hide connections.

**Privacy** — Fetch metadata sends the selected DOI to Crossref and OpenAlex. The early text match can be wrong. PDFs and notes stay local. Set OPENALEX_API_KEY in your untracked .env if needed, then recreate discovery. Results are cached for the React workspace. Check which providers responded before relying on the data. Refresh replaces cached fields, including on partial provider success.

### Backups and recovery

Run VaultData.ps1 with PowerShell 7 from the repository root with the database running. Backups include PDFs, notes, chat history, embeddings and metadata. They are unencrypted. Use a new path outside the checkout and keep it private. Only restore trusted dumps.

    ./VaultData.ps1 backup ../my-library.dump
    ./VaultData.ps1 restore ../my-library.dump

Restore creates a new database in the same container volume and prints its name and paper count. Record any previous VAULT_DB setting. Set the printed VAULT_DB line in .env and run `docker compose up -d` with your usual overrides. Verify your PDFs and notes. To switch back, restore the prior setting (remove the line for the original vault) and rerun Compose. This does not remove either database. Model files and .env settings are separate from the dump.

## Start on Windows

Start Docker Desktop in Linux container mode. In PowerShell, open the folder containing compose.yaml and run

    docker compose up -d --build
    docker compose exec ollama ollama pull llama3.2:3b
    docker compose exec ollama ollama pull nomic-embed-text

Open http://localhost:8000. Both model downloads are optional. CPU inference is the default. With an RTX 4090 and GPU-enabled Docker, use the following startup command in place of the first command.

    docker compose -f compose.yaml -f compose.gpu.yaml up -d --build

## Try the classic interface on port 8501

Import two text PDFs under 40 MB each. Import one again to check duplicate detection. Search for an exact dataset name across both papers. Select one paper, save a note and reload to check persistence. Ask “What metric was reported for HyperKvasir?” using a dataset name present in your paper. Compare the numbered excerpts against the downloaded PDF. Page numbers count from the first PDF page.

Stop with `docker compose down`. Restart with `docker compose up -d`. Keep the named volumes. Adding -v to down deletes the papers, notes and models.

## Design and limits

Streamlit accepts PDFs. SHA-256 identifies repeat uploads. PostgreSQL stores original bytes, notes and overlapping 210-word passages in a transaction. Python ranks passages using BM25 and sends up to five excerpts to Ollama. Citation numbers are checked for valid references. Verify claims manually because a valid reference can still be misleading.

Keyword search scans selected text in memory and works best with small collections and matching terms. No OCR. Image-only pages are skipped. Use trusted PDFs only. The app has no authentication and binds to localhost. The internal database uses a development password. Keep the stack private.

Install test dependencies per CONTRIBUTING.md and run `python -m unittest -v`. The tests mock Ollama.

## Upgrade from v0.1

Back up before switching from PostgreSQL Alpine to the pgvector PostgreSQL 16 image. With the old database running, use a fresh backup filename outside the project.

    docker compose exec db pg_dump -U postgres -Fc -f /tmp/vault.dump vault
    docker compose exec db pg_restore -l /tmp/vault.dump
    docker compose cp db:/tmp/vault.dump ../vault-v01.dump
    docker compose down
    git pull --ff-only
    docker compose up -d --build

Keep the same project directory and volumes. Opening the app initializes the vector extension and adds a nullable embedding column. Check existing papers before indexing. If the database reports locale or collation incompatibility, stop and retain the old volume and backup for recovery.

## Research tools

- After importing, choose **Index missing passages** in the sidebar. Completed batches persist. Semantic search becomes available when all passages have vectors. It retrieves five nearest passages by cosine distance using 768-dimensional nomic-embed-text embeddings. Check relevance even when results appear.
- Select a paper and click **Summarize selected paper** for a generated overview from up to seven evenly spaced passages. Sampling may miss findings.
- Open **Citation draft** to export BibTeX. The app uses PDF metadata and the first DOI candidate on page one. Verify authors, venue, year and DOI before publication.

## Open source

ResearchVault code is available under the [MIT License](LICENSE). See [contribution instructions](CONTRIBUTING.md). Third-party packages, models and imported papers retain their own licenses. Model weights are downloaded separately.

## Literature review workspace (v0.3)

From v0.2, run `git pull --ff-only` and `docker compose up -d --build` in your existing project directory. Keep the same Compose files if using the GPU override. Opening the app adds collection and tag columns without replacing papers. Back up valuable data first.

1. Under Library select a paper, enter one collection and comma-separated tags, then save. Sidebar filters require all chosen tags. Clear filters to restore the full library.
2. Select Compare papers and choose two to four papers. Optionally add keywords for a custom focus column. Each cell displays a sentence from a high-ranking passage, truncated to 350 characters. Check context before using it. Download the matrix as CSV.
3. Choose Compare with Ollama for a cited synthesis and potential research questions. The model sees up to 600 characters per matched passage. These suggestions cannot establish novelty or rule out prior work.
4. In either workspace choose Inspect a source. Navigate by PDF page and change resolution. Yellow marks indicate the matched passage beginning. Repeated text, complex layouts and extraction differences can give incomplete or incorrect alignment.
5. Choose Prepare LaTeXuno project and download the ZIP. Import it into [LaTeXuno](https://github.com/ohi07/LaTeXuno) as a source project with main.tex as the entrypoint. Check references.bib, special characters and extracted excerpts before compiling. No PDFs, private notes or generated synthesis are included in the ZIP.

For a smoke test import two text PDFs with distinct results, assign a common tag and compare. Check numbered excerpts against both PDFs, then remove one tag and verify filtered keyword and semantic results.
