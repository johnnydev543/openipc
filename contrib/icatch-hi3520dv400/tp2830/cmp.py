"""Our driver's registers against the vendor's, for the same cameras."""
import subprocess
from tp2802 import *
T['1080a30']=(0x78,2,0x10,0x10)
# 0x03 bit 3: a 720P of the second generation. Without it the module sets
# the input up otherwise and its port to both edges (0x50, 0x52 = 0): not done.
for n,s,a in (('t',0x7c,0),('a',0x78,0x10),('c',0x78,0xff)): T['720'+n]=(s,13,a,0x7b); T['720'+n+'30']=(s,12,a,0x67)
ign={0x2f,0x1f,0x1e,0x26,0xa7}        # the watchdog's own later touches
bad=0
for cls,sc in [('720P',['720'+n+f]*4) for n in 'tac' for f in ('','30')]+list((('1080P',['1080t']*4),('1080P',['1080a']*4),('1080P',['1080c']*4),('1080P',['1080a30']*4),('960H',['pal']*4),('960H',['ntsc']*4),('960H',['pal','none','none','none']),('1080P',['1080a','1080a','1080a','none']))):
    r,st,sh,k=scen(sc)
    args=['/out/cmpbin',cls]+[hex(x) for t in sc for x in T[t]]
    o=subprocess.run(args,capture_output=True,text=True); print(o.stderr.strip() or o.stdout[:200])
    diff=[]
    for l in o.stdout.split('\n'):
        p=l.split()
        if len(p)!=3: continue
        reg=int(p[1],16); mine=int(p[2],16)
        if p[0]!='s' and sc[int(p[0])]=='none': continue
        v=k.regs.get(('c' if p[0]=='s' else int(p[0]),reg),0)
        if v!=mine and reg not in ign: diff.append((p[0],p[1],'vendor %02x mine %02x'%(v,mine)))
    print('   ',st[:4],'same registers' if not diff else diff[:14]); bad+=bool(diff)
print('DIFFERENT' if bad else 'ALL THE SAME')
