"""The vendor's tp2802.ko, run in an emulator against a pretend TP2830."""
import os,re,sys
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
from vko import *
K=os.environ.get('KO','/ko/tp2802.ko')
MF={0:'720p60',1:'720p50',2:'1080p30',3:'1080p25',4:'720p30',5:'720p25',8:'pal',9:'ntsc',12:'720p30v2',13:'720p25v2',32:'3m18',33:'5m12',34:'4m15',35:'3m20',36:'4m12',37:'6m10',38:'qhd30',39:'qhd25',40:'qhd15',41:'qxga18',42:'qxga30',43:'qxga25',44:'4m30',45:'4m25',46:'5m20',47:'8m15',48:'8m12',49:'1080p15',50:'1080p60',51:'960p30',52:'1080p20',53:'1080p50',54:'720p14',55:'hdr',60:'3m20v2'}
def mk():
    k=KO(K); k.over={}; k.init(0); k.w32('mode',0); k.call('device_init'); return k
def watch(k,n,**o):
    calls=[]
    a=k.sym['tp2802_set_vimode']
    def h(u,ad,sz,x): calls.append((MF.get(k.r(1),k.r(1)),k.r(3),k.r(2)))
    hk=k.u.hook_add(UC_HOOK_CODE,h,begin=a,end=a)
    for i in range(n): k.call('watchdog_proc')
    k.u.hook_del(hk); return calls
# scenario: per channel (reg01, reg03, reg94, lenghth code)
T={'1080t':(0x7c,3,0,0x10),'1080a':(0x78,3,0x10,0x10),'1080c':(0x78,3,0xff,0x10),'720t':(0x7c,5,0,0x7b),'720a':(0x78,5,0x10,0x7b),'pal':(0x78,6,0,0x94),'ntsc':(0x78,6,0,0x93),'none':(0x88,0,0,0)}
def scen(sc,n=10):
    k=mk(); 
    for c,t in enumerate(sc):
        a=T[t]; k.over[(c,1)]=a[0]; k.over[(c,3)]=a[1]; k.over[(c,0x94)]=a[2]; k.over[(c,4)]=a[3]
    r=watch(k,n); k.copied=b''
    def h(u,a,sz,x):
        if k.ext.get(a)=='__copy_to_user': k.copied+=bytes(u.mem_read(k.r(1),k.r(2)))
    k.u.hook_add(UC_HOOK_CODE,h,begin=EXT,end=EXT+0xffff); k.call('tp2802_ioctl',0,0xc3287603,0x1000)
    st=[x.decode('latin1') for x in re.findall(rb'[ -~]{3,}',k.copied)][:8]
    sh={r:v for (p,r),v in sorted(k.regs.items(),key=lambda x:str(x)) if p=='c' and r>=0x40}
    return r,st,sh,k
