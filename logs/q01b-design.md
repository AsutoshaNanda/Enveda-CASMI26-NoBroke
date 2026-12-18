# Q01b design: make class 3 a real test (gate P2:G12)

Written on 30 Nov 2026. Nothing here ran yet.

## Problem

The p509 pipeline reads at least 8 database candidate sources. They still hold the practice structures, so a practice molecule can never be class 3 (truth in no database).

| Source | Files (examples) |
|---|---|
| PubChem main | `pc_smiles.npy` + `pc_off.npy`, `pc_mass.npy`, `pc_*` arrays |
| PubChem supplements | `delta_pc_mass.npy`, `growth_pc_mass.npy`, and their `*_lsynonyms.npy` |
| Pool | `pool_meta.parquet` (mass column), `pool_fp.npy`, `pool_frag_off.npy`, `pool_frag_mass.npy` |
| COCONUT | `coco_meta.pkl`, `coco_mass.npy`, `coco_fp.npy` |
| ChEBI and LMSD | `bio_meta.pkl`, `bio_mass.npy`, `bio_fp.npy` |
| PubChemLite | `pubchemlite_meta.pkl`, `pubchemlite_mass.npy`, `pubchemlite_fp.npy` |
| Natural-product table | `natural_products.parquet` |
| Training structures | `train_structs.parquet` |

The virtual-structure table (`casmi26-vt0`, 47.7 million rows) stays unchanged. It is the method under test.

## Method: mass block

1. The harness finds the class 3 rows. It takes rows within 0.01 Da of a truth mass, and then computes the metric key only for these rows.
2. It copies only the mass arrays and mass columns into the redirect folder. It sets the mass of the class 3 rows to 99,999 Da.
3. All other files stay as links. The rows stay in place, so row-aligned arrays and offset arrays stay correct.
4. A mass-window search can then not find a class 3 truth in a database source.

## Suite and run

- New suite `clean0c3`: the 233 `clean0` molecules, all as class 3.
- 1 Kaggle T4 run, about 2.6 hours (the `clean0` run took 2.6 hours).
- The `clean0` run gives classes 1 and 2. The `clean0c3` run gives class 3.

## Check

- The harness writes `class3_candidates_left` (class 3 rows that are not blocked) to `harness_manifest.json`. The gate needs 0.
- After the run: count the class 3 truths in the final lists. A truth from a database source means a leak through a path that does not use mass (for example a formula search). Then fix that path and run again.
- Change needed: the gate check reads the `slow0` manifests. Since lesson L29 the fair suite is `clean0`, so the check must read the `clean0c3` manifest. Add a lesson for this change.

## Kill rule (from the queue)

Stop if the mass block breaks a row-aligned array, or if a leak stays after 2 fixes. Time box: 14 hours.
