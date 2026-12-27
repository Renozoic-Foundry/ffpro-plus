#!/bin/sh
# Build the ffpro-plus runtime library for the Spike 2 board (32-bit ARM, hard float).
#   sh runtime/build.sh            -> payload/ffpro-plus.so and payload/manifest.json
# Needs arm-linux-gnueabihf-gcc (Debian/Ubuntu: apt install gcc-arm-linux-gnueabihf; Windows: inside WSL).
# The library links no C library at all (see runtime/sys.c), so the card's old glibc does not matter.
# The build is reproducible for one compiler version: no build id, no dates, source paths made relative.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$(dirname "$here")
out="$root/payload"
CC=${CC:-arm-linux-gnueabihf-gcc}
mkdir -p "$out"
cd "$here"
$CC -O2 -marm -march=armv7-a -mfpu=vfpv3-d16 -mfloat-abi=hard \
    -fPIC -shared -nostdlib -ffreestanding -fno-builtin -fno-stack-protector -fno-asynchronous-unwind-tables \
    -fno-unwind-tables -fvisibility=hidden -fno-ident -ffile-prefix-map="$here"=. \
    -Wall -Wextra -Werror -Wno-unused-parameter \
    -Wl,--build-id=none -Wl,-z,noexecstack -Wl,-soname,ffpro-plus.so -Wl,--hash-style=both \
    -o "$out/ffpro-plus.so.tmp" main.c games.c parts.c coils.c insider.c menu.c hook.c sys.c -lgcc
arm-linux-gnueabihf-strip --strip-unneeded -R .comment "$out/ffpro-plus.so.tmp" 2>/dev/null || true
mv "$out/ffpro-plus.so.tmp" "$out/ffpro-plus.so"
sha=$(sha256sum "$out/ffpro-plus.so" | cut -d' ' -f1)
ver=$($CC --version | head -1)
printf '{\n  "library": "ffpro-plus.so",\n  "sha256": "%s",\n  "compiler": "%s"\n}\n' "$sha" "$ver" > "$out/manifest.json"
echo "built $out/ffpro-plus.so  sha256 $sha  ($ver)"
