#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <sys/socket.h>
#include <sys/uio.h>
#ifndef AF_UNIX
#define AF_UNIX 1
#endif
extern int socketpair(int,int,int,int*);
int main(void){
 int sv[2]; if(socketpair(AF_UNIX,1,0,sv)){printf("UIO socketpair fail\n");return 1;}
 char a[]="AA", b[]="BBB"; struct iovec w[2]={{a,2},{b,3}};
 ssize_t n=writev(sv[0],w,2); printf("UIO writev n=%zd errno=%d\n",n,errno);
 char x[2]={0}, y[8]={0}; struct iovec r[2]={{x,2},{y,8}};
 ssize_t m=readv(sv[1],r,2); printf("UIO readv m=%zd first=%c%c rest=%s errno=%d\n",m,x[0],x[1],y,errno);
 int ok=(n==5 && m==5 && x[0]=='A'&&x[1]=='A'&&strncmp(y,"BBB",3)==0);
 printf("UIO %s\n",ok?"PASS":"FAIL"); return ok?0:1;
}
