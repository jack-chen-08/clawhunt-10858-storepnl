#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重打 source-manifest.json（逐文件 bytes + sha256）。

用法： python3 make_manifest.py
口径与 verify_sources.py 完全共用（同一个 walk_files / sha256_of），不会两边漂移。
注意：evidence/verify_run.txt 必须在打清单之前存在；evidence/verify_sources.txt 属自引用豁免。
"""
import os
import sys
from datetime import datetime

sys.dont_write_bytecode = True

ROOT = os.path.dirname(os.path.abspath(__file__))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import verify_sources as vs  # noqa: E402


def main():
    rels = sorted(vs.walk_files(ROOT))
    files = []
    for rel in rels:
        ap_ = os.path.join(ROOT, rel)
        files.append({"path": rel, "bytes": os.path.getsize(ap_), "sha256": vs.sha256_of(ap_)})
    manifest = {
        "schema": vs.SCHEMA,
        "task_id": vs.TASK_ID,
        "task": "B1 Visual Coding · 财务报表·数据看板·中等 · 连锁门店月度损益（P&L）看板",
        "generated_at": datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
        "file_count": len(files),
        "total_bytes": sum(f["bytes"] for f in files),
        "files": files,
    }
    out = os.path.join(ROOT, vs.MANIFEST_NAME)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(vs.json.dumps(manifest, ensure_ascii=False, indent=2))
        fh.write("\n")
    print("manifest files=%d total_bytes=%d -> %s" % (len(files), manifest["total_bytes"], out))


if __name__ == "__main__":
    main()
