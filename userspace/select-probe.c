#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <stdint.h>
#include <sys/select.h>
#include <sys/socket.h>
#include <sys/un.h>
#ifndef AF_UNIX
#define AF_UNIX 1
#endif
static long raw(long n,long a,long b,long c,long d){register long x0 __asm__("x0")=a,x1 __asm__("x1")=b,x2 __asm__("x2")=c,x3 __asm__("x3")=d,x16 __asm__("x16")=n;__asm__ volatile("svc #0x80":"+r"(x0):"r"(x16),"r"(x1),"r"(x2),"r"(x3):"memory");return x0;}
int main(void){
 const char *path="/tmp/selsock"; unlink(path);
 int lfd=(int)raw(97,1,1,0,0); struct sockaddr_un a; memset(&a,0,sizeof(a)); a.sun_family=AF_UNIX; strcpy(a.sun_path,path); a.sun_len=(uint8_t)(sizeof(a.sun_len)+sizeof(a.sun_family)+strlen(path)+1);
 long br=raw(104,lfd,(long)&a,sizeof(a),0), lr=raw(106,lfd,1,0,0); printf("SEL2 listen br=%ld lr=%ld lfd=%d\n",br,lr,lfd);
 int cfd=(int)raw(97,1,1,0,0); long cr=raw(98,cfd,(long)&a,sizeof(a),0); printf("SEL2 connect=%ld cfd=%d\n",cr,cfd);
 fd_set r; FD_ZERO(&r); FD_SET(lfd,&r); struct timeval tv={1,0};
 int n=select(lfd+1,&r,0,0,&tv); printf("SEL2 wait n=%d set=%d errno=%d\n",n,FD_ISSET(lfd,&r),errno);
 int afd=(int)raw(30,lfd,0,0,0); printf("SEL2 accept afd=%d\n",afd);
 printf("SEL2 %s\n",(n==1&&FD_ISSET(lfd,&r)&&afd>=0)?"PASS":"FAIL"); return 0;
}
