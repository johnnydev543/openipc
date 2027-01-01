"""Writes vigil's afe_tp2830_seq.c from what the vendor's tp2802.ko writes."""
from tp2802 import *
IDS={0x40,0xfe,0xff,0xfd}
def run(mode,vnd,ch,flip):
    k=mk()
    for n in('ofmt','ovnd'):
        for i in range(32): k.w32(n,0xff,4*i)
    o=k.rd
    if flip: k.rd=lambda reg: o(reg) if reg in IDS else o(reg)^0xff
    k.log=[]; k.call('tp2802_set_vimode',0x88,mode,ch,vnd); return k.log
def init(flip):
    # the module's load (the clock generator and its reset), then the mode
    k=KO(K); k.over={}
    o=k.rd
    if flip: k.rd=lambda reg: o(reg) if reg in IDS else o(reg)^0xff
    k.init(0); l=k.log; k.w32('mode',0); k.log=[]; k.call('device_init'); return l+k.log
def ops(f):
    a,b=f(0),f(1); assert [x[:3] for x in a]==[x[:3] for x in b],'control flow depends on the registers'
    out=[]; page=None; rd={}
    for x,y in zip(a,b):
        if x[0]=='s': out.append(('sleep',x[3])); continue
        if x[2]==0x40:
            if x[0]=='w': page=x[3]
            continue
        if x[0]=='r': rd[(page,x[2])]=(x[3],y[3]); continue
        mask=0xff&~(x[3]^y[3])
        if mask!=0xff:
            # the other bits must be the ones read, unchanged
            r=rd[(page,x[2])]; assert (x[3]&~mask)==(r[0]&~mask)&0xff and (y[3]&~mask)==(r[1]&~mask)&0xff,(x,y,r)
        if mask==0:
            # a pulse: the value read before the last write, put back, which
            # is that write's bits off again
            prev=out[-1] if out[-1][0]=='w' else out[-2]
            assert prev[2]==x[2] and prev[4]==prev[3]; out.append(('w',page,x[2],prev[3],0)); continue
        out.append(('w',page,x[2],mask,x[3]&mask))
    return out
def c(name,comment,l):
    s='/* %s */\nconst afe_seq_t %s[] = {\n'%(comment,name)
    for o in l:
        s+='    AFE_SEQ_SLEEP(%d),\n'%o[1] if o[0]=='sleep' else '    { %s, 0x%02X, 0x%02X, 0x%02X, 0x%02X },\n'%('AFE_SEQ_W' if o[3]==255 else 'AFE_SEQ_RMW',o[1],o[2],o[3],o[4])
    return s+'};\nconst unsigned %s_len = sizeof %s / sizeof %s[0];\n\n'%(name,name,name)
PER_CH={0xf5,0x46,0x47,0x49}
def chan(mode,vnd):
    L=[ops(lambda f:run(mode,vnd,ch,f)) for ch in range(4)]
    base=[]
    for i,o in enumerate(L[0]):
        for ch in range(1,4):
            p=L[ch][i]
            if o[0]=='sleep': assert p==o; continue
            assert p[1]==ch and p[2]==o[2],(o,p)
            if o[2] in PER_CH: assert p[3]==(o[3]<<ch) and p[4]==(o[4]<<ch),(o,p)
            else: assert p[3:]==o[3:],(o,p)
        # the wide-slot flags: the driver writes them with the ports
        if o[0]!='sleep' and o[2] in (0x46,0x47,0x49): continue
        base.append(o)
    return base
F=[('tvi_1080p25',3,0),('tvi_1080p30',2,0),('ahd_1080p25',3,1),('ahd_1080p30',2,1),('cvi_1080p25',3,2),('cvi_1080p30',2,2),
   ('tvi_720p25',13,0),('tvi_720p30',12,0),('ahd_720p25',13,1),('ahd_720p30',12,1),('cvi_720p25',13,2),('cvi_720p30',12,2),
   ('cvbs_pal_960h',8,0),('cvbs_ntsc_960h',9,0)]
out='''/* SPDX-License-Identifier: GPL-3.0-or-later */
/* afe_tp2830_seq.c - GENERATED (tp2830/gen2830.py); do not edit.
 *
 * TP2830 set-ups as facts (page, register, bits written, value, order):
 * what a recorder's own tp2802.ko (iCatch Hi3520DV400, 2022-11-17, a
 * Techpoint "TP28xx" module, license=GPL) writes to a chip with the ID
 * 0x3000, recorded by running the module's functions in a CPU emulator:
 * device_init() with its default output mode, and tp2802_set_vimode() per
 * format. A register's bits that kept the value read are left out of the
 * mask. The formats are written for channel 0: the page is the channel's,
 * 0xF5's bit 1 << channel. The page register is 0x40. */
#include "afe_nvp.h"

'''
out+=c('tp2830_seq_init','init_module() and device_init(), output mode 2 (two inputs a port, 148.5 MHz, both edges)',ops(init))
for n,m,v in F: out+=c('tp2830_seq_'+n,'tp2802_set_vimode(%s, %d)'%(MF[m],v),chan(m,v))
open('/out/afe_tp2830_seq.c','w').write(out); print(len(out.split('\n')),'lines'); print(chan(3,1)[:14])
