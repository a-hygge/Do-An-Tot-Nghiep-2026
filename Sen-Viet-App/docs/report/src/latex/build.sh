#!/usr/bin/env bash
set -euo pipefail

LATEX_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC_DIR="$(cd "$LATEX_DIR/.." && pwd)"
REPORT_DIR="$(cd "$SRC_DIR/.." && pwd)"
OUT_PDF="$REPORT_DIR/bao-cao-sen-viet-mau-truong.pdf"
IMAGE_NAME="sen-viet-latex"

PYTHON_EXE="/c/Users/ngoso/AppData/Local/Programs/Python/Python312/python.exe"
if [ ! -x "$PYTHON_EXE" ]; then
  PYTHON_EXE="python3"
fi

echo "[1/4] Generating report.tex from model.json..."
"$PYTHON_EXE" -I -X utf8 "$LATEX_DIR/build_latex.py"

echo "[2/4] Ensuring Docker image '$IMAGE_NAME' exists..."
if ! docker image inspect "$IMAGE_NAME" >/dev/null 2>&1; then
  docker build -t "$IMAGE_NAME" "$LATEX_DIR"
fi

echo "[3/4] Compiling report.tex with XeLaTeX (latexmk) in Docker..."
MSYS_NO_PATHCONV=1 docker run --rm -v "$SRC_DIR:/work" -w /work/latex "$IMAGE_NAME" \
  latexmk -xelatex -g -interaction=nonstopmode -halt-on-error report.tex

echo "[4/4] Copying PDF to $OUT_PDF..."
cp -f "$LATEX_DIR/report.pdf" "$OUT_PDF"
echo "Done: $OUT_PDF"
