# Rollback and safe installation

1. Keep the previous application folder unchanged.
2. Extract MoleculeTrace 1.0.0 into a separate folder, for example C:\MoleculeTrace_1.0.0.
3. Run INSTALL_MOLECULETRACE.cmd and wait for dependency installation, compilation, and regression tests.
4. Launch the new version with RUN_MOLECULETRACE.cmd.
5. If the new build does not start or behaves incorrectly, close it and return to the previous unchanged folder.
6. Keep source documents and exported review records outside the application folder.

The installer creates a local virtual environment. It does not remove the previous application folder or user documents. The application does not keep a permanent project archive, so save exports outside the session.
