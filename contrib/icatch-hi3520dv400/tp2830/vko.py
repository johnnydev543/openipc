"""Runs the vendor's tp2802.ko in a CPU emulator with a made-up TP2830 on its bus."""
import struct
from elftools.elf.elffile import ELFFile
from unicorn import *
from unicorn.arm_const import *
BASE=0x10000000; EXT=0x11000000; STK=0x40000000
class KO:
    def __init__(s,path,cid=0x3000,trace=False):
        s.u=Uc(UC_ARCH_ARM,UC_MODE_ARM); s.e=ELFFile(open(path,'rb')); s.addr={}; s.ext={}; s.extn={}; s.sym={}; s.log=[]; s.cid=cid
        a=BASE
        for i,x in enumerate(s.e.iter_sections()):
            if x['sh_flags']&2:
                al=max(x['sh_addralign'],16); a=(a+al-1)&~(al-1); s.addr[i]=a; a+=x['sh_size']+16
        s.u.mem_map(BASE,(a-BASE+0x1ffff)&~0xffff); s.u.mem_map(EXT,0x10000); s.u.mem_map(STK,0x100000)
        for i,b in s.addr.items():
            x=s.e.get_section(i)
            if x['sh_type']!='SHT_NOBITS' and x['sh_size']: s.u.mem_write(b,x.data())
        st=s.e.get_section_by_name('.symtab'); s.symv=[]
        for n,y in enumerate(st.iter_symbols()):
            sh=y['st_shndx']
            if sh=='SHN_UNDEF' and y.name:
                v=EXT+4*len(s.ext); s.ext[v]=y.name; s.extn[y.name]=v
            elif isinstance(sh,int) and sh in s.addr: v=s.addr[sh]+y['st_value']
            else: v=0
            s.symv.append(v)
            if y.name and v: s.sym[y.name]=v
        for x in s.e.iter_sections():
            if x['sh_type']!='SHT_REL' or x['sh_info'] not in s.addr: continue
            for r in x.iter_relocations():
                p=s.addr[x['sh_info']]+r['r_offset']; S=s.symv[r['r_info_sym']]; w=struct.unpack('<I',s.u.mem_read(p,4))[0]; t=r['r_info_type']
                if t==2: w=(w+S)&0xffffffff
                elif t in(28,29,1):
                    o=(w&0xffffff)<<2
                    if o&0x2000000:o-=0x4000000
                    o=(S+o-p); w=(w&0xff000000)|((o>>2)&0xffffff)
                elif t in(43,44):
                    im=((w>>4)&0xf000)|(w&0xfff); v=(im+S)&0xffffffff
                    if t==44: v>>=16
                    v&=0xffff; w=(w&0xfff0f000)|((v&0xf000)<<4)|(v&0xfff)
                elif t in(0,40,42): continue
                else: raise Exception(t)
                s.u.mem_write(p,struct.pack('<I',w))
        s.regs={}; s.page=0; s.u.mem_write(EXT,struct.pack('<I',0xe12fff1e)*0x4000)
        s.u.hook_add(UC_HOOK_CODE,s._ext,begin=EXT,end=EXT+0xffff)
    def r(s,n): return s.u.reg_read(UC_ARM_REG_R0+n)
    def st(s,p):
        b=b''
        while True:
            c=bytes(s.u.mem_read(p,1)); p+=1
            if c==b'\0': return b.decode('latin1')
            b+=c
    def rd(s,reg):
        if reg==0x40: return s.page
        if reg==0xfe: return 0x28
        if reg==0xff: return s.cid>>8
        if reg==0xfd: return s.cid&255
        if (s.page,reg) in s.over: return s.over[(s.page,reg)]
        k=(s.page if reg<0x40 or s.page>=8 else 'c',reg)
        return s.regs.get(k,s.regs.get((4,reg),0))
    over={}
    def wr(s,reg,v):
        if reg==0x40: s.page=v
        else:
            if s.page==4 and reg<0x40:
                for c in range(5): s.regs[(c,reg)]=v
            else: s.regs[(s.page if reg<0x40 or s.page>=8 else 'c',reg)]=v
        s.log.append(('w',s.page if reg!=0x40 else None,reg,v))
    def _ext(s,u,a,sz,ud):
        n=s.ext.get(a); ret=0; r=s.r
        if n=='gpio_i2c_read':
            ret=s.rd(r(1)&255) if (r(0)&255)==0x88 else 0xff
            if (r(0)&255)==0x88: s.log.append(('r',s.page,r(1)&255,ret))
        elif n=='gpio_i2c_write':
            if (r(0)&255)==0x88: s.wr(r(1)&255,r(2)&255)
        elif n=='strstr':
            i=s.st(r(0)).find(s.st(r(1))); ret=r(0)+i if i>=0 else 0
        elif n in('memset',): u.mem_write(r(0),bytes([r(1)&255])*r(2)); ret=r(0)
        elif n=='__memzero': u.mem_write(r(0),b'\0'*r(1)); ret=r(0)
        elif n=='memcpy': u.mem_write(r(0),bytes(u.mem_read(r(1),r(2)))); ret=r(0)
        elif n=='__aeabi_uidiv': ret=r(0)//r(1) if r(1) else 0
        elif n=='__aeabi_uidivmod': q,m=divmod(r(0),r(1)); u.reg_write(UC_ARM_REG_R1,m); ret=q
        elif n=='strcmp': ret=0 if s.st(r(0))==s.st(r(1)) else 1
        elif n=='strncmp': ret=0 if s.st(r(0))[:r(2)]==s.st(r(1))[:r(2)] else 1
        elif n=='strcpy': u.mem_write(r(0),s.st(r(1)).encode('latin1')+b'\0'); ret=r(0)
        elif n=='strcat': u.mem_write(r(0)+len(s.st(r(0))),s.st(r(1)).encode('latin1')+b'\0'); ret=r(0)
        elif n=='strlen': ret=len(s.st(r(0)))
        elif n=='msleep': s.log.append(('s',None,0,r(0)))
        elif n in('proc_create_data','proc_mkdir','kthread_create_on_node'): ret=EXT+0x8000
        elif n=='printk':
            s.pr.append(s.st(r(0)))
        u.reg_write(UC_ARM_REG_R0,ret&0xffffffff)
    pr=[]
    def call(s,f,*a):
        for i,v in enumerate(a[:4]): s.u.reg_write(UC_ARM_REG_R0+i,v&0xffffffff)
        sp=STK+0x80000
        for i,v in enumerate(a[4:]): s.u.mem_write(sp+4*i,struct.pack('<I',v&0xffffffff))
        s.u.reg_write(UC_ARM_REG_SP,sp); s.u.reg_write(UC_ARM_REG_LR,EXT+0xf000)
        s.u.emu_start(s.sym[f] if isinstance(f,str) else f,EXT+0xf000,count=20000000); return s.r(0)
    def w32(s,n,v,o=0): s.u.mem_write(s.sym[n]+o,struct.pack('<I',v&0xffffffff))
    def r32(s,n,o=0): return struct.unpack('<I',s.u.mem_read(s.sym[n]+o,4))[0]
    def init(s,mode=0,hw=b'Hi3520DV400-4TVI-101C-NTSC',cvi=1):
        s.w32('i2c',2); s.w32('mode',mode); s.w32('cvi',cvi); s.u.mem_write(s.sym['hw'],hw+b'\0'); s.log=[]; s.pr=[]
        return s.call('init_module')
def show(log): return ' '.join('p%s'%v if r==0x40 else '%02x=%02x'%(r,v) for k,p,r,v in log if k=='w')
