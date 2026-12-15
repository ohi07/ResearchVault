# ResearchVault

A local, single-user PDF collection with page-level evidence for literature reviews.

## Start on Windows

Start Docker Desktop in Linux container mode. In PowerShell, open the folder containing compose.yaml and run

    docker compose up -d --build
    docker compose exec ollama ollama pull llama3.2:3b

Open http://localhost:8501. The second command downloads the optional chat model once. CPU inference is the default. For an RTX 4090 with Docker GPU support, add `gpus: all` under the ollama service at the same indentation as image and repeat the first command.

## Try it

Import two text PDFs under 40 MB each. Import one again to check duplicate detection. Search for an exact dataset name across both papers. Select one paper, save a note and reload to check persistence. Ask “What metric was reported for HyperKvasir?” using a dataset name present in your paper. Compare the numbered excerpts against the downloaded PDF. Page numbers count from the first PDF page.

Stop with `docker compose down`. Restart with `docker compose up -d`. Keep the named volumes. Adding -v to down deletes the papers, notes and models.

## Design and limits

Streamlit accepts PDFs. SHA-256 identifies repeat uploads. PostgreSQL stores original bytes, notes and overlapping 210-word passages in a transaction. Python ranks passages using BM25 and sends up to five excerpts to Ollama. Citation numbers are checked for valid references. Verify claims manually because a valid reference can still be misleading.

Search scans selected text in memory and works best with small collections and matching terms. No semantic embeddings or OCR. Image-only pages are skipped. Use trusted PDFs only. The app has no authentication and binds to localhost. The internal database uses a development password. Keep the stack private.

Run core tests with Python 3.12 with reportlab and requirements installed using `python -m unittest -v`. The tests mock Ollama.
