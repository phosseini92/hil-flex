# Reproduction guide

Reference environment: Python 3.13.5, NumPy 2.3.5, SciPy 1.17.0, pandas 2.2.3, pytest 9.0.2; Linux x86_64. Use a clean virtual environment. `requirements.txt` pins direct dependencies, not all transitive dependencies or wheel hashes; this is not a hermetic build. No external datasets or credentials needed. Keep adequate disk space for generated traces.

From the repository root:

```sh
python -m pip install -r requirements.txt
python -m pytest -q
python scripts/verify_release.py --sample
python scripts/verify_release.py --full
```

The sample command first verifies SHA-256 for the distributed public files, refits calibration, then regenerates cases from every holdout plant plus the selected demo cases and compares all columns of traces, fixed and coarse runs. The full command regenerates all 384 cases, then invokes the independent numerical audit. It compares nine archived outputs exactly by SHA-256 when possible, otherwise by exact categorical/integer values and absolute numeric tolerance 1e-8. Both commands create a fresh `reproduction_runs/` directory; original results are never overwritten. The full command can be computationally heavier than the unit tests.

For a standalone audit on a copy: create a scratch directory with a copy of `results_v052/`, change into it, set `PYTHONPATH` to the absolute repository root, and run `python /absolute/path/to/repo/scripts/audit_v052.py`. It rewrites derived audit files in the scratch directory. Do not run that script against the release archive in place. The independent physical replay is not a separate implementation of the entire controller.

`python scripts/build_demo.py` regenerates `demo/index.html` from the archived trace and the checked-in HTML template; the generated HTML is self-contained. Selected cases intentionally illustrate diverse outcomes, not population frequencies.

Local A.8 verification is documented in `RELEASE_AUDIT.md`. Proposed GitHub Actions matrix covers Linux, macOS and Windows; no remote CI has run yet. Byte identity is verified only in the current reference environment. If you edit any release file, regenerate `SHA256SUMS.txt` after verification; do not silently alter archived scientific data.
