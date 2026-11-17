# Constrained preliminary wing grid — PASS

Actual mathematical wing candidates, fixed assigned coefficients and25N lift; no new native BREP/CFD or physical/flight validation. Source CAD unchanged.

Known-answer x=.5 was saved before design work.15actual analysis attempts (3pilot+11grid+1fresh independent calculation) used 0.9633685409789905s within16cases/30s. Selected span1000mm needs39.53125W, agreeing with Decimal50.800/850/900mm fail the170N/m² constraint.

| Span mm | Power W | Feasible |
| --- | --- | --- |
| 800 | 40.4140625 | False |
| 850 | 39.9779411765 | False |
| 900 | 39.7013888889 | False |
| 950 | 39.5592105263 | True |
| 1000 | 39.53125 | True |
| 1050 | 39.6011904762 | True |
| 1100 | 39.7556818182 | True |
| 1150 | 39.9836956522 | True |
| 1200 | 40.2760416667 | True |
| 1250 | 40.625 | True |
| 1300 | 41.0240384615 | True |

Best feasible evaluated grid point only. Inspect design-01/optimization.json and its selected_candidate_project before separately replacing any design. Every pilot/grid job/input/output/source snapshot and the independent study remain. Transient owner.lock files are excluded. See [guide](../../docs/optimization.md) and [acceptance](../../docs/evidence/prompt40-acceptance.json).
