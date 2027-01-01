#!/usr/bin/env python3
"""pack.py VENDOR.fw -- turns the build into what the vendor's U-Boot loads.

  out/kernel.uImage     zImage + the vendor's device tree   (NAND 0x100000)
  out/rootfs.uImage     squashfs as a ramdisk               (NAND 0x2000000)
  out/usb-openipc.fw    both, for U-Boot's USB update
  out/usb-restore.fw    the vendor's own kernel and rootfs, from VENDOR.fw

U-Boot flashes a file called recovery.fw by itself at power-on, so the two are
named otherwise on purpose. Neither has an entry for U-Boot, nor for the
settings, oem and data partitions; check() refuses one that does.
"""
import os, struct, subprocess, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
STOCK = open(sys.argv[1], "rb").read()
OUT = os.path.join(HERE, "out")
BS = 0x20000
KERNEL, ROOTFS = 0x100000, 0x2000000
# flash base: first table slot, blocks U-Boot's bootcmd reads back
SLOTS = {KERNEL: (0x4A0, 32), ROOTFS: (0x1800, 128)}


def uimage(body, name, typ, addr):
    def head(hcrc):
        return struct.pack(">7I4B32s", 0x27051956, hcrc, 0, len(body), addr, addr, zlib.crc32(body),
                           5, 2, typ, 0, name.encode())
    return head(zlib.crc32(head(0))) + body


def uimage_ok(d, typ):
    h = struct.unpack(">7I4B32s", d[:64])
    return (h[0] == 0x27051956 and h[3] <= len(d) - 64 and h[7:11] == (5, 2, typ, 0) and
            zlib.crc32(d[:4] + b"\0\0\0\0" + d[8:64]) == h[1] and zlib.crc32(d[64:64 + h[3]]) == h[6])


T = []
for i in range(256):
    for _ in range(8):
        i = i >> 1 ^ (0xEDB88320 if i & 1 else 0)
    T.append(i)


def crc(c, buf):
    """U-Boot's check: a CRC-32 with a ninth shift a byte."""
    for b in buf:
        c = T[(c ^ b) & 255] ^ c >> 8
        c = c >> 1 ^ (0xEDB88320 if c & 1 else 0)
    return c


SEED = crc(0, STOCK[:0x400])


def usb(parts):
    table, data = bytearray(0x5000), bytearray()
    for base, img in parts.items():
        slot, most = SLOTS[base]
        n = -(-len(img) // BS)
        if n > most:
            sys.exit("%#x: %d blocks, room for %d" % (base, n, most))
        img += b"\xff" * (n * BS - len(img))
        for i in range(n):
            blk = img[i * BS:(i + 1) * BS]
            struct.pack_into("<5I", table, slot - 0x400 + 20 * i, 0x5400 + len(data), base, i * BS, BS, crc(SEED, blk))
            data += blk
    return STOCK[:0x400] + bytes(table) + bytes(data)


def check(d, parts):
    got = {}
    for o in range(0x400, 0x5400 - 19, 20):
        src, base, dst, size, c = e = struct.unpack("<5I", d[o:o + 20])
        if any(e):
            assert base in SLOTS and dst == len(got.get(base, b"")) and size == BS and src + size <= len(d), e
            assert dst + size <= SLOTS[base][1] * BS and crc(SEED, d[src:src + size]) == c, e
            got[base] = got.get(base, b"") + d[src:src + size]
    assert set(got) == set(parts) and all(got[b].startswith(parts[b]) for b in parts)


def vendor(base):
    """The image the vendor's file puts at `base`."""
    img = b""
    for o in range(0x400, 0x5400 - 19, 20):
        src, b, dst, size, c = struct.unpack("<5I", STOCK[o:o + 20])
        if size and b == base:
            assert dst == len(img) and src + size <= len(STOCK) and crc(SEED, STOCK[src:src + size]) == c
            img += STOCK[src:src + size]
    return img[:64 + struct.unpack(">I", img[12:16])[0]] if img else img


def main():
    if SEED != 0x27F71E63:
        sys.exit("%s: not the update file this was written for (README.md)" % sys.argv[1])
    vk, old = vendor(KERNEL), vendor(ROOTFS)
    if not (uimage_ok(vk, 2) and uimage_ok(old, 3)):
        sys.exit("%s: no kernel and rootfs where this recorder's are" % sys.argv[1])
    dtb = vk[-9836:]
    assert struct.unpack(">2I", dtb[:8]) == (0xD00DFEED, 9836)
    path = os.path.join(OUT, "vendor.dtb")
    open(path, "wb").write(dtb)
    subprocess.check_call(["fdtput", "-t", "s", path, "/soc/rtc@120b0000", "status", "okay"])
    dtb = open(path, "rb").read()
    kernel = uimage(open(os.path.join(OUT, "zImage"), "rb").read() + dtb, "Linux-3.18.20-icatch", 2, 0x80008000)
    rootfs = uimage(open(os.path.join(OUT, "rootfs.squashfs"), "rb").read(), "initrd in squashfs", 3, 0)
    assert uimage_ok(kernel, 2) and uimage_ok(rootfs, 3)
    for name, parts in (("usb-openipc.fw", {KERNEL: kernel, ROOTFS: rootfs}), ("usb-restore.fw", {KERNEL: vk, ROOTFS: old})):
        d = usb(parts)
        check(d, parts)
        open(os.path.join(OUT, name), "wb").write(d)
        print("%-16s %9d bytes, blocks: %s" % (name, len(d), {hex(b): -(-len(i) // BS) for b, i in parts.items()}))
    for name, d in (("kernel.uImage", kernel), ("rootfs.uImage", rootfs)):
        open(os.path.join(OUT, name), "wb").write(d)
        print("%-16s %9d bytes" % (name, len(d)))


main()
