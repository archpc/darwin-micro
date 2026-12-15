#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <sys/select.h>
#include <sys/socket.h>
#ifndef AF_UNIX
#define AF_UNIX 1
#endif
extern int socketpair(int,int,int,int*);
extern int select_ext(int, void *, void *, void *, void *) __asm__("_select$DARWIN_EXTSN");
int main(void){
 int sv[2]; if(socketpair(AF_UNIX,1,0,sv)) return 1;
 fd_set r; FD_ZERO(&r); FD_SET(sv[1],&r); struct timeval tv={0,100000};
 int n=select_ext(sv[1]+1,&r,0,0,&tv); printf("SELX timeout n=%d set=%d\n",n,FD_ISSET(sv[1],&r));
 write(sv[0],"W",1); FD_ZERO(&r); FD_SET(sv[1],&r); tv.tv_sec=1; tv.tv_usec=0;
 n=select_ext(sv[1]+1,&r,0,0,&tv); printf("SELX read n=%d set=%d errno=%d\n",n,FD_ISSET(sv[1],&r),errno);
 printf("SELX %s\n",(n==1&&FD_ISSET(sv[1],&r))?"PASS":"FAIL"); return n==1?0:1;
}
