"""Settings of the validation pipeline. Change values here, not in the code.

The pipeline simulates the hidden test (and its private part) on held-out training structures.
Read guides/07-validation-pipeline.md for the full description.
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
WORK = os.path.join(DATA, "work")
TRAIN = os.path.join(DATA, "raw", "train.parquet")
TEST = os.path.join(DATA, "raw", "test.parquet")
SAMPLE_SUB = os.path.join(DATA, "raw", "sample_submission.csv")
KEYS = os.path.join(WORK, "metric_keys.parquet")
HOLD = os.path.join(WORK, "holdout_keys.csv")
PRACTICE = os.path.join(WORK, "practice")
RUNS = os.path.join(WORK, "runs")
KEY_CACHE = os.path.join(WORK, "key_cache.parquet")
REPORTS = os.path.join(ROOT, "logs", "validation")
EXPERIMENTS = os.path.join(ROOT, "logs", "experiments.csv")

# ---- hidden-test facts (data page and the visible test file) ----
TEST_ADDUCTS = ["[M+H]+", "[M+NH4]+", "[M+Na]+", "[M+K]+", "[M-H2O+H]+", "[M-2H2O+H]+",
                "[M-H]-", "[M-H2O-H]-", "[M+CH2O2-H]-", "[M+Cl]-"]
PEAK_LIMIT_DA = 2.2          # the visible test has no peak above precursor + 2.185 Da
MASS_RANGE = (157.0, 1159.0)  # neutral mass of the hidden molecules

# ---- suites ----
# Base draws: 5 random draws of spectra and classes (src/03_make_practice.py makes them).
BASE_SUITES = [f"draw{d}" for d in range(5)]
# Edge suites: the molecules and classes of draw0, with 1 hard condition. Paired with draw0.
EDGE_SUITES = {
    "edge_noise":   "20% extra random noise peaks (height 0.001 to 0.02) in each spectrum",
    "edge_dropout": "30% of the small peaks (height below 0.05) removed",
    "edge_shift":   "all m/z values shifted by -1.5 ppm plus a random 0 +/- 1.5 ppm for each molecule",
    "edge_single":  "only 1 spectrum for each molecule",
    "edge_neg":     "only the negative-mode spectra (molecules without them are dropped)",
    "edge_absent2": "the truth is in no library (all molecules class 2)",
    "edge_absent3": "the truth is in no library and in no candidate list (all molecules class 3)",
}
# Sealed final exam: NEW structures (not in any draw). Never use them for a decision during the work.
# Open them only with --final, at the end (phase 5). Each opening is logged in logs/sealed-usage.csv.
SEALED_SUITES = ["sealed0", "sealed1"]
SEALED_BOARD = (200, 100)   # private and public board sizes for the 400-molecule sealed draws
SEALED_MAX_USES = 3

# Slow suites: 400 molecules of draw0 and draw1, for slow methods such as the 0.509 pipeline
# (about 6 hours on a Kaggle T4 for each suite). Picked with the board weights, without repeats.
SLOW_SUITES = {"slow0": "draw0", "slow1": "draw1"}
SLOW_N = 400

# Clean suites (lesson L27): structures that are NOT in train.parquet (public Enveda-180 release, timsTOF).
# The public models never trained on them, so the practice level of a public pipeline is fair.
# Built by src/valid/clean_suite.py. Never use the release in a submission (lesson L28).
CLEAN_SUITES = ["clean0"]
CLEAN_N = 400
CLEAN_GROUP = "E_clean_e180"
# Class 3 clean suites (Q01b, L30, L33): the clean molecules with every answer blocked in the database stores.
# Only a harness run with the class 3 block can give them (built by src/valid/clean_c3_suite.py).
CLEAN_C3_SUITES = ["clean0c3"]
# Lesson L35 (1 Dec): a "rare-adduct-only" molecule has no [M+H]+ and no [M-H]- spectrum. The visible test has
# 9 of 400 (2.25%); clean0 has 59 of 233 (25%), draws about 6%. The board weights of the clean suites give these
# molecules the test share. Draw and slow suites keep their old weights (their old reports stay valid).
MAIN_ADDUCTS = ["[M+H]+", "[M-H]-"]
RARE_ONLY_W = 0.0225
RARE_ONLY_RAKE_PREFIXES = ("clean",)

# Tiers: which suites a run uses. Use "quick" for slow methods, "full" before a decision.
TIERS = {
    "quick": ["draw0", "edge_shift", "edge_absent2"],
    "standard": BASE_SUITES[:3] + ["edge_shift", "edge_noise", "edge_single", "edge_absent2"],
    "full": BASE_SUITES + list(EDGE_SUITES),
    "slow": list(SLOW_SUITES),
    "clean": list(CLEAN_SUITES),
    "clean3": list(CLEAN_C3_SUITES),
    # classes 2 and 3 together (paired molecules); the board weights give class 3 about 72% (CLASS_W 0.52 / 0.20)
    "clean23": list(CLEAN_SUITES) + list(CLEAN_C3_SUITES),
}

# ---- boards (simulated private and public parts) ----
GROUP_W = {"A_np_examples": 0.60, "B_enveda180": 0.25, "C_other_np": 0.15}
CLASS_W = {1: 0.28, 2: 0.20, 3: 0.52}            # first guess (thread 748524); Gate 2 adjusts it
CLASS_MIX_ALTERNATIVES = {                         # robustness: the true mix is not known
    "guess_28_20_52": {1: 0.28, 2: 0.20, 3: 0.52},
    "more_class1_45_25_30": {1: 0.45, 2: 0.25, 3: 0.30},
    "more_class3_15_20_65": {1: 0.15, 2: 0.20, 3: 0.65},
    "equal_33_33_33": {1: 1 / 3, 2: 1 / 3, 3: 1 / 3},
}
N_PRIVATE, N_PUBLIC, N_BOARDS = 275, 125, 20
BOARD_SEED = 7

# ---- slices: molecule groups that the hidden test can hold ----
SLICE_MIN_MOLECULES = 30

# ---- the rule to accept a change (plan, section 2) ----
ACCEPT = {
    "min_board_win_share": 0.60,   # WARNING only: boards reuse the same structures (lesson L12)
    "max_class_loss": 0.01,        # no class loses more than 0.01
    "max_edge_loss": 0.01,         # no edge suite loses more than 0.01
    "warn_slice_loss": 0.02,       # a slice with a larger loss gives a warning
    "min_prob_positive": 0.90,     # structure-level resampling: P(gain > 0) must be 90% or more
    "bootstrap_rounds": 2000,
}

# ---- leak checks: training files that must not hold a held-out structure ----
# Each entry: path, separator, the column with the official metric key.
TRAINING_MANIFESTS = [
    (os.path.join(WORK, "glacier_tims", "labels.tsv"), "\t", "metric_key"),
]

# ---- methods ----
# "target_cls" (optional): the class that the change is for. A test without that class gives NO VERDICT (lesson L32).
# "local": the pipeline runs it. "external": it runs on Kaggle or Colab; put its files at
#   data/work/runs/<method>/<suite>/submission.csv and the pipeline scores the suites that exist.
METHODS = {
    "libsearch10": {"type": "local", "fn": "valid.methods:libsearch", "params": {"ppm": 10.0},
                    "note": "simple cosine library search, 10 ppm (test method)"},
    "libsearch3": {"type": "local", "fn": "valid.methods:libsearch", "params": {"ppm": 3.0},
                   "note": "the same, 3 ppm (test method)"},
    # Harness v1: the candidate lists of the public pipelines are fixed files that still hold the held-out
    # structures. Their library spectra are removed, so class 3 molecules behave as class 2 ("class 2-like").
    # Class 2 and 3 molecules found in an OUTSIDE library are left out (external_presence.csv).
    "p509": {"type": "external", "class3_as_class2": True,
             "note": "public 0.509 pipeline (ishankarnick), Kaggle harness"},
    "p505": {"type": "external", "class3_as_class2": True,
             "note": "public 0.505 pipeline (kozykappa), no virtual-structure layer, Kaggle harness"},
    # Q04 (30 Nov): the p509 clean0 run with its VT merge replayed offline (src/valid/vt_replay.py); the files are
    # built from the run's own lists, so they exist only for clean0. kmax 1 is the public 0.511/0.512 setting.
    "p509_kmax1": {"type": "external", "class3_as_class2": True, "target_cls": 3,
                   "note": "p509 with VT kmax 1 (offline replay of the clean0 run)"},
    "p509_kmax0": {"type": "external", "class3_as_class2": True, "target_cls": 3,
                   "note": "p509 with no VT inserts (kmax 0, offline replay of the clean0 run)"},
    # Q11 (1 Dec; first named Q05 by mistake, the ID of the NPX idea): 1 harness run of p512 + the ICE/GL re-rank cell (from public exp355) gives an exact pair:
    # p512 = stages/submission_pre_icegl2.csv (the list before the re-rank), p512icegl = the final submission.
    "p512": {"type": "external", "class3_as_class2": True,
             "note": "public 0.512 pipeline (our current submission), the pre-ICE/GL file of the p512icegl run"},
    "p512icegl": {"type": "external", "class3_as_class2": True,
                  "note": "p512 + ICE/GL isomer re-rank (0.5 ICEBERG + 0.5 GLACIER, MassSpecGym weights)"},
    # Q14 (1 Dec): the no-VT final selection (gate P5:G1). Judged on clean23 against p512icegl. It is a safety
    # choice, not a gain idea: keep it if it is not worse than p512icegl by more than the noise.
    "p512icegl_novt": {"type": "external", "class3_as_class2": True,
                       "note": "Q14: p512icegl without the VT cell and the inputs casmi26-vt0, vtlp, vtpid"},
    # Q12 lever B (2 Dec): molecules with a close library match (lib_max >= 0.9) also get the PubChem proposals at
    # the gentle slots 4, 8, 12, 16, 20 (src/q12/build_q12.py). Target: class 2 answers that only PubChem holds.
    "p512icegl_q12b": {"type": "external", "class3_as_class2": True, "target_cls": 2,
                       "note": "Q12 lever B: p512icegl + PubChem proposals for library-gated molecules"},
    # Q15 (3 Dec): the public base moved to 0.520 (kozykappa v66ag + overlay + ICE/GL, notebooks/p520). Our copy
    # with its packed cells unpacked (src/p520/build_p520.py) is p520_base; p520_q12b adds lever B (the same 2-anchor
    # patch inside the same pinned inner pipeline). Judge p520_q12b against p520_base on clean0 (paired runs).
    "p520_base": {"type": "external", "class3_as_class2": True,
                  "note": "public 0.520 pipeline (V66AG analog channel + formula overlay + guarded ICE/GL), Kaggle harness"},
    "p520_q12b": {"type": "external", "class3_as_class2": True, "target_cls": 2,
                  "note": "Q15: p520 + lever B (PubChem proposals for library-gated molecules)"},
    # Q15 moved to the 0.521 base (4 Dec): kozykappa/casmi26-lb-0-521-isomer-fusion-as355 = the 0.520 notebook with
    # 1 changed line (ICEGL_GL_POLICY 'H1N1' -> 'AS355': the GLACIER input also takes [M+Na]+ spectra). Diff checked.
    # Judge p521_q12b against p521_base on clean0 (paired runs). The p520_* runs were never pushed.
    "p521_base": {"type": "external", "class3_as_class2": True,
                  "note": "public 0.521 pipeline (p520 with GLACIER input policy AS355), Kaggle harness"},
    "p521_q12b": {"type": "external", "class3_as_class2": True, "target_cls": 2,
                  "note": "Q15: p521 + lever B (PubChem proposals for library-gated molecules)"},
    # Q17 (4 Dec): the same p521_q12b notebook, with GLACIER weights = M0 v2 (our timsTOF fine-tune) through the private
    # dataset itsasup/casmi26-glacier (shortest path wins in both GLACIER finders). Judge vs p521_q12b on clean0.
    "p521_q12b_m0v2": {"type": "external", "class3_as_class2": True, "target_cls": 2,
                       "note": "Q17: p521_q12b with M0 v2 GLACIER weights (frozen GL term + ICE/GL isomer re-rank)"},
    # Q18 (6 Dec): p521_q12b_m0v2 + the 2 public steps 0.521 -> 0.524: ICE+GL fusion weights 0.65/0.65 (0.522) and STRAT
    # (0.524: weak molecules get the list from before the overlay). Built by src/p520/build_strat.py. Judge vs p521_q12b_m0v2.
    "p521_q12b_m0v2_fs": {"type": "external", "class3_as_class2": True, "target_cls": 2,
                          "note": "Q18: p521_q12b_m0v2 + ICE+GL fusion 0.65 + STRAT weak-group restore"},
    # Q21 (6 Dec): p521_q12b_m0v2 + the real 0.523 delta (panyizhouhahaha): fusion rank 1 kept, weights 0.75/0.75, simulator
    # budget 3000 s, FCLC leader correction. Its [M+Na]+ GLACIER input (AS355) is already in our base. Judge vs p521_q12b_m0v2.
    "p521_q12b_m0v2_v523": {"type": "external", "class3_as_class2": True, "target_cls": 2,
                            "note": "Q21: p521_q12b_m0v2 + 0.523 fusion (rank-1 lock, 0.75, 3000 s) + FCLC"},
    # Q22 (6 Dec): p521_q12b_m0v2 + GLX: molecules without an [M+H]+/[M+Na]+ spectrum send their other trained-adduct
    # spectra ([M-H]-, formate, [M+Cl]-, [M+NH4]+, [M+K]+) to M0 v2 GLACIER (patched runner copy). Judge vs p521_q12b_m0v2.
    "p521_q12b_m0v2_glx": {"type": "external", "class3_as_class2": True, "target_cls": 2,
                           "note": "Q22: p521_q12b_m0v2 + M0 v2 GLACIER on molecules without [M+H]+/[M+Na]+"},
    # Q20 (6 Dec, user fix 1): the 0.524 STRAT weak-group restore ALONE on p521_q12b_m0v2 (fusion weight stays 0.5).
    # Judge vs p521_q12b_m0v2. The board copy is casmi-baseline-p521-q12b-m0v2-strat.
    "p521_q12b_m0v2_strat": {"type": "external", "class3_as_class2": True, "target_cls": 2,
                             "note": "Q20: p521_q12b_m0v2 + STRAT weak-group restore only (fusion 0.5)"},
}
