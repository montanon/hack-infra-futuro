#!/usr/bin/env bash
# Model-check every TLA+ spec in specs/ with TLC.
#
#   specs/<dir>/<Module>.cfg         must pass
#   specs/<dir>/<Module>_<x>.cfg     must pass too, unless <x> is "buggy"
#   specs/<dir>/<Module>_buggy.cfg   must FAIL with a counterexample (a planted bug the model must catch)
#
# Java: uses `java` on PATH, or set TLA_DOCKER=1 to run TLC in a container (no local Java needed).
# The tla2tools.jar release is pinned and checksum-verified; it is cached in .cache/.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
VERSION="v1.7.4"
SHA256="936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88"
JAR="$ROOT/.cache/tla2tools-$VERSION.jar"
IMAGE="eclipse-temurin:21-jre"

if [ ! -f "$JAR" ]; then
  mkdir -p "$ROOT/.cache"
  curl -fsSL -o "$JAR.part" "https://github.com/tlaplus/tlaplus/releases/download/$VERSION/tla2tools.jar"
  mv "$JAR.part" "$JAR"
fi
actual="$( (command -v sha256sum >/dev/null && sha256sum "$JAR" || shasum -a 256 "$JAR") | cut -d' ' -f1)"
if [ "$actual" != "$SHA256" ]; then
  echo "tla: checksum mismatch for $JAR (got $actual)" >&2
  rm -f "$JAR"
  exit 2
fi

java_cmd() {
  if [ "${TLA_DOCKER:-0}" = 1 ]; then
    docker run --rm -v "$ROOT:$ROOT" -w "$PWD" "$IMAGE" java "$@"
  else
    java "$@"
  fi
}

failures=0
shopt -s nullglob
for cfg in "$ROOT"/specs/*/*.cfg; do
  dir="$(dirname "$cfg")"
  base="$(basename "$cfg" .cfg)"
  module="${base%%_*}"
  rel="${cfg#"$ROOT"/}"
  out="$(cd "$dir" && java_cmd -XX:+UseParallelGC -cp "$JAR" tlc2.TLC -workers auto -deadlock \
         -metadir "$ROOT/.cache/tlc/$base" -config "$base.cfg" "$module.tla" 2>&1)" || true
  if grep -q "No error has been found" <<<"$out"; then passed=1; else passed=0; fi
  if [[ "$base" == *_buggy ]]; then
    if [ "$passed" = 0 ] && grep -qE "is violated|Temporal properties were violated" <<<"$out"; then
      echo "tla: $rel  counterexample found, as expected"
    else
      echo "tla: $rel  FAILED: the planted bug was NOT caught"; failures=$((failures + 1))
      tail -20 <<<"$out"
    fi
  else
    if [ "$passed" = 1 ]; then
      echo "tla: $rel  passed ($(grep -oE '[0-9,]+ distinct states found' <<<"$out" | head -1))"
    else
      echo "tla: $rel  FAILED"; failures=$((failures + 1))
      tail -40 <<<"$out"
    fi
  fi
done

[ "$failures" = 0 ] || { echo "tla: $failures spec config(s) failed"; exit 1; }
