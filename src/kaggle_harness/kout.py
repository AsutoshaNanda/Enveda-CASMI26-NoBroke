"""Download output files of a Kaggle run that match a pattern, from ALL pages of the file list.

  /opt/anaconda3/bin/python src/kaggle_harness/kout.py OWNER/KERNEL OUT_DIR 'REGEX'

Why: kaggle 2.1.2 `kernels output` reads only the first page of the output list, so late files (for example
vt_lists.json or the stage submissions) are never found (lesson L27).
"""
import os
import re
import sys
import urllib.request

from kaggle.api.kaggle_api_extended import KaggleApi
from kagglesdk.kernels.types.kernels_api_service import ApiListKernelSessionOutputRequest


def main(kernel, out, pattern):
    pat = re.compile(pattern)
    owner, slug = kernel.split("/")
    api = KaggleApi()
    api.authenticate()
    os.makedirs(out, exist_ok=True)
    got, token = [], None
    with api.build_kaggle_client() as k:
        for _ in range(500):
            req = ApiListKernelSessionOutputRequest()
            req.user_name, req.kernel_slug = owner, slug
            if token:
                req.page_token = token
            resp = k.kernels.kernels_api_client.list_kernel_session_output(req)
            for f in resp.files or []:
                name = f.file_name
                if pat.search(name):
                    dst = os.path.join(out, name)
                    os.makedirs(os.path.dirname(dst) or out, exist_ok=True)
                    urllib.request.urlretrieve(f.url, dst)
                    got.append(name)
            token = resp.next_page_token
            if not token:
                break
    print(f"downloaded {len(got)} files to {out}")
    for g in got:
        print(" ", g)


if __name__ == "__main__":
    main(*sys.argv[1:4])
