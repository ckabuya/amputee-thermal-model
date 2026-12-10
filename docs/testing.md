# Testing

How to run the tests, what each group guards, and which tests are known to be weak. Updated with every v0.2.0 change; see [changes/v0.2.0_physics_revision.md](changes/v0.2.0_physics_revision.md).

## Running

```bash
pip install -e .[dev]
python -m pytest -q                      # full suite (~1.5 min)
python -m pytest -q tests/test_solver.py # one module
amputee-thermal validate                 # 9 model-level validation checks
python scripts/physics_baseline.py       # physics metrics used in the change record
```

## Test catalogue

| File | Group | Guards |
|---|---|---|
| `test_core_parameters.py` | `TestLinerSpec`, `TestMaterialProperties`, `TestGeometry`, `TestThermalParameters` | Library contents, derived radii, taper, parameter defaults |
| | `TestActivityProfile` (rewritten in P0.1) | Step semantics: activity = 1 throughout the bout, 0 outside; right-continuity at breakpoints; time-average = walking fraction; `breakpoints_sec`; input validation; each factory; legacy linear ramp reproduced exactly |
| `test_solver.py` | `TestComputeConductances` | Conductances positive, frustum, gap resistance units (m²·K/W → K/W) |
| | `TestSimulateSubject`, `TestThermalSimulator` | Output shapes, 4-node vs 6-node, initial temperature, time axis, cohort simulation |
| | `TestMoistureFilmDynamics` | Film states are integrated (not mutated in the RHS), drying below sweat onset, boundedness, convergence with `max_step` |
| | `TestPiecewiseActivityIntegration` (P0.1) | Activity output is a bout; outputs at exactly `t_eval`; muscle warms during and cools after the bout; continuity across breakpoints; agreement with a tight-tolerance solve (< 1e-3 °C); legacy mode runs |
| `test_subjects.py` | All | Condition priors, subject generation, reproducibility with seeds |
| `test_data.py` | All | Dataset generation, feature extraction, feature sets, no NaN, reproducibility |
| `test_ml.py` | All | Model factory, grouped CV, subject-aware permutation baseline, classifier persistence, hierarchical classifier |
| `test_benchmarks.py` | All | Benchmark initial temperatures, overrides, profiles not mutated, initial-condition RMSE floor |
| `test_validation.py` | All | Each of the 9 `amputee-thermal validate` checks passes |

## Known weaknesses (scheduled fixes)

| Test | Weakness | Fix |
|---|---|---|
| `validation.tests.test_isolated_energy_conservation` | Uniform initial temperatures with no sources, so nothing changes and the result is exactly 0: trivially true | P1.5: non-uniform initial temperatures and a full energy-budget test with sources |
| `validation.tests.test_rh_effect_on_evaporation` | Non-strict monotonicity passes with identical outputs at all RH values | P1.1: strict, with a minimum effect size |
| `validation.tests.test_solver_convergence` | Compares RK45 with RK45 only | P1.5: stiff-solver and analytical cross-checks |
| `validation.tests.*` collected by pytest | Functions named `test_*` in the package are imported into `tests/test_validation.py` and collected; they return values (PytestReturnNotNoneWarning) | P1.5: rename to `check_*` |
