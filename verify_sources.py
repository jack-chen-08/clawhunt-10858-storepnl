#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""source-manifest.json 自校验（清单 → 磁盘、磁盘 → 清单，双向）。

用法：
    python3 verify_sources.py            # 打印明细
    python3 verify_sources.py --quiet    # 只打印结论行

输出（唯一权威格式，供交付回报引用）：
    checked=<N> bad=<M>
    manifest files=<N> missing=<a> mismatch=<b> extra=<c>
    MANIFEST OK
退出码：0 全对；1 有差异。
"""
import argparse
import hashlib
import json
import os
import sys

TASK_ID = 10858
MANIFEST_NAME = "source-manifest.json"
SCHEMA = "source-manifest/1"
SELF_REF = "evidence/verify_sources.txt"   # 本脚本输出，属自引用豁免
EXCLUDE_DIRS = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv", ".ipynb_checkpoints"}
EXCLUDE_SUFFIX = (".pyc", ".pyo", ".orig", ".rej", ".DS_Store")
SELF_NAMES = {".DS_Store", "Thumbs.db"}


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def walk_files(root):
    out = set()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]
        for name in filenames:
            if name in SELF_NAMES or name.endswith(EXCLUDE_SUFFIX):
                continue
            rel = os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/")
            if rel in (SELF_REF, MANIFEST_NAME):
                continue
            out.add(rel)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    root = os.path.dirname(os.path.abspath(__file__))
    manifest_path = os.path.join(root, MANIFEST_NAME)
    if not os.path.exists(manifest_path):
        print("checked=0 bad=1")
        print("manifest files=0 missing=0 mismatch=0 extra=0")
        print("FAIL 找不到 %s" % MANIFEST_NAME)
        return 1
    with open(manifest_path, "r", encoding="utf-8") as fh:
        manifest = json.load(fh)

    files = manifest.get("files") or []
    listed = {item["path"]: item for item in files}
    errors = []
    missing = mismatch = extra = 0

    if manifest.get("schema") != SCHEMA:
        errors.append("schema 不是 %s：%r" % (SCHEMA, manifest.get("schema")))
    if manifest.get("task_id") != TASK_ID:
        errors.append("task_id 不是 %s：%r" % (TASK_ID, manifest.get("task_id")))
    if manifest.get("file_count") != len(files):
        errors.append("file_count=%r 与 files 条数 %d 不一致" % (manifest.get("file_count"), len(files)))
    total = sum(item.get("bytes", 0) for item in files)
    if manifest.get("total_bytes") != total:
        errors.append("total_bytes=%r 与逐文件求和 %d 不一致" % (manifest.get("total_bytes"), total))

    for rel, item in sorted(listed.items()):
        ap_ = os.path.join(root, rel)
        if not os.path.exists(ap_):
            errors.append("清单有、磁盘无：%s" % rel)
            missing += 1
            continue
        size = os.path.getsize(ap_)
        if size != item.get("bytes"):
            errors.append("字节数不符：%s（清单 %s，实际 %d）" % (rel, item.get("bytes"), size))
            mismatch += 1
        if sha256_of(ap_) != item.get("sha256"):
            errors.append("sha256 不符：%s" % rel)
            mismatch += 1

    on_disk = walk_files(root)
    for rel in sorted(on_disk - set(listed)):
        errors.append("磁盘有、清单无（漏登记）：%s" % rel)
        extra += 1

    for dirpath, dirnames, _ in os.walk(root):
        for d in list(dirnames):
            if d in EXCLUDE_DIRS and d != ".git":
                rel = os.path.relpath(os.path.join(dirpath, d), root).replace(os.sep, "/")
                errors.append("残留构建/缓存目录：%s/" % rel)

    bad = len(errors)
    print("checked=%d bad=%d" % (len(files), bad))
    print("manifest files=%d missing=%d mismatch=%d extra=%d" % (len(files), missing, mismatch, extra))
    if bad:
        for e in errors:
            print("FAIL " + e)
        print("MANIFEST MISMATCH: %d 处差异" % bad)
        return 1
    if not args.quiet:
        print("清单文件数：%d" % len(files))
        print("清单总字节：%d" % total)
        print("磁盘实际文件：%d（与清单逐条一致；source-manifest.json 与 evidence/verify_sources.txt 属自引用豁免）" % len(on_disk))
    print("MANIFEST OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
