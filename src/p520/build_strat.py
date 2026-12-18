"""Q18 (6 Dec): add 2 public changes to our plain p521_q12b notebook.

  1. The 0.522 change (kozykappa "isomer-fusion-as355-0-65", deleted later; confirmed by banany338's explainer):
     the ICE+GL fusion weights go from [0.5, 0.5] to [0.65, 0.65].
  2. The 0.524 change (omerfarukmerey "rerank only where it helps", STRAT): a copy of the answer lists is saved
     right before the formula-consensus overlay. At the end, each weak molecule gets that copy back. A molecule is weak
     when library_max < 0.825, the external-library stage left its rank 1 alone, and all its spectra are positive.
     On our base this undoes the overlay and the ICE+GL fusion for weak molecules (our base has no AN2 cell).
     The 3 cells are in src/p520/strat_cells/, copied unchanged.

  python src/p520/build_strat.py --src notebooks/p521-q12b --name p521-q12b-fs
  python src/kaggle_harness/build_harness.py --source notebooks/p521-q12b-fs --suite clean0 --owner <kaggle-user> \
         --name asu-casmi-harness-p521-q12b-m0v2-fs-clean0
  python src/p520/build_p520.py pack --nb notebooks/asu-casmi-harness-p521-q12b-m0v2-fs-clean0
  (then add <kaggle-user>/casmi26-glacier to dataset_sources, as for the M0 v2 harness)
"""
import argparse
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CELLS = os.path.join(ROOT, "src", "p520", "strat_cells")
OLD_W = "[0.5, 0.5], top_n=25, min_covered=2)"
FUSION = "Forward MS/MS Isomer Fusion v2"
OVERLAY = '"""Bounded shortlist rerankers'


def src_of(c):
    return "".join(c["source"]) if isinstance(c["source"], list) else c["source"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--fusion", type=float, default=0.65, help="ICE+GL fusion weight for both simulators")
    ap.add_argument("--no-strat", action="store_true")
    ap.add_argument("--v523", action="store_true",
                    help="the 0.523 change (panyizhouhahaha): its fusion cell (rank 1 kept, weights 0.75, 3000 s) + FCLC cell; "
                         "--fusion is then ignored")
    ap.add_argument("--glx", action="store_true",
                    help="Q22: M0 v2 GLACIER also scores molecules without [M+H]+/[M+Na]+ (strat_cells/glx_block.py)")
    a = ap.parse_args()

    src_dir = os.path.join(ROOT, a.src)
    meta = json.load(open(os.path.join(src_dir, "kernel-metadata.json")))
    nb = json.load(open(os.path.join(src_dir, meta["code_file"])))
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]

    fus = [c for c in code if FUSION in src_of(c)]
    assert len(fus) == 1 and src_of(fus[0]).count(OLD_W) == 1, "fusion anchor changed"
    assert code[-1] is fus[0], "the fusion cell is not the last code cell"
    # (STRAT cells are appended after the fusion cell and after FCLC, so STRAT always runs last)
    mk = lambda s: {"cell_type": "code", "metadata": {}, "source": s, "outputs": [], "execution_count": None}
    if a.v523:
        f523, fclc = (open(os.path.join(CELLS, f"{n}.py")).read() for n in ("fusion523", "fclc523"))
        assert f523.count("ICEGL_GL_POLICY = 'AS355'") == 1 and "FUSE_KEEP1, FUSE_W_ICE, FUSE_W_GL = True, 0.75, 0.75" in f523
        fus[0]["source"] = f523
        nb["cells"].insert(nb["cells"].index(fus[0]) + 1, mk(fclc))
        a.fusion = "0.75 (rank 1 kept) + FCLC"
    else:
        new_w = f"[{a.fusion}, {a.fusion}], top_n=25, min_covered=2)"
        fus[0]["source"] = src_of(fus[0]).replace(OLD_W, new_w)

    if a.glx:
        s = src_of(fus[0])
        anchor, old_run = "            _FW['molecules'] = len(_items)\n", "_gl_out = _gl_fuse.run_gl(_gl_pkg, _gl_items,"
        assert s.count(anchor) == 1 and s.count(old_run) == 1, "glx anchors changed"
        blk = open(os.path.join(CELLS, "glx_block.py")).read()
        s = s.replace(anchor, anchor + blk).replace(old_run, "_gl_out = _gl_fuse.run_gl(_glx_pkg, _gl_items,")
        fus[0]["source"] = s
        a.fusion = f"{a.fusion} + GLX (M0 v2 on molecules without [M+H]+/[M+Na]+)"
    if not a.no_strat:
        ov = [i for i, c in enumerate(nb["cells"]) if c["cell_type"] == "code" and src_of(c).startswith(OVERLAY)]
        assert len(ov) == 1, "overlay anchor changed"
        snap, weak, strat = (open(os.path.join(CELLS, f"{n}.py")).read() for n in ("snapshot", "weak", "strat"))
        nb["cells"].insert(ov[0], mk(snap))
        nb["cells"] += [mk(weak), mk(strat)]
    for c in nb["cells"]:
        if c["cell_type"] == "code":
            compile(src_of(c), "cell", "exec")

    note = (f"**{a.name}**: our p521_q12b + ICE+GL fusion {a.fusion}"
            + ("" if a.no_strat else " + STRAT (weak molecules get the list from before the overlay)")
            + ". See src/p520/build_strat.py.")
    nb["cells"].insert(0, {"cell_type": "markdown", "metadata": {}, "source": note})
    out = os.path.join(ROOT, "notebooks", a.name)
    os.makedirs(out, exist_ok=True)
    fn = f"{a.name}.ipynb"
    json.dump(nb, open(os.path.join(out, fn), "w"), separators=(",", ":"))
    meta.update(id=f"itsasup/{a.name}-source", title=f"{a.name}-source", code_file=fn, is_private=True)
    json.dump(meta, open(os.path.join(out, "kernel-metadata.json"), "w"), indent=1)
    print(f"wrote notebooks/{a.name}/{fn}: {os.path.getsize(os.path.join(out, fn)):,} bytes; fusion {a.fusion}; "
          f"strat {'off' if a.no_strat else 'on'}")


if __name__ == "__main__":
    main()
