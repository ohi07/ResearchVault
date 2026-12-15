# Contributing

Fork the repository, create a topic branch and open a pull request against main.
Describe the change, include regression tests and list any manual checks.
Use synthetic data in fixtures. Keep papers, notes, secrets and model files out of Git.

With Python 3.12 in a virtual environment, run

    python -m pip install -r requirements.txt -r requirements-api.txt reportlab httpx
    python -m unittest -v
    docker compose config -q

For retrieval changes, try two papers, check paper filtering and verify source pages.
For schema changes, document the upgrade and backup steps.
