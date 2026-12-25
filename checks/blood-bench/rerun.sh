#!/bin/sh
# Rebuild and rerun every benchmark (about a minute). From Git Bash: sh rerun.sh [rounds]
set -e
here="$(cd "$(dirname "$0")" && pwd)"
bash -c 'source "$1/../../tools/win-env.sh" && cd "$1/blood" && blood build -o bb.exe \
  && cd ../c && clang -O3 -march=x86-64-v3 -ffp-contract=off bench.c -o bench.exe' _ "$here"
python "$here/run.py" "${1:-6}"
