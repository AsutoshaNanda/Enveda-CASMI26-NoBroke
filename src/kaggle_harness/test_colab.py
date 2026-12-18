"""Test the Colab runner on this computer with small fake inputs (no Colab, no GPU, no downloads).

  /opt/anaconda3/envs/casmi/bin/python src/kaggle_harness/test_colab.py      -> prints COLAB_TEST_OK

It runs the real notebook cells 1, 3 and 4 with the paths moved to a temporary folder, and a fake `kaggle`
download. Checks: each method sees exactly its own Kaggle inputs (p505 must not see the 4 extra datasets of
p509), the preflight finds every needed file, and a missing input stops the run before the long step.
"""
import json
import os
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NB = ROOT / "notebooks/colab-harness/colab_harness.ipynb"


def cells():
    nb = json.load(open(NB))
    return ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]


def fake_sh(tmp):
    py = f"cp{sys.version_info.major}{sys.version_info.minor}"

    def sh(cmd):
        dest = Path(cmd[cmd.index("-p") + 1])
        if cmd[1] == "datasets":
            ref = cmd[3]
            (dest / "data.bin").write_bytes(b"x")
            if ref == "sanpier/casmi-spectrum-model-v1":
                (dest / "casmi_spectrum_model_v1").mkdir()
                for n in ("final_model.pt", "config.json"):
                    (dest / "casmi_spectrum_model_v1" / n).write_bytes(b"x")
            if ref == "itsasup/casmi-valid-pack":
                (dest / "slow0").mkdir()
                (dest / "slow0" / "suite_test.parquet").write_bytes(b"x")
                (dest / "holdout_inchikey14.csv").write_text("inchikey14,metric_key\n")
            if ref == "metric/rdkit-2026-3-3-wheel":
                (dest / f"rdkit-2026.3.3-{py}-{py}-manylinux_2_28_x86_64.whl").write_bytes(b"x")
            if ref == "itsasup/casmi-colab-harness":
                for m in ("p509", "p505"):
                    (dest / f"casmi-harness-{m}-slow0.ipynb").write_text("{}")
        elif cmd[1] == "competitions":
            with zipfile.ZipFile(dest / "comp.zip", "w") as z:
                z.writestr("train.parquet", "x")
                z.writestr("test.parquet", "x")
        else:
            (dest / "out.bin").write_bytes(b"x")
        return ""
    return sh


def main():
    tmp = Path(tempfile.mkdtemp())
    try:
        c = cells()
        fix = lambda s: s.replace("/kaggle", str(tmp / "kaggle")).replace("/content", str(tmp / "content"))
        c0 = fix(c[0]).replace("assert free_gb >= 140", "assert free_gb >= 0")
        c0 = c0.replace("print(subprocess.run(['nvidia-smi', '--query-gpu=name,memory.total', '--format=csv,noheader'],\n"
                        "                     capture_output=True, text=True).stdout or 'NO GPU')", "")
        g = {}
        exec(c0, g)
        g["sh"], g["KAGGLE"] = fake_sh(tmp), "kaggle"
        exec(fix(c[2]), g)
        exec(fix(c[3]), g)
        inp = Path(g["INPUT"])

        def visible():
            ds = {f"{p.parent.name}/{p.name}" for p in (inp / "datasets").glob("*/*")}
            nbk = {f"{p.parent.name}/{p.name}" for p in (inp / "notebooks").glob("*/*")}
            comp = {p.name for p in (inp / "competitions").glob("*")}
            return ds, nbk, comp

        for m in ("p509", "p505", "p509"):
            g["unstage"](); g["stage"](m); g["preflight"](m)
            ds, nbk, comp = visible()
            want = g["SOURCES"][m]
            assert ds == set(want["datasets"]), f"{m}: datasets differ: {ds ^ set(want['datasets'])}"
            assert nbk == set(want["kernels"]), f"{m}: kernels differ"
            assert comp == set(want["competitions"]), f"{m}: competition differs"
            print(f"PASS {m}: exactly {len(ds)} datasets, {len(nbk)} kernel, {len(comp)} competition visible")
        extra = set(g["SOURCES"]["p509"]["datasets"]) - set(g["SOURCES"]["p505"]["datasets"])
        assert len(extra) == 4, extra
        g["unstage"](); g["stage"]("p505")
        assert not ({f"{p.parent.name}/{p.name}" for p in (inp / "datasets").glob("*/*")} & extra)
        print(f"PASS p505 does not see the {len(extra)} extra p509 datasets")
        # negative control: a missing model must stop the run in the preflight
        model = next(inp.rglob("final_model.pt"))
        model.unlink()
        try:
            g["preflight"]("p505")
            sys.exit("FAIL: the preflight did not stop on a missing model")
        except AssertionError:
            print("PASS the preflight stops on a missing model (negative control)")
        print("COLAB_TEST_OK")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
