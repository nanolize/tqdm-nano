<p>
  <img src="https://tqdm.github.io/img/logo.gif" alt="tqdm" width="220" />
</p>

# tqdm-nano

[![nanolized by nanolize](https://img.shields.io/badge/nanolized_by-nanolize-76B900?style=flat&labelColor=050607)](https://nvlabs.github.io/nanolize/)
[![Upstream](https://img.shields.io/badge/upstream-tqdm%2Ftqdm%409cf5a12b-050607?style=flat&labelColor=16181B)](https://github.com/tqdm/tqdm/tree/9cf5a12b1f955468a17f0ba3c59092b23e4258ac)
[![Rewritten Tokens](https://img.shields.io/badge/rewritten_tokens-%E2%88%9239.5%25-76B900?style=flat&labelColor=050607)](#2-size--scope-breakdown)
[![Behavior Checks](https://img.shields.io/badge/behavior_checks-77%2F77_pass-76B900?style=flat&labelColor=050607)](#3-verification--benchmarks)
[![License](https://img.shields.io/badge/license-MPL--2.0_AND_MIT-4C7614?style=flat&labelColor=050607)](LICENCE)
[![Verification Demo](https://img.shields.io/badge/demo-verification_report-76B900?style=flat&labelColor=050607)](https://nvlabs.github.io/nanolize/results/tqdm/)

A [*nanolize*](https://nvlabs.github.io/nanolize/) rewrite of [`tqdm/tqdm`](https://github.com/tqdm/tqdm/tree/9cf5a12b1f955468a17f0ba3c59092b23e4258ac) at commit `9cf5a12b` — **39.5% fewer rewritten tokens** (`63,962 → 38,721`, `−27.7%` code lines), keeping all **34 / 34 capabilities** (`scope=all`) and passing all **77 / 77 frozen behavior checks** (`1,011` test cases) and **3 / 3 installation checks**.

> The original upstream README is preserved in [`README.rst`](README.rst). To inspect the exact rewrite diff against the upstream snapshot, run `git diff de0f550d 5177102d` (the upstream snapshot and the rewrite, the first two commits of this repository).

---

## 1. Nanolization Summary

| Field | Value |
|---|---|
| **Upstream Repository** | [`tqdm/tqdm`](https://github.com/tqdm/tqdm) |
| **Base Commit** | [`9cf5a12b1f955468a17f0ba3c59092b23e4258ac`](https://github.com/tqdm/tqdm/tree/9cf5a12b1f955468a17f0ba3c59092b23e4258ac) (`9cf5a12b`) |
| **License** | MPL-2.0 AND MIT ([`LICENCE`](LICENCE)) |
| **Domain / Language** | Extensible progress bar & CLI · Python (`>=3.8`) |
| **Scope** | `all` — **34 / 34** capabilities retained (`31` verified, `3` internal `benchmarks`/`deprecated-aliases`/`dev-tools` exempt/retired; `0` dropped) |
| **Rewritten Code Size (unified)** | `63,962 → 38,721` tokens (**−39.5%**, 60.54% retained; source `34,696`, config `4,025`) · `5,535 → 4,002` lines (**−27.7%**) · `40 → 40` rewritten files |
| **Job-Reported Size (incl. `tqdm/tqdm.1`)** | `66,390 → 41,149` tokens (**−38.0%**, 61.98% retained; includes `tqdm/tqdm.1`, `2,428` tokens on both sides) |
| **Unchanged Code Files** | `7` thin entrypoint/alias files (`54` lines, byte-identical to upstream) |
| **Behavior Checks** | **77 / 77 passed** (`1,011` test cases; `42` designed test files + `15` scenario files with `347` cases; `63` nanolize test files under `tests/`) |
| **Installation Checks** | **3 / 3 passed** (build, install, import, `tqdm` CLI) |
| **Performance Criteria** | Not measured (`performance=off`) |
| **Run Status** | `completed_with_gaps` (see [Section 4](#4-verification-scope--known-gaps)) |
| **Run Cost & Wall Time** | `$96.70` · `59min` |
| **Harness & Agent** | *nanolize* (`main@e79de5dd`, v0.8.0) · Claude Fable 5.2 (`effort=high`, `scope=all`, `unattended=on`, `pair=on`, `parallel=on`, `untested=rewrite`) · `2026-12-02` |
| **Interactive Demo** | [nvlabs.github.io/nanolize/results/tqdm/](https://nvlabs.github.io/nanolize/results/tqdm/) |

---

## 2. Size & Scope Breakdown

Measured across source and configuration files (excluding tests; tiktoken `cl100k_base`):

| Category | Files (Orig → Nano) | Lines (Orig → Nano) | Tokens (Orig → Nano) | Token Change |
|---|---:|---:|---:|---:|
| **Rewritten source & config (unified)** (nano: `34,696` source, `4,025` config) | 40 → 40 (code) | 5,535 → 4,002 | 63,962 → 38,721 | **−39.5%** |
| **Job-reported** (incl. `tqdm/tqdm.1` `2,428` tokens on both sides) | — | — | 66,390 → 41,149 | **−38.0%** |
| **Unchanged thin wrapper/alias files** (`tqdm/__main__.py`, `_main.py`, `_tqdm*.py`, etc.) | 7 → 7 | 54 → 54 | — | 0.0% |

---

## 3. Verification & Benchmarks

### 3.1 Run Verification Summary

| Verification Track | Result | Notes |
|---|---|---|
| **Frozen behavior checks** | **77 / 77 pass** | `1,011` test cases (`42` designed test files + `15` scenario files with `347` cases under `tests/nanolize_contracts/`, plus upstream unit tests) |
| **Installation checks** | **3 / 3 pass** | Package builds, installs, imports `tqdm`, and exposes the `tqdm` CLI |
| **Performance criteria** | Not measured | `performance=off` for the 2026-12-02 benchmark batch |
| **Run cost & wall time** | `$96.70` · `59min` | End-to-end *nanolize* rewrite run (queueing not counted) |

### 3.2 Project-Page Demo Reference

- The interactive project-page demo at [nvlabs.github.io/nanolize/results/tqdm/](https://nvlabs.github.io/nanolize/results/tqdm/) evaluates the code of this repository, the full-scope (`scope=all`) `2026-12-02` run (`77 / 77` checks, `−39.5%` tokens), against commit `9cf5a12b`: `6 / 6` byte-identical frames and `0.99×`–`1.02×` speed.

---

## 4. Verification Scope & Known Gaps

*nanolize* reports verification outcomes and boundaries explicitly rather than claiming complete equivalence:

- **Recorded run gap (`completed_with_gaps`)**:
  - `original_checks_not_verified`: Of `117` original tests across `5` checks, `84` were kept verbatim, `20` migrated, `9` excluded with reason, and `4` in `std-bar` left acceptance at conversion because they depend on internal clock/timing ratios not exposed on the public API (`0` use only the public interface).
- **Internal capabilities without direct check**: `3` internal capabilities (`benchmarks`, `deprecated-aliases` where upstream `tqdm._utils` itself cannot be imported, and `dev-tools`) were rewritten and marked exempt/retired (`31 / 31` active capabilities verified).
- **Performance tests**: Upstream `tests/tests_perf.py` was flaky on the original tree and not included as a frozen check (`performance=off`).
- **Advisory size target**: `60.54%` retained (`−39.5%`) vs 50% advisory target under full-scope retention.

---

## 5. Quick Start

### Installation

Requires Python 3.8+.

```bash
git clone https://github.com/nanolize/tqdm-nano.git
cd tqdm-nano

python -m pip install -e .
```

### Basic Usage

```python
import time
from tqdm import tqdm

for i in tqdm(range(100), desc="Processing"):
    time.sleep(0.01)
```

```bash
# CLI pipe usage
seq 1000000 | tqdm --unit lines > /dev/null
```

### Running Tests

```bash
# Run frozen nanolize contract tests
python -m pytest tests/nanolize_contracts

# Run full test suite
python -m pytest tests
```

---

## 6. Repository Layout & Differences from Upstream

### Layout

- `tqdm/` — Core library (`std.py`, `cli.py`, `notebook.py`, `gui.py`, `auto.py`, `asyncio.py`, `rich.py`, `tk.py`, `keras.py`, `dask.py`, `contrib/`, `utils.py`, `_monitor.py`, etc.)
- `examples/` & `benchmarks/` & `.meta/` — Examples, benchmarks, and metadata scripts
- `tests/` — Upstream tests plus `63` frozen contract, scenario, and recovered test files under `tests/`
- `pyproject.toml` — Packaging configuration

### Key Differences from Upstream (`9cf5a12b`)

- **Rewritten full package**: `40` functional source files rewritten cleanly (`5,535 → 4,002` lines, `−27.7%`; `63,962 → 38,721` tokens, `−39.5%`) across core, CLI, notebook, GUI, asyncio, and `contrib/` integrations.
- **Non-functional repo files trimmed**: `.github/`, `.pre-commit-config.yaml`, `.prospector.yml`, `.zenodo.json`, `CODE_OF_CONDUCT.md`, `CONTRIBUTING.md`, `DEMO.ipynb`, `Makefile`, `environment.yml`, and `logo.png` were removed during nanolization.
- **Preserved documentation**: Upstream [`README.rst`](README.rst) is kept at the repository root (also required by `pyproject.toml`) with a top notice linking here, and [`LICENCE`](LICENCE) is preserved verbatim.
- **Inspecting exact changes**: Commit 1 (`de0f550d`) is the unmodified upstream snapshot at `9cf5a12b`; Commit 2 (`5177102d`) applies the nanolized rewrite and documentation. Later commits change this document only.

---

## 7. About *nanolize*, License & Citation

[*nanolize*](https://nvlabs.github.io/nanolize/) rewrites a repository from scratch into a nano one — cutting code tokens while preserving selected behaviors under frozen verification.

- **Project Page**: [nvlabs.github.io/nanolize/](https://nvlabs.github.io/nanolize/)
- **Documentation**: [ggeeyyi.github.io/nanolize-docs/](https://ggeeyyi.github.io/nanolize-docs/)
- **Organization**: [github.com/nanolize](https://github.com/nanolize)

### License & Attribution

This repository is a derivative work of [tqdm](https://github.com/tqdm/tqdm) and remains licensed under **MPL-2.0 AND MIT** (see [`LICENCE`](LICENCE)). All original copyrights belong to the tqdm authors (Casper da Costa-Luis, Noam Yorav-Raphael, and contributors).

### Citation

```bibtex
@software{da_costa_luis_tqdm,
  author       = {Casper da Costa-Luis and Stephen Karl Larroque and Kyle Altendorf and Hadrien Mary and Richard Sheridan and Mikhail Korobov and Noam Yorav-Raphael and Ivan Ivanov and Marcel Bargull and Nishant Rodrigues and Guangshuo Chen and Antony Lee and Charles Newey and CrazyPython and JC and Martin Zugnoni and Matthew D. Pagel and mjstevens777 and Mikhail Dektyarev and Alex Rothberg and Alexander Plavin and Daniel Panteleit and Fabian Dill and FichteFoll and Gregor Sturm and HeoHeo and Hugo van Kemenade and Jack McCracken and MapleCCC and Max Nordlund},
  title        = {tqdm: A fast, Extensible Progress Bar for Python and CLI},
  howpublished = {\url{https://github.com/tqdm/tqdm}},
  doi          = {10.5281/zenodo.595120}
}

@techreport{nanolize2026,
  title  = {nanolize Code with Agents},
  author = {{nanolize Contributors}},
  year   = {2026}
}
```
