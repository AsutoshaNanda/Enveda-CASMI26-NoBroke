# Experiments to do (backlog)

Ideas that wait for a test. When you run one, write the result in `experiments.csv` and mark it done here.

## E1. Peaks above the precursor: a warning flag (asked by you, 22 Nov)

- **Idea:** do not only delete the peaks that are heavier than the whole molecule. Keep a flag on the row.
- **Facts:** 515,880 training rows (20.3%) have peaks more than 2 Da above the precursor. The organizers removed such peaks from all test spectra.
- **Steps:**
  1. Add the column `has_peak_above_precursor` (yes or no) for each training row.
  2. Remove those peaks from the spectrum before the model sees it, so that training matches the test.
  3. Compare flagged and other rows by `precursor_error_ppm`, by library and by adduct.
  4. If flagged rows have larger errors, give them less weight in training, or remove them. Measure the effect on the practice test set.
- **Do not:** give the flag to the model as an input. In the test it is always "no".
- **Status:** not done.

## E2. Intensity floor: which minimum peak height is best (my suggestion, 22 Nov)

- **Idea:** an intensity floor deletes all peaks below a minimum height. Test which floor helps.
- **Fact:** 86.3% of all training peaks (346,804,038 of 401,806,233) are below 0.02 of the highest peak. A floor of 0.02 deletes them all. Do not start there.
- **Steps:**
  0. First count the peaks in finer bands below 0.02 (0.001, 0.002, 0.005, 0.01). Count them separately for the timsTOF rows. Also measure how much of the total peak height each band holds.
  1. Run the same model with floors of 0 (no floor), 0.001, 0.005 and 0.01 of the highest peak.
  2. Also test "keep only the 100 or 200 highest peaks" in place of a floor.
  3. Compare on the practice test set. Look at the class scores and at isomer pairs.
- **Watch for:** small peaks can separate isomers. A high floor can remove them.
- **Status:** not done.
