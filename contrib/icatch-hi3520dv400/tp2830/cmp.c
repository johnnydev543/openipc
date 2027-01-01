#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "afe_plan.h"
/* a TP2830 on a fake bus: pages 0-3 and 4 (all), 8.. others; 0x40 and up shared */
static unsigned char R[256][256], page, over[4][256], has[4][256];
static int rd(void*c,uint8_t a,uint8_t r,uint8_t*v){ if(a!=0x44) return -1;
 if(r==0x40)*v=page; else if(r==0xfe)*v=0x28; else if(r==0xff)*v=0x30; else if(r==0xfd)*v=0;
 else if(page<4&&has[page][r])*v=over[page][r];
 else if(r<0x40||page>=8){ int p=page==4?0:page; *v=R[p][r]; } else *v=R[255][r]; return 0;}
static int wr(void*c,uint8_t a,uint8_t r,uint8_t v){ if(a!=0x44) return -1;
 if(r==0x40)page=v; else if(page==4&&r<0x40) for(int i=0;i<4;i++)R[i][r]=v; else if(r<0x40||page>=8)R[page][r]=v; else R[255][r]=v; return 0;}
static void slp(void*c,unsigned m){}
static const afe_i2c_ops_t ops={rd,wr,NULL,slp};
static void set(int ch,int r,int v){has[ch][r]=1;over[ch][r]=v;}
int main(int ac,char**av){ /* class inputs then per channel r01 r03 r94 r04 */
 afe_bus_t bus={&ops,NULL}; afe_dev_t d[4]; for(int c=0;c<4;c++){ set(c,1,strtol(av[2+4*c],0,16)); set(c,3,strtol(av[3+4*c],0,16)); set(c,0x94,strtol(av[4+4*c],0,16)); set(c,4,strtol(av[5+4*c],0,16)); }
 int n=afe_probe(&bus,d,4); if(n!=1){printf("probe %d\n",n);return 1;}
 int rc=afe_init(&d[0]); afe_fmt_t seen[8]; int ns=afe_plan_seen(d,1,4,seen),r30=0,sig=0; afe_plan_vote(seen,ns,av[1],&r30,&sig);
 afe_plan_t p; int e=afe_plan_ex(d,1,av[1],4,r30,sig,148500,297000,2,&p); if(e){printf("plan: %s\n",afe_strerror(e));return 1;}
 int f=-1; e=afe_plan_apply(d,1,&p,&f);
 fprintf(stderr,"%s %s init %d plan %s mux %d ports %d rate %u dual %d apply %d;",afe_name(d),av[1],rc,afe_fmt_info(p.in)->label,p.mux,p.nport,p.rate_khz,p.dual_edge,e);
 for(int k=0;k<4;k++) for(int c=0;c<4;c++){afe_status_t st={0}; afe_detect(d,c,&st);}   /* the signal follower */
 for(int c=0;c<4;c++){afe_status_t st={0}; afe_detect(d,c,&st); fprintf(stderr," [%s%s]",st.novideo?"no video":afe_fmt_info(st.fmt)->label,st.locked?" locked":"");} fprintf(stderr,"\n");
 for(int c=0;c<4;c++) for(int r=0;r<0x40;r++) printf("%d %02x %02x\n",c,r,R[c][r]);
 for(int r=0x41;r<0xfd;r++) printf("s %02x %02x\n",r,R[255][r]);
}
