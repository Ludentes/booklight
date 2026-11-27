#!/usr/bin/env bash
# Vendor one engine commit into a content project:  dev/vendor.sh <engine sha> <book dir>
# Replaces <book>/engine/ with `git archive <sha> bookengine site`, then writes VERSION (the full sha) and SHA256SUMS
# (every vendored file, sorted, paths relative to engine/). Refuses: a dirty engine repo, an unknown sha, and an
# existing engine/ that no longer matches its SHA256SUMS (edited by hand: the edit belongs in the engine repo).
# __pycache__ (left by importing the vendored package) is not a hand edit.
set -euo pipefail
SHA="${1:?engine sha}"; BOOK="${2:?book dir}"
ENGINE="$(cd "$(dirname "$0")/.." && pwd)"
die() { echo "vendor.sh: $*" >&2; exit 1; }
[[ -z "$(git -C "$ENGINE" status --porcelain)" ]] || die "engine repo has uncommitted changes"
FULL="$(git -C "$ENGINE" rev-parse --verify --quiet "$SHA^{commit}")" || die "unknown engine commit $SHA"
[[ -d "$BOOK" ]] || die "no book dir $BOOK"
V="$(cd "$BOOK" && pwd)/engine"
if [[ -d "$V" ]]; then
  [[ -f "$V/SHA256SUMS" ]] || die "book/engine was edited by hand (no SHA256SUMS)"
  listed="$(cut -d' ' -f3- "$V/SHA256SUMS" | sort)"
  present="$(cd "$V" && find . -name __pycache__ -prune -o -type f ! -name VERSION ! -name SHA256SUMS -printf '%P\n' | sort)"
  [[ "$listed" == "$present" ]] && (cd "$V" && sha256sum --quiet --strict -c SHA256SUMS >/dev/null 2>&1) \
    || die "book/engine was edited by hand: its files differ from SHA256SUMS"
fi
# stage beside engine/ and swap only when complete: a failed archive or extraction leaves the old copy untouched
NEW="$(mktemp -d "$(dirname "$V")/.engine-new.XXXXXX")"; OLD="$(dirname "$V")/.engine-old.$$"
trap 'rm -rf "$NEW"' EXIT
git -C "$ENGINE" archive "$FULL" bookengine site > "$NEW/.archive.tar" 2>/dev/null \
  || die "engine commit $FULL has no bookengine/ and site/ to vendor"
tar -x -C "$NEW" -f "$NEW/.archive.tar"; rm "$NEW/.archive.tar"
echo "$FULL" > "$NEW/VERSION"
(cd "$NEW" && find . -type f ! -name VERSION ! -name SHA256SUMS -printf '%P\n' | LC_ALL=C sort | xargs -d '\n' sha256sum > SHA256SUMS)
chmod 755 "$NEW"
if [[ -d "$V" ]]; then mv "$V" "$OLD"; fi
mv "$NEW" "$V"; rm -rf "$OLD"
echo "vendored $(wc -l < "$V/SHA256SUMS") files at $FULL into $V"
