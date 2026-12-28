#!/usr/bin/env bash
# 10858 证据落盘：起 http.server 抓真实请求日志 → 连跑两轮 32 条断言 → 清单自校验
# 输出：evidence/verify_run.txt（含 date -Is / exit 码 / SUMMARY）、
#       evidence/verify_reference.{txt,json}（验收器自写）、evidence/verify_sources.txt
set -u
cd "$(dirname "$0")/.." || exit 1
PKG=$(pwd)
OUT="$PKG/evidence/verify_run.txt"
PORT=8187

{
  echo "# 10858 青禾食堂 · 门店月度损益看板 —— 证据落盘"
  echo "date=$(date -Is)"
  echo "note=evidence 落盘不含 git sha（避免提交后清单漂移）"
  echo "pwd=$PKG"
  echo "host=$(hostname) user=$(whoami)"
  echo "python=$(python3 -V 2>&1)"
  echo "playwright=$(python3 -m playwright --version 2>&1 | head -1)"
  echo
  echo "## 1. 参考成品文件"
  ls -l 03_reference/index.html 03_reference/src/app.js 03_reference/src/data.js 03_reference/src/styles.css
  echo "外链扫描（应为 0 行）："
  grep -rnoE "https?://[^\"' )]+" 03_reference/index.html 03_reference/src/ || echo "  (none)"
  echo
  echo "## 2. http.server 真实请求日志（127.0.0.1:$PORT）"
} > "$OUT"

python3 -m http.server "$PORT" --bind 127.0.0.1 --directory 03_reference > /tmp/srv10858.log 2>&1 &
SRV=$!
sleep 1.2
for p in index.html src/styles.css src/data.js src/app.js; do
  code=$(curl -s -o /dev/null -w "%{http_code}" "http://127.0.0.1:$PORT/$p")
  echo "GET /$p -> $code" >> "$OUT"
done
kill "$SRV" 2>/dev/null
wait "$SRV" 2>/dev/null
sed 's/^/  srv| /' /tmp/srv10858.log >> "$OUT"

echo "" >> "$OUT"
echo "## 3. 连跑两轮 check_reference.py（32 条断言）" >> "$OUT"
for i in 1 2; do
  echo "" >> "$OUT"
  echo "### round $i  start=$(date -Is)" >> "$OUT"
  python3 04_rubric/check_reference.py --shots > "/tmp/chk10858_r$i.txt" 2>&1
  rc=$?
  echo "exit=$rc  end=$(date -Is)" >> "$OUT"
  cat "/tmp/chk10858_r$i.txt" >> "$OUT"
done

echo "" >> "$OUT"
echo "## 4. 留证截图" >> "$OUT"
ls -l "$PKG/evidence/shots/" >> "$OUT"
echo "done=$(date -Is)" >> "$OUT"

# 本文件到此封版；下面两行只写 stdout / evidence/verify_sources.txt（自引用豁免），
# 绝不再往 $OUT 追加，避免「清单算完又被改」的循环漂移。
python3 make_manifest.py
python3 verify_sources.py > "$PKG/evidence/verify_sources.txt" 2>&1
echo "verify_sources exit=$?"
head -4 "$PKG/evidence/verify_sources.txt"
