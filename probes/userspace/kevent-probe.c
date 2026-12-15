#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <stdint.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/event.h>
#ifndef AF_UNIX
#define AF_UNIX 1
#endif
static long raw(long n,long a,long b,long c,long d){register long x0 __asm__("x0")=a,x1 __asm__("x1")=b,x2 __asm__("x2")=c,x3 __asm__("x3")=d,x16 __asm__("x16")=n;__asm__ volatile("svc #0x80":"+r"(x0):"r"(x16),"r"(x1),"r"(x2),"r"(x3):"memory");return x0;}
int main(void){
 const char *path="/tmp/kev.sock"; unlink(path);
 int lfd=(int)raw(97,1,1,0,0); struct sockaddr_un a; memset(&a,0,sizeof(a)); a.sun_family=AF_UNIX; strcpy(a.sun_path,path); a.sun_len=(uint8_t)(sizeof(a.sun_len)+sizeof(a.sun_family)+strlen(path)+1);
 long br=raw(104,lfd,(long)&a,sizeof(a),0), lr=raw(106,lfd,1,0,0); printf("KEV listen br=%ld lr=%ld lfd=%d\n",br,lr,lfd);
 int kq=kqueue(); struct kevent ev; EV_SET(&ev,lfd,EVFILT_READ,EV_ADD,0,0,0); int kr=kevent(kq,&ev,1,0,0,0); printf("KEV add=%d\n",kr);
 int cfd=(int)raw(97,1,1,0,0); long cr=raw(98,cfd,(long)&a,sizeof(a),0); printf("KEV connect=%ld cfd=%d\n",cr,cfd);
 struct kevent out; struct timespec ts={1,0}; int r=kevent(kq,0,0,&out,1,&ts); printf("KEV wait r=%d ident=%llu filter=%d flags=0x%x\n",r,(unsigned long long)out.ident,out.filter,out.flags);
 int afd=(int)raw(30,lfd,0,0,0); printf("KEV accept afd=%d\n",afd);
 printf("KEV %s\n",(r==1 && afd>=0)?"PASS":"FAIL"); return 0;
}
