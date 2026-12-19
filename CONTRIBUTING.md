# Contributing

Thank you for your interest in `amputee-thermal-model`. Bug reports, questions, data pointers and pull requests are all welcome.

## Reporting problems and asking questions

Open an issue at <https://github.com/ckabuya/amputee-thermal-model/issues>. Include:

- the package version (`amputee-thermal --version`), Python version and operating system;
- a minimal script or command that shows the problem;
- what you expected and what happened.

Templates are offered for bug reports, feature requests and pointers to measurements. Questions about the physics, the calibration data or the benchmark are welcome as issues too. If you know of measurements that bear on an open gap (see `docs/limitations.md` §6), please share them: data is the project's main bottleneck.

## Development setup

```bash
git clone https://github.com/ckabuya/amputee-thermal-model.git
cd amputee-thermal-model
pip install -e .[dev]
```

On Windows, set `PYTHONUTF8=1` before running `isort`. Some source files contain Greek letters, and without UTF-8 mode isort skips them silently.

## Before opening a pull request

Run what CI runs:

```bash
pytest
amputee-thermal validate --allow-fail cv_beats_permutation --allow-fail unseen_climate_shift
ruff check src/ examples/ scripts/
black --check src/ examples/ scripts/
isort --check-only src/ examples/ scripts/
```

Work on a feature branch and open the pull request against `main`. CI must pass. Link the pull request to its issue (`Closes #N` in the description); for anything larger than a fix, open or comment on an issue first so the approach can be agreed.

## Project rules

These rules keep the model honest. Pull requests are reviewed against them.

1. **Every change has a reason and evidence.** Record what changed and why in `CHANGELOG.md`. For physics or benchmark changes, add an entry to the change record in `docs/changes/`, with before/after numbers.
2. **Tests come with the change.** Add or update tests, and list new tests in `docs/testing.md`.
3. **Gaps are not tuned away.** A disagreement with measurements is recorded as a strict `xfail`, with a reason linked to the gap register (`docs/limitations.md` §6). Do not change parameters to make a gap pass without a physical justification and supporting evidence.
4. **Old behaviour stays available.** When a default changes, keep the previous behaviour as an explicit option and document it.
5. **References are verifiable.** Every cited source needs a DOI or a stable link, and its details must match the source.
6. **Numbers are reproducible.** Numbers quoted in the README or docs must come from `scripts/reproduce_release.py` outputs, not from one-off runs.
7. **Hypotheses are registered first.** A physics change that tests a hypothesis is pre-registered in `docs/hypotheses/` (predictions and decision rules), committed before the code or the run, and reported whatever the outcome.

## Support and governance

The project is maintained by one person, Chrispin Kabuya, as part of their research. Issues are usually answered within two weeks; there is no guaranteed response time. The maintainer decides what is merged, guided by the rules above. If other people come to contribute regularly, maintainer roles will be offered and this section updated.

## Security

Do not report security problems in a public issue. Email the maintainer at ckabuya@uj.ac.za instead. The web server listens on 127.0.0.1 only and has no authentication; do not expose it on a network.

## Code of conduct

This project follows the [Contributor Covenant 2.1](CODE_OF_CONDUCT.md). Be respectful and constructive. Report unacceptable behaviour by email to ckabuya@uj.ac.za, not in a public issue.
