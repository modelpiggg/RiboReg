# Changelog

## 0.1.0-alpha.2

Post-release reliability fixes, based on alpha.1; no new validated biological models.

- Harden Windows setup/start/stop/verify scripts, port ownership and process identity checks.
- Stabilize Worker readiness and API/Web/browser smoke orchestration.
- Add source-archive safety verification and regression tests; tighten file exclusion rules.
- Clarify installation, validation scope and release documentation.
- Validation: [Windows CI #44](https://github.com/modelpiggg/RiboReg/actions/runs/48918222248), passed on the reviewed corrective commit, using synthetic demonstration inputs. This is not validation of real ENCODE imports, real PDB mapping, human SNVs, or clinical deployment.

## 0.1.0-alpha.1

First public-source preview candidate.

- RNA sequence statistics and ViennaRNA secondary-structure prediction.
- Project, sample, task, result, and analysis-report workspaces.
- RBP evidence import/query and user-provided PWM/SNV analysis workflows.
- PDB/mmCIF mapping and Mol* structure viewing.
- Windows 10/11 x64 local-run instructions.

This alpha does not include ENCODE source files or CISBP-RNA matrices. GitHub
Windows CI run #20 passed the complete Python suite, frontend tests/build,
WebGL probe, RNA statistics smoke, seven-module browser smoke and standalone
report smoke on a clean Windows Server 2025 runner. The seven-module browser
suite uses synthetic FASTA/PWM inputs and the repository's artificial RNA
hairpin structure; it does not validate a real ENCODE import or real-PDB
mapping workflow. The release remains a local course/research prototype, not
a clinical tool or a validated public online service.
