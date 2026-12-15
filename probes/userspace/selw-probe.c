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
 fd_set w; FD_ZERO(&w); FD_SET(sv[0],&w); struct timeval tv={1,0};
 int n=select_ext(sv[0]+1,0,&w,0,&tv); printf("SELW write n=%d set=%d errno=%d\n",n,FD_ISSET(sv[0],&w),errno);
 printf("SELW %s\n",(n==1&&FD_ISSET(sv[0],&w))?"PASS":"FAIL"); return 0;
}
