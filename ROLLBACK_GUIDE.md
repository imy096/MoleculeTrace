# Rollback and safe installation

1. Keep the existing MoleculeTrace 0.9.3 folder unchanged.
2. Extract MoleculeTrace 0.9.6 into a separate folder, for example `C:\MoleculeTrace_0.9.6`.
3. Double-click `INSTALL_MOLECULETRACE.cmd` in the new folder and wait for dependency installation, Python compilation and the regression suite.
4. Launch the new version with `RUN_MOLECULETRACE.cmd`.
5. If the new build does not start or behaves incorrectly, close it and launch `RUN_MOLECULETRACE.cmd` from the unchanged 0.9.3 folder.
6. Keep research documents, labelled toxicity datasets and JSON session exports outside both application folders.

The 0.9.6 release ZIP intentionally omits the previous `.venv`. The installer creates a clean virtual environment and installs the requirements, including a Python-compatible scikit-learn release. It does not remove the previous application folder or user documents.
