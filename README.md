# ResearchVault v0.2

A local, single-user PDF collection with page-level evidence for literature reviews.

## Start on Windows

Start Docker Desktop in Linux container mode. In PowerShell, open the folder containing compose.yaml and run

    docker compose up -d --build
    docker compose exec ollama ollama pull llama3.2:3b
    docker compose exec ollama ollama pull nomic-embed-text

Open http://localhost:8501. Both model downloads are optional. CPU inference is the default. With an RTX 4090 and GPU-enabled Docker, use the following startup command in place of the first command.

    docker compose -f compose.yaml -f compose.gpu.yaml up -d --build

## Try it

Import two text PDFs under 40 MB each. Import one again to check duplicate detection. Search for an exact dataset name across both papers. Select one paper, save a note and reload to check persistence. Ask “What metric was reported for HyperKvasir?” using a dataset name present in your paper. Compare the numbered excerpts against the downloaded PDF. Page numbers count from the first PDF page.

Stop with `docker compose down`. Restart with `docker compose up -d`. Keep the named volumes. Adding -v to down deletes the papers, notes and models.

## Design and limits

Streamlit accepts PDFs. SHA-256 identifies repeat uploads. PostgreSQL stores original bytes, notes and overlapping 210-word passages in a transaction. Python ranks passages using BM25 and sends up to five excerpts to Ollama. Citation numbers are checked for valid references. Verify claims manually because a valid reference can still be misleading.

Keyword search scans selected text in memory and works best with small collections and matching terms. No OCR. Image-only pages are skipped. Use trusted PDFs only. The app has no authentication and binds to localhost. The internal database uses a development password. Keep the stack private.

Run core tests with Python 3.12 with reportlab and requirements installed using `python -m unittest -v`. The tests mock Ollama.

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
