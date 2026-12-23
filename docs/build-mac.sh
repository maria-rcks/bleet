#!/bin/bash
# The Mac's binary, in two halves.
#   on Linux:  docs/build-mac.sh emit DIR       writes DIR, LLVM IR for Apple silicon (needs Blood)
#   on a Mac:  docs/build-mac.sh link DIR OUT   compiles and links it (needs Xcode's clang)
# It opens Homebrew's OpenSSL 3 when it runs: brew install openssl@3
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
case "${1:-}" in
emit)
  out=$(realpath -m "$2")
  cd "$here"
  blood build bleet.main --target macos-arm64 --emit ir -o "$out"
  ;;
link)
  dir=$(cd "$2" && pwd)
  w=$(mktemp -d)
  trap 'rm -rf "$w"' EXIT
  cflags=$(sed -n 's/^cflags: //p' "$dir/MANIFEST.txt")
  ls "$dir"/*.ll | xargs -P "$(sysctl -n hw.ncpu)" -I{} sh -c 'clang -c '"$cflags"' "$1" -o "$2/$(basename "$1").o"' _ {} "$w"
  clang -O2 -Wl,-dead_strip "$w"/*.o -o "$3"
  ;;
*)
  sed -n 2,5p "$0"
  exit 2
  ;;
esac
