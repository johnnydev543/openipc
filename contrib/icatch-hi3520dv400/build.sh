#!/bin/sh
# build.sh VENDOR.fw -- builds the firmware into out/. Needs Docker; the
# toolchain is x86_64. VENDOR.fw is the vendor's own update file for this
# recorder (README.md): its device tree is used, and nothing of it is in this
# repository. Nothing here touches the recorder.
set -eu
[ $# -eq 1 ] && [ -f "$1" ] || { echo "usage: $0 VENDOR.fw   (the vendor's update file, see README.md)" >&2; exit 1; }
here=$(cd "$(dirname "$0")" && pwd)
fw=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
vol=${BUILD_VOLUME:-openipc-icatch-hi3520dv400}
mkdir -p "$here/out"
docker build -q --platform linux/amd64 -t openipc-icatch-build "$here"
docker run --rm --platform linux/amd64 -v "$vol":/b -v "$here":/p -v "$here/../..":/src:ro -v "$fw":/vendor.fw:ro \
  -e FORCE_UNSAFE_CONFIGURE=1 openipc-icatch-build \
  sh -c "cp /p/build-in-container.sh /run.sh && exec bash /run.sh"
