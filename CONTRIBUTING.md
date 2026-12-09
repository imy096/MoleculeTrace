# Contributing to MoleculeTrace

Thank you for helping improve the document workbench. Contributions should preserve source traceability, the distinction between original extracted text and reviewer edits, and clear communication of extraction limitations.

## Before opening a pull request

1. Describe the issue or proposed improvement.
2. Do not attach confidential documents, unpublished research, credentials, or personal data.
3. Keep changes focused and explain any effect on supported formats, source locations, OCR, review state, or exports.

## Local development

Use 64-bit Python 3.12.

\`\`\`powershell
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m unittest discover -s . -p "test_*.py" -v
python -m pip install pip-audit
python -m pip_audit -r requirements.txt
\`\`\`

## Engineering expectations

- Add regression tests for bug fixes and new behaviour.
- Preserve original extracted text when a reviewer adds a correction.
- Keep source-location metadata with exported segments.
- Keep uploaded-document caches scoped to the active session.
- Treat OCR as fallible and make extraction warnings visible.
- Do not expose exception messages or uploaded content in public UI errors or logs.
- Update the README and deployment guide when a user-visible workflow changes.

## Pull requests

Include the problem, implementation, tests and results, dependency changes, known limitations, and screenshots only when they contain no private material.
