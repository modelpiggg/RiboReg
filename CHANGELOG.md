# Changelog

## 0.1.0-alpha.1

First public-source preview candidate.

- RNA sequence statistics and ViennaRNA secondary-structure prediction.
- Project, sample, task, result, and analysis-report workspaces.
- RBP evidence import/query and user-provided PWM/SNV analysis workflows.
- PDB/mmCIF mapping and Mol* structure viewing.
- Windows 10/11 x64 local-run instructions.

This alpha does not include ENCODE source files or CISBP-RNA matrices. GitHub
Windows CI run #15 passed the complete Python suite, frontend tests/build,
WebGL probe, RNA statistics smoke and report smoke. Its seven-module smoke
failed at the Mol* Ball & Stick representation-switch assertion; the same
candidate passed the local browser suite, so runner behavior remains to be
rechecked. A clean install on the maintainer's Windows host was blocked by
network socket permissions. This is a course/research prototype, not a
clinical tool or a validated public online service.
