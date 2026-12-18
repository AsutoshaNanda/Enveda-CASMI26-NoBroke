"""The rule that decides if an outside file is a SPECTRAL leak (lessons L21 and L26).

A file is "spectral" only if it holds peaks or spectrum embeddings, or it is the index of such a file
(the DreaMS index, GNPS metadata, external spectra). Its name alone ("spectra_folds") does not count, and a
precursor m/z or spectrum id column alone does not count: fold lists and splits have no spectra.
harness_cell.py holds a copy of the same 2 constants (it runs as 1 notebook cell); test_harness.py checks
that both give the same answer.
"""
PEAK_COLS = {"mzs", "ms2_mzs", "intensities", "ms2_normalized_intensities", "peaks", "ms2_peaks",
             "mz_array", "intensity_array", "embedding", "embeddings"}
INDEX_NAMES = ("dreams", "ext_meta", "spec_meta", "external_delta")


def kind(basename, columns):
    low = {c.lower() for c in columns}
    name = basename.lower()
    return "spectral" if (low & PEAK_COLS or any(n in name for n in INDEX_NAMES)) else "structures"
