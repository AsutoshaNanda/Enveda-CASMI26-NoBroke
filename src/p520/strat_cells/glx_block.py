            # ===== Q22 (ours, 6 Dec): M0 v2 GLACIER also scores molecules without an [M+H]+ / [M+Na]+ spectrum =====
            # M0 v2 trained on 7 adducts in both modes, but the runner covers only positive [M+H]+ / [M+Na]+. Molecules
            # that have NO such spectrum get their other trained-adduct spectra ([M-H]-, formate, [M+Cl]-, [M+NH4]+,
            # [M+K]+). Molecules that are covered now keep exactly the same GLACIER input, and they come first (time
            # budget). The runner is a patched copy in /kaggle/working (COV and is_covered only). Any error: old input.
            _glx_pkg = _gl_pkg
            if globals().get('GLX_ON', True):
                try:
                    _glx_map = {'[M+H]+': '[M+H]+', '[M+Na]+': '[M+Na]+', '[M+NH4]+': '[M+NH4]+', '[M+K]+': '[M+K]+',
                                '[M-H]-': '[M-H]-', '[M+CH2O2-H]-': '[M+CHO2]-', '[M+FA-H]-': '[M+CHO2]-',
                                '[M+CHO2]-': '[M+CHO2]-', '[M+Cl]-': '[M+Cl]-'}
                    _glx_cov = {_it['mid'] for _it in _gl_items if _it['spectra']}
                    _glx_extra = []
                    for _it in _ice_fuse.build_ice_input(_test_df, _cands_by_mid, covered_only=False):
                        if _it['mid'] in _glx_cov:
                            continue
                        _sp = [dict(_s, adduct=_glx_map[_s['adduct']]) for _s in _it['spectra']
                               if _s.get('adduct') in _glx_map
                               and str(_s.get('mode', '')).lower()[:3] == ('neg' if _s['adduct'].endswith('-') else 'pos')]
                        if _sp:
                            _glx_extra.append(dict(_it, spectra=_sp))
                    if _glx_extra:
                        _glx_dir = '/kaggle/working/glx_pkg'
                        if not os.path.isdir(_glx_dir):
                            _fw_shutil.copytree(_gl_pkg, _glx_dir)
                        _rp = os.path.join(_glx_dir, 'gl_runner.py')
                        _rs = open(_rp).read()
                        _old_cov = "COV = ('[M+H]+', '[M+Na]+')"
                        _new_cov = "COV = ('[M+H]+', '[M+Na]+', '[M+NH4]+', '[M+K]+', '[M-H]-', '[M+CHO2]-', '[M+Cl]-')"
                        _old_ret = "    return bool(pos and sp.get('adduct') in COV)"
                        _new_ret = ("    neg = (md == -1) or (isinstance(md, str) and md.lower() in ('negative', 'neg', '-', '-1'))\n"
                                    "    ad = sp.get('adduct')\n"
                                    "    return bool(ad in COV and ((pos and ad.endswith('+')) or (neg and ad.endswith('-'))))")
                        if _new_cov not in _rs:
                            assert _rs.count(_old_cov) == 1 and _rs.count(_old_ret) == 1, 'runner anchors changed'
                            _rs = _rs.replace(_old_cov, _new_cov).replace(_old_ret, _new_ret)
                            open(_rp, 'w').write(_rs)
                        compile(_rs, _rp, 'exec')
                        _glx_mids = {_it['mid'] for _it in _glx_extra}
                        _gl_items = [_it for _it in _gl_items if _it['mid'] not in _glx_mids] + _glx_extra
                        _glx_pkg = _glx_dir
                    _FW['glx'] = dict(extra_molecules=len(_glx_extra), extra_spectra=sum(len(_i['spectra']) for _i in _glx_extra))
                except Exception as _e:
                    _glx_pkg = _gl_pkg
                    _FW['glx'] = f'failed ({type(_e).__name__}: {_e}): old GLACIER input kept'
                print('[glx]', _FW.get('glx'), flush=True)
