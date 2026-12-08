# Contributing to MoleculeTrace

Thank you for helping improve MoleculeTrace. Contributions should preserve scientific traceability and the distinction between extracted evidence, model outputs, and expert interpretation.

## Before opening a pull request

1. Open an issue describing the bug or proposed improvement.
2. Do not attach confidential documents, unpublished datasets, credentials, or private experimental records.
3. Keep changes focused and explain any effect on existing document formats, chemistry calculations, model evaluation, or exports.

## Local development

Use 64-bit Python 3.12 where possible.

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m unittest discover -s . -p "test_*.py" -v
python -m pip install pip-audit
python -m pip_audit -r requirements.txt
python scripts/article_benchmark.py
python scripts/article_stress_benchmark.py
~~~

The two article benchmarks download public PDFs and therefore require internet access. They write aggregate diagnostics only; they do not retain the downloaded papers or full extracted text. The article benchmark is a non-chemistry negative control, while the stress benchmark focuses on PDF layout, OCR, source references, repeatability, and report export. Neither measures chemistry-procedure recall or validates toxicity predictions.

To reproduce a particular sample, set the seed before running either script:

~~~powershell
$env:MOLECULETRACE_BENCHMARK_SEED = "20261209"
python scripts/article_stress_benchmark.py
~~~

The GitHub Actions workflows use the run ID as the sample seed on each run. The seed is included in the generated report so a sample can be reproduced later.

On Windows, the repository also provides `INSTALL_MOLECULETRACE.cmd`, `RUN_MOLECULETRACE.cmd`, and `RUN_TESTS.cmd`.

For scanned-document tests, install Tesseract OCR and the language data required by the fixture. Do not make the test suite depend on private or externally licensed research material.

## Scientific and engineering expectations

- Add regression tests for bug fixes and new behaviour.
- Preserve source quotations and source-location metadata in document extraction.
- Never silently convert unknown labels or mix distinct toxicity endpoints.
- Keep train, calibration, internal test, and external-validation datasets separate as required by the workflow.
- Do not describe similarity, conformal coverage, feature importance, or tree disagreement more strongly than the implementation supports.
- Do not add fabricated toxicity labels or present model outputs as safety determinations.
- Keep uploaded-document caches session-scoped in the public anonymous deployment.
- Update README and method documentation when a user-visible workflow or scientific limitation changes.

## Pull requests

Include the problem and change made, tests run and results, dependency changes, scientific assumptions or limitations introduced, and screenshots only when they contain no private or unpublished data.
