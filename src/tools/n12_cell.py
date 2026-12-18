# ===== ours (12 Dec): 12-MODEL RANK-1 VOTE on the public 0.532 (N12) =====
# The 0.532 fusion cell moves only ranks 2-25. This cell lets the same 12 models change rank 1 on a few lists, when they agree.
# A challenger from ranks 2..N12_TOP takes rank 1 (the old leader takes rank 2) only if ALL of these are true:
#   no library match >= 0.80 (the 0.532 cell's own shield); the list was not changed by the 0.531 rank-1 swap;
#   same formula, other metric key; >= N12_MIN_NEON of the 8 neon scorers and >= N12_MIN_JN of V10/V9/CP/V11 score it above the leader;
#   ICEBERG/GLACIER, when they scored both, do not prefer the leader (mean z difference >= 0);
#   combined 12-model signal margin >= N12_MIN_MARGIN. The N12_CAP lists with the largest margin (minus a rank penalty) change.
# Any error, missing state, or time guard: submission.csv stays as the 0.532 cell wrote it. Commit: dry run on the self-test lists.
N12_CAP, N12_TOP, N12_MIN_NEON, N12_MIN_JN, N12_MIN_MARGIN, N12_RANK_PEN, N12_MAX_H = 20, 6, 7, 3, 1.0, 0.5, 8.90
import json as _nj, math as _nm, os as _no, time as _nt, traceback as _ntb
import pandas as _npd


def _n12_picks(final, state, e160, formula, key, skip=(), zfun=None):
    """final: {mid: [smiles]}; state: export of the 0.532 cell. Returns (picks sorted by metric, counts)."""
    zfun = zfun or _c2_z
    st, out = {}, []
    def hit(k):
        st[k] = st.get(k, 0) + 1
    def fin(v):
        return v is not None and _nm.isfinite(v)
    for mid, S in state.items():
        L = final.get(mid)
        hit('lists')
        if not L or len(L) < 2:
            hit('short'); continue
        if mid in skip:
            hit('swapped_before'); continue
        pos = {s: i for i, s in enumerate(S['top25'])}
        lead = L[0]
        if lead not in pos or not S['valid'][pos[lead]]:
            hit('leader_unscored'); continue
        fl = formula(lead)
        same = [(r, s) for r, s in enumerate(L[1:N12_TOP], 2) if s in pos and S['valid'][pos[s]] and fl and formula(s) == fl]
        if not same:
            hit('no_isomer'); continue
        T = list(S['top25'])
        JZ = [zfun(T, (e160.get(n) or {}).get(mid) or {}) for n in ('_v10_out', '_v9_out', '_cp_out', '_v11_out')]
        IZ = [zfun(T, (e160.get(n) or {}).get(mid) or {}) for n in ('_ice_out', '_gl_out')]
        best = None
        for r, c in same:
            i, j = pos[c], pos[lead]
            neon = [a[i] - a[j] for a in S['neon'].values()]
            if len(neon) < N12_MIN_NEON or sum(d > 0 for d in neon) < N12_MIN_NEON:
                continue
            jn = [z[c] - z[lead] for z in JZ if fin(z.get(c)) and fin(z.get(lead))]
            if sum(d > 0 for d in jn) < N12_MIN_JN:
                continue
            ig = [z[c] - z[lead] for z in IZ if fin(z.get(c)) and fin(z.get(lead))]
            if ig and sum(ig) / len(ig) < 0:
                continue
            margin = S['sig'][i] - S['sig'][j]
            if not (_nm.isfinite(margin) and margin >= N12_MIN_MARGIN):
                continue
            m = margin - N12_RANK_PEN * _nm.log(r)
            if best is None or m > best['metric']:
                best = dict(mid=mid, lead=lead, chal=c, rank=r, metric=round(m, 5), margin=round(margin, 5),
                            neon=sum(d > 0 for d in neon), jn=sum(d > 0 for d in jn), icegl=len(ig))
        if best is None:
            hit('no_agreement'); continue
        kl, kc = key(lead), key(best['chal'])
        if not kl or not kc or kl == kc:
            hit('same_key'); continue
        hit('eligible')
        out.append(best)
    out.sort(key=lambda e: (-e['metric'], e['mid']))
    return out[:N12_CAP], dict(st, fired=min(len(out), N12_CAP))


def _n12_apply(final, picks):
    res = {m: list(L) for m, L in final.items()}
    for e in picks:
        L = res[e['mid']]
        assert L[0] == e['lead'] and e['chal'] in L[1:]
        res[e['mid']] = [e['chal'], e['lead']] + [s for s in L[1:] if s != e['chal']]
        assert sorted(res[e['mid']]) == sorted(L)
    return res


def _n12_run(work='/kaggle/working'):
    t0, rerun = _nt.time(), bool(globals().get('IS_RERUN'))
    path = _no.path.join(work, 'submission.csv')
    state, e160 = globals().get('_N12_STATE'), globals().get('_C2_E160_STATE')
    if not isinstance(state, dict) or not state or not isinstance(e160, dict):
        raise RuntimeError('12-model state is missing')
    if rerun and (t0 - float(NB_T0)) / 3600 > N12_MAX_H:
        print('[n12] NO CHANGE: time guard', flush=True); return
    sub = _npd.read_csv(path, dtype=str, keep_default_na=False)
    if rerun:
        final = {str(m): [s for s in x.split(';') if s] for m, x in zip(sub.molecule_id, sub.smiles)}
    else:
        final = {m: list(S['order']) for m, S in state.items()}      # commit: only the self-test lists have scores
    skip = set()
    p = _no.path.join(work, 'c2a_real_audit.json')
    if rerun and _no.path.isfile(p):
        a = _nj.load(open(p))
        skip = {str(e['mid']) for e in a.get('fired', [])} if a.get('written') else set()
    formula, key = _c2_chem()
    picks, st = _n12_picks(final, state, e160, formula, key, skip)
    new = _n12_apply(final, picks)
    _nj.dump(dict(stats=st, picks=picks, rerun=rerun, seconds=round(_nt.time() - t0, 1)), open(_no.path.join(work, 'n12_audit.json'), 'w'), indent=1)
    print('[n12]', 'live' if rerun else 'commit dry run', _nj.dumps(st), flush=True)
    if not rerun:
        for m, S in state.items():
            print('[n12] self-test list', m, 'models', len(S['neon']), 'top', len(S['top25']), 'finite sig', all(_nm.isfinite(v) for v in S['sig']), flush=True)
        return
    if not picks:
        return
    res = sub.assign(smiles=[';'.join(new[str(m)]) for m in sub.molecule_id])
    assert int((res.smiles != sub.smiles).sum()) == len(picks)
    tmp = path + '.n12_tmp'
    res.to_csv(tmp, index=False)
    assert _npd.read_csv(tmp, dtype=str, keep_default_na=False).equals(res)
    sub.to_csv(_no.path.join(work, 'submission_pre_n12.csv'), index=False)
    _no.replace(tmp, path)


if __name__ != 'n12_test':
    try:
        _n12_run()
    except Exception:
        _ntb.print_exc()
        if not globals().get('IS_RERUN'):
            raise
        print('[n12] error: submission.csv left as the 0.532 cell wrote it', flush=True)
