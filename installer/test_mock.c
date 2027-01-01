/* Exercise the compiled PE entry point with mocked Windows APIs on Linux x86-64.
   This checks installer logic, not the actual Windows loader or user interface. */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <errno.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/mman.h>
#include <assert.h>
typedef uint16_t W;typedef uint32_t U;typedef void* H;
#define MS __attribute__((ms_abi))
static const char *root,*src,*mode;
static W cmd[512];
static void narrow(char*d,const W*s){while(*s){*d++=(*s=='\\')?'/':(*s<128?(char)*s:'?');s++;}*d=0;}
static U wide(W*d,const char*s){U n=strlen(s);for(U i=0;i<=n;i++)d[i]=(unsigned char)s[i];return n;}
static U MS env(const W*k,W*d,U n){(void)k;return strlen(root)>=n?strlen(root)+1:wide(d,root);}
static U MS attr(const W*p){char b[2048];narrow(b,p);struct stat st;if(lstat(b,&st))return 0xffffffff;return S_ISLNK(st.st_mode)?1024:(S_ISDIR(st.st_mode)?16:128);}
static int MS mkdir_(const W*p,H a){(void)a;char b[2048];narrow(b,p);return !mkdir(b,0700);}
static H MS create(const W*p,U a,U b,H c,U d,U e,H f){(void)a;(void)b;(void)c;(void)d;(void)e;(void)f;char path[2048];narrow(path,p);int fd=open(path,O_WRONLY|O_CREAT|O_EXCL,0600);return (H)(intptr_t)fd;}
static int MS write_(H h,const void*p,U n,U*written,H o){(void)o;ssize_t a=write((int)(intptr_t)h,p,n);*written=a<0?0:a;return a>=0;}
static int MS close_(H h){return h==(H)123||!close((int)(intptr_t)h);}
static int MS move_(const W*a,const W*b){char x[2048],y[2048];narrow(x,a);narrow(y,b);if(!strcmp(mode,"rollback")&&strstr(x,"stage-"))return 0;return access(y,F_OK)&&!rename(x,y);}
static int MS del(const W*p){char b[2048];narrow(b,p);return !unlink(b);}
static int MS rm(const W*p){char b[2048];narrow(b,p);return !rmdir(b);}
static void MS time_(W*p){W t[]={2027,1,5,1,12,30,1,0};memcpy(p,t,sizeof(t));}
static U MS mod(H h,W*p,U n){(void)h;return strlen(src)>=n?n:wide(p,src);}
static int MS copy_(const W*a,const W*b,int fail){(void)fail;char x[2048],y[2048],buf[4096];narrow(x,a);narrow(y,b);FILE *f=fopen(x,"rb"),*g=fopen(y,"wb");if(!f||!g)return 0;size_t n;while((n=fread(buf,1,sizeof(buf),f)))assert(fwrite(buf,1,n,g)==n);fclose(f);fclose(g);return 1;}
static W* MS cmd_(void){return cmd;}
static W MS lang(void){return 0x409;}
static void MS exit_(U n){exit(n);}
static H MS snap(U a,U b){(void)a;(void)b;return (H)123;}
static int MS first(H h,void*p){(void)h;assert(*(U*)p==568);wide((W*)((char*)p+44),!strcmp(mode,"running")?"Fusion360.exe":"other.exe");return 1;}
static int MS next(H h,void*p){(void)h;(void)p;return 0;}
static U MS pid(void){return 1234;}
static int MS msg(H h,const W*p,const W*t,U flags){(void)h;(void)t;char b[4096];narrow(b,p);puts(b);return flags==0x24?(!strcmp(mode,"cancel")?7:6):1;}
static int MS regcreate(H h,const W*p,U a,W*b,U c,U d,H e,H*k,U*f){(void)h;(void)p;(void)a;(void)b;(void)c;(void)d;(void)e;*k=(H)123;*f=1;return 0;}
static int MS regset(H h,const W*n,U a,U type,const void*v,U sz){(void)h;(void)n;(void)a;(void)type;(void)v;(void)sz;return 0;}
static int MS regclose(H h){(void)h;return 0;}
static int MS regdelete(H h,const W*n){(void)h;(void)n;return 0;}
static U u32(const unsigned char*p){U v;memcpy(&v,p,4);return v;}
static uint16_t u16(const unsigned char*p){uint16_t v;memcpy(&v,p,2);return v;}
int main(int argc,char**argv){
 assert(argc==4);src=argv[1];root=argv[2];mode=argv[3];wide(cmd,!strcmp(mode,"uninstall")?"setup.exe --uninstall":"setup.exe");
 FILE*f=fopen(src,"rb");assert(f);fseek(f,0,SEEK_END);size_t n=ftell(f);rewind(f);unsigned char*b=malloc(n);assert(fread(b,1,n,f)==n);fclose(f);
 unsigned char*pe=b+u32(b+60),*o=pe+24;U imgsize=u32(o+56), entry=u32(o+16),iat=u32(o+112+96);void* image=mmap(NULL,imgsize,PROT_READ|PROT_WRITE|PROT_EXEC,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);assert(image!=MAP_FAILED);
 unsigned char*s=o+u16(pe+20);for(U i=0;i<u16(pe+6);i++,s+=40)memcpy((char*)image+u32(s+12),b+u32(s+20),u32(s+16));
 void*apis[]={env,attr,mkdir_,create,write_,close_,move_,del,rm,time_,mod,copy_,cmd_,lang,exit_,snap,first,next,pid,NULL,msg,NULL,regcreate,regset,regclose,regdelete,NULL};memcpy((char*)image+iat,apis,sizeof(apis));
 ((void(MS*)(void))((char*)image+entry))();return 5;
}
