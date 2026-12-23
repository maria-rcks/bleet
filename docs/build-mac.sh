#!/bin/bash
# The program for a Mac with Apple silicon, with OpenSSL inside, so the Mac needs nothing installed.
#   on Linux:  docs/build-mac.sh DIR            leaves DIR/bleet, ready to run on macOS 15 or newer
#   on a Mac:  docs/build-mac.sh link DIR OUT   links the same parts again with Apple's own linker
# On Linux it needs Blood, clang, lld, perl and make. It fetches Zig, for the Mac's headers, and
# OpenSSL's source, and checks both. Nothing is installed.
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
zig=0.17.1 zig_sum=3581863e3cbcfd0fce0efc682ce7e9e93da96668a977791d356a26d2a7e9b17a
ssl=3.5.10 ssl_sum=809c73022dfbda5dc7c6c6908cb838d59cbbace61c02f4e6b5cbf0b3c456ca03

# Every function that src/mutual.blood asks for by name, and nothing else of OpenSSL.
names() { sed -n '/^priv const NAMES/,/^]/p; /^priv const MORE/p' "$here/src/mutual.blood" | grep -o 'c"[A-Za-z0-9_]*"' | tr -d '"' | cut -c2-; }
flags() { for n in $(names); do printf -- '-Wl,-u,_%s -Wl,-exported_symbol,_%s ' "$n" "$n"; done; }

if [ "${1:-}" = link ]; then
  clang -O2 -Wl,-dead_strip $(flags) "$2"/parts/*.o "$2/libssl.a" "$2/libcrypto.a" -o "$3"
  exit
fi
[ $# = 1 ] || { sed -n 2,6p "$0"; exit 2; }
out=$(realpath -m "$1")
mkdir -p "$out/parts" "$out/zig" "$out/openssl"

fetch() { [ -f "$out/$1" ] || curl -fsSL -o "$out/$1" "$2"; echo "$3  $out/$1" | sha256sum -c --quiet; }
fetch zig.tar.xz "https://ziglang.org/download/$zig/zig-x86_64-linux-$zig.tar.xz" $zig_sum
fetch openssl.tar.gz "https://github.com/openssl/openssl/releases/download/openssl-$ssl/openssl-$ssl.tar.gz" $ssl_sum
[ -x "$out/zig/zig" ] || tar -C "$out/zig" --strip-components=1 -xJf "$out/zig.tar.xz"
printf '#!/bin/sh\nexec "%s/zig/zig" cc -target aarch64-macos.15.0 "$@"\n' "$out" > "$out/cc"
chmod +x "$out/cc"

if [ ! -f "$out/libssl.a" ]; then
  tar -C "$out/openssl" --strip-components=1 -xzf "$out/openssl.tar.gz"
  (
    cd "$out/openssl"
    # Only what TLS 1.3 with Ed25519 keys needs.
    CC="$out/cc" AR="$out/zig/zig ar" RANLIB="$out/zig/zig ranlib" ./Configure darwin64-arm64 no-shared \
      no-{tests,apps,docs,module,legacy,engine,dso,async,quic,comp,ssl3,tls1,tls1_1,tls1_2,dtls,srp,ocsp,cms,ts,cmp,ct,srtp} \
      no-{gost,idea,seed,camellia,aria,bf,cast,des,rc2,rc4,md4,mdc2,rmd160,whirlpool,sm2,sm3,sm4,dsa,dh,ec2m,siphash,siv,scrypt,argon2} \
      no-{ml-dsa,slh-dsa,ml-kem,ui-console,deprecated,autoload-config} \
      --prefix=/nowhere --openssldir=/nowhere -Os -DOPENSSL_NO_APPLE_CRYPTO_RANDOM
    make -j"$(nproc)" build_libs
  ) > "$out/openssl.log" 2>&1 || { tail -5 "$out/openssl.log"; exit 1; }
  cp "$out/openssl/libssl.a" "$out/openssl/libcrypto.a" "$out/"
fi

rm -rf "$out/ir" "$out/parts" && mkdir "$out/parts"
(cd "$here" && blood build bleet.main --target macos-arm64 --emit ir -o "$out/ir")
cflags=$(sed -n 's/^cflags: //p' "$out/ir/MANIFEST.txt")
ls "$out"/ir/*.ll | xargs -P "$(nproc)" -I{} sh -c 'clang --target=arm64-apple-macos15 -c '"$cflags"' "$1" -o "$2/$(basename "$1" .ll).o"' _ {} "$out/parts"
# An older lld stops at the name of a processor it does not know.
sed "s/arm64e\.x1/arm64e/g" "$out/zig/lib/libc/darwin/libSystem.tbd" > "$out/libSystem.tbd"
clang --target=arm64-apple-macos15 -fuse-ld=lld -nostdlib -Wl,-dead_strip $(flags) \
  "$out"/parts/*.o "$out/libssl.a" "$out/libcrypto.a" "$out/libSystem.tbd" -o "$out/bleet"
ls -l "$out/bleet"
