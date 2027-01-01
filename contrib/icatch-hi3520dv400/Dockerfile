# Build host for OpenIPC's Buildroot (arm64 or x86_64).
FROM ubuntu:24.04
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
  build-essential gcc g++ make automake autotools-dev bc bison flex cpio curl wget file fzf git ca-certificates gettext gawk \
  libncurses-dev libssl-dev libtool lzop ninja-build python3 python3-dev rsync unzip xz-utils device-tree-compiler \
  u-boot-tools squashfs-tools perl patch qemu-system-arm && rm -rf /var/lib/apt/lists/*
