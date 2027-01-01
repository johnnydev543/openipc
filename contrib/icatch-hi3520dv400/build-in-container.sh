set -euo pipefail
# Runs in the container build.sh starts: /p this directory, /src the firmware
# tree around it, /b the build volume, /vendor.fw the vendor's update file.
VIGIL=79c9adf27a59be4f21e36e379059a1ce3f7c2f0b    # the commit patches/vigil-*.patch are for
export HOME=/b/home; mkdir -p $HOME /p/out /b/fw; cd /b/fw
# A copy: the edits below to shared files are for this board only.
rsync -a --delete --exclude /.git --exclude /output --exclude /contrib/icatch-hi3520dv400/out /src/ ./
e=br-ext-chip-hisilicon
k=$e/board/hi3521dv100/icatch.config
python3 - $e/board/hi3521dv100/hi3520dv400.generic.config /p/kernel.fragment $k <<'PY'
import re,sys
base,frag,out=sys.argv[1:]
key=lambda l:(re.match(r'(?:# )?(CONFIG_\w+)',l) or [None,None])[1]
new=[l for l in open(frag) if (l.startswith('CONFIG_') or l.endswith('is not set\n'))]
names={key(l) for l in new}
open(out,'w').writelines([l for l in open(base) if key(l) not in names]+new)
PY
sed -e 's/hi3520dv400\.generic\.config/icatch.config/' -e '/POST_IMAGE_SCRIPT/d' $e/configs/hi3520dv400_lite_defconfig > $e/configs/icatch_lite_defconfig
rm -rf general/icatch-overlay; cp -a /p/overlay general/icatch-overlay
echo "icatch $(cat /p/overlay/init /p/overlay/etc/init.d/S03data /p/kernel.fragment /p/overlay/etc/openipc.env | md5sum | cut -c1-8) $(date -u +%Y%m%d%H%M)" > general/icatch-overlay/etc/icatch-build
echo 'BR2_ROOTFS_OVERLAY="$(BR2_EXTERNAL)/overlay $(BR2_EXTERNAL)/icatch-overlay"' >> $e/configs/icatch_lite_defconfig
sed -i '/^BR2_ROOTFS_OVERLAY=/d' general/openipc.fragment
sed -i "s/^VIGIL_VERSION = .*/VIGIL_VERSION = $VIGIL/" general/package/vigil/vigil.mk
mkdir -p general/package/all-patches/vigil general/package/all-patches/hisilicon-opensdk
cp /p/patches/vigil-*.patch general/package/all-patches/vigil/
cp /p/patches/opensdk-*.patch general/package/all-patches/hisilicon-opensdk/
# Keys only: the image's root has no password, and OpenIPC lets such a login in.
sed -i 's/-R -B -k/-R -s -k/' general/overlay/etc/init.d/S50dropbear
# So its first-login gate has nothing to guard.
sed -i 's#/usr/sbin/openipc-claim$#/bin/sh#' general/overlay/etc/passwd
grep -q '^root:.*:/bin/sh$' general/overlay/etc/passwd
grep -q -- '-R -s -k' general/overlay/etc/init.d/S50dropbear
# Buildroot does not notice a changed kernel configuration by itself.
sum=$(md5sum < $k)
if [ -d output/build ] && [ "$(cat output/kernel.sum 2>/dev/null)" != "$sum" ]; then
  rm -rf output/build/linux-* output/build/hisilicon-opensdk-*
fi
mkdir -p output; echo "$sum" > output/kernel.sum
# Built but not installed by OpenIPC.
sed -i '/^# icatch-sys-config/,$d' general/scripts/rootfs_script.sh
cat >> general/scripts/rootfs_script.sh <<'SH'
# icatch-sys-config
for m in sys_config gpioi2c; do
	install -m 644 ${BUILD_DIR}/hisilicon-opensdk-*/kernel/open_$m.ko ${TARGET_DIR}/lib/modules/3.18.20/hisilicon/
done
SH
# Nor a changed patch.
sum=$(cat /p/patches/* | md5sum)
if [ -d output/build ] && [ "$(cat output/patches.sum 2>/dev/null)" != "$sum" ]; then rm -rf output/build/vigil-* output/build/hisilicon-opensdk-*; fi
echo "$sum" > output/patches.sum
make BOARD=icatch_lite build > /b/build.log 2>&1 || { tail -60 /b/build.log; exit 1; }
ls -la output/images
t=output/target
grep -q 'passed over from now on' $t/usr/bin/vigild
grep -q '^root:.*:/bin/sh$' $t/etc/passwd
test -s $t/lib/modules/3.18.20/hisilicon/open_sys_config.ko
test -s $t/lib/modules/3.18.20/hisilicon/open_gpioi2c.ko
grep -q TP2830 $t/usr/bin/vigild
# OpenIPC's post-build script takes the comments out of scripts.
code() { sed -e '1!{/^[[:space:]]*#/d}' "$1"; }
for f in init etc/init.d/S03data etc/init.d/S04board usr/sbin/fw_setenv usr/sbin/fw_printenv usr/sbin/sysupgrade usr/sbin/firstboot; do
  diff <(code /p/overlay/$f) <(code $t/$f)
done
cp output/images/rootfs.squashfs /p/out/
cp output/build/linux-*/arch/arm/boot/zImage /p/out/zImage
cp output/build/linux-*/.config /p/out/kernel.config
python3 /p/pack.py /vendor.fw
