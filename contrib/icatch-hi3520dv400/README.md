# iCatch Hi3520DV400 DVR (4 x BNC + IP, SPI NAND)

OpenIPC for one retail recorder: OpenIPC's 3.18.20 kernel, root filesystem and
[vigil](https://github.com/OpenIPC/vigil), started by the **vendor's own U-Boot
with its own boot command**. U-Boot is neither replaced nor reconfigured.

This is a personal port, not an OpenIPC release. It was made for a single board:

| | |
|---|---|
| SoC | HiSilicon Hi3520DV400, 512 MB |
| Flash | SPI NAND, GigaDevice 5F1GQ4UBYIG, 128 MB |
| Analog inputs | Techpoint TP2830, 4 x BNC |
| Hardware string (`/zconf/mcu`) | `Hi3520DV400-4TVI-101C-HB-1PORT` |
| U-Boot | 2010.06, `hisilicon #` prompt |

**Another recorder with the same SoC and flash is not the same board.** The
flash layout, pins and device tree here are this one's. Writing it elsewhere can
leave a recorder that does not start. Have a [serial console](#serial-console)
before you flash, and try the image from RAM first. No warranty.

## Build

You need Docker and the vendor's update file for this recorder. It is not
included here, and must not be shared: the vendor's device tree is taken from it.
The one this was written for is `rapa_xvi_kta_hb-iCatchII-2.0b1_20221117`
(SHA-256 `58dc760775b07d543b9a6fca92137ff2d96e566afc92cd66a8b2ba7ef4f9a0be`);
another is refused if its format or layout differs.

```sh
./build.sh /path/to/vendor-update-file
```

Results are in `out/`:

| File | Use |
|---|---|
| `kernel.uImage`, `rootfs.uImage` | to try from RAM |
| `usb-openipc.fw` | to flash from a USB stick |
| `usb-restore.fw` | the vendor's kernel and root filesystem, to go back (**not tested**) |

They contain parts of the vendor's file and HiSilicon's SDK: for your own
recorder, not for publishing.

## Serial console

![The UART on connector J45: black GND, white RX, grey TX](uart.jpg)

Connector **J45**, beside the coin cell. With the board turned as in the photo,
from left to right:

| Pin | Board | Wire in the photo | USB serial adapter |
|---|---|---|---|
| 1 | GND | black | GND |
| 2 | RX | white | TX |
| 3 | TX | grey | RX |
| 4 | not used | none | leave open |

Use a **3.3 V** adapter, 115200 8N1, no flow control. Connect only these three
wires, never the adapter's power pin. If nothing appears, check that RX and TX
are crossed as above. On macOS or Linux:

```sh
screen /dev/<your adapter> 115200
```

## Try it from RAM

Nothing is flashed; a power cycle brings the vendor's firmware back. Settings are
kept in `/zlog/openipc` on the data partition.

Unplug the hard disk. Copy `kernel.uImage` and `rootfs.uImage` to a FAT32 stick
with an MBR, **without any file called `recovery.fw`**, press a key at power-on
(there is one second) and enter:

```
usb start
fatload usb 0 81000000 kernel.uImage
fatload usb 0 82000000 rootfs.uImage
bootm 81000000 82000000
```

## Flash

U-Boot flashes a file called `recovery.fw` on a USB stick at power-on, without
asking. Copy `usb-openipc.fw` to the stick under that name, power on, do not
interrupt it, then delete the file from the stick or it is flashed again.

The file has no blocks for U-Boot, the settings, oem or data partitions.

Then, on the serial console, log in as `root` (no password) and set one with
`passwd`: the web interface needs it.

- SSH takes keys only, and the image has none: put yours in
  `/etc/dropbear/authorized_keys` from the serial console.
- No DHCP: the address is `192.168.1.10`.
- No picture on HDMI: set the output to a fixed mode in Display settings. At the
  first start the monitor may not be read in time, and 1280x720 is used.
- Recording needs a disk formatted, and set to Record, in Storage > Disk Manager.

## Go back to the vendor's firmware

**Not tested on the recorder**: only the file's contents are checked when it is
built. Have the serial console connected.

1. Copy `usb-restore.fw` to the FAT32 stick as `recovery.fw`.
2. Power on with the stick in, and do not interrupt it.
3. Delete `recovery.fw` from the stick.

If a flashed system does not start, U-Boot still does: stop it at power-on and
load a system from the stick as in [Try it from RAM](#try-it-from-ram).
Expect the vendor's firmware to ask to format a disk that was used here.

## What differs from OpenIPC's hi3520dv400 image

| OpenIPC | Here |
|---|---|
| memory split and boot arguments from U-Boot | fixed in the kernel: this U-Boot passes `mem=125m`, which the scripts do not read |
| `init` may format the data partition | its own `init`; no flash is ever erased |
| `fw_setenv`, `sysupgrade`, `firstboot` write flash | replaced; every partition but the data one is read-only in the kernel |
| generic pins | the board's own (`S04board`); without them there is no Ethernet |
| no RTC | the battery-backed clock is used |
| SSH without a password | keys only |

`patches/` has the changes to other projects:

- `vigil-skip-bad-chunk.patch`: one bad sector no longer stops every camera's recording.
- `vigil-console.patch`: the web Console showed noise and an old picture: the SDK's
  library passes `mmap` a 32-bit offset, musl reads 64, and the picture was
  written to a wrong physical address.
- `vigil-child-fds.patch`: programs vigil starts no longer keep its files and
  camera connections. After a change of the NTP server, cameras refused the next
  vigil with RTSP 453.
- `vigil-tp2830.patch`: the TP2830, and the capture pins of this board.
- `opensdk-gpioi2c.patch`: the bit-banged I2C bus the TP2830 is on.

## State

Seen on the recorder: boot from flash, HDMI, mouse, network, SATA, four H.265
cameras (2560x1440 and 3200x1800) recorded to ext4 and played back in the browser,
and the web Console, at 3 to 4 pictures a second (its JPEGs are made in software).

Not seen:

- **a picture from an analog camera.** The TP2830 is found and four inputs
  capture at 25 fps with nothing connected. Its registers match the vendor's
  driver for 13 uniform sets of cameras (`tp2830/cmp.py`).
- main streams decoded for HDMI, a run of several days, a full disk, going back
  with `usb-restore.fw`.

Analog inputs are off by default. All four take the same size (`720p`, `1080p`
or `960h` for CVBS), and the first generation of 720P cameras is not supported.
In `/etc/vigil.yaml`, then `/etc/init.d/S95vigil restart`:

```yaml
mode:
  analog: 4
  analog_format: "1080p"
  ip: 4
  ip_format: "1080p"
cameras:
  - {protocol: capture, channel: 0, name: BNC1}   # channels 0 to 3
```

## tp2830/

How the driver's register tables were made: the vendor's `tp2802.ko` (marked
GPL, not included) runs in a CPU emulator and what it writes is recorded.

```sh
pip install unicorn pyelftools
KO=/path/to/tp2802.ko python3 tp2830/gen2830.py      # writes /out/afe_tp2830_seq.c
```

## Licences

The scripts are under this repository's licence. The patches are
under the licences of the projects they change (vigil: GPL-3.0-or-later).
