#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <stdint.h>
#include <sys/socket.h>
#include <sys/wait.h>
#ifndef AF_UNIX
#define AF_UNIX 1
#endif
extern int socketpair(int,int,int,int*);
extern int forkpty(int*,char*,void*,void*);
int main(void) {
    int sv[2]; if (socketpair(AF_UNIX,1,0,sv)) { printf("IPC socketpair fail\n"); return 1; }
    char msg[]="SENDMSG_OK"; struct iovec iov={msg,sizeof(msg)}; struct msghdr mh; memset(&mh,0,sizeof(mh)); mh.msg_iov=&iov; mh.msg_iovlen=1;
    long w=sendmsg(sv[0],&mh,0);
    char buf[32]={0}; struct iovec riov={buf,sizeof(buf)}; struct msghdr rmh; memset(&rmh,0,sizeof(rmh)); rmh.msg_iov=&riov; rmh.msg_iovlen=1;
    long r=recvmsg(sv[1],&rmh,0);
    printf("IPC sendmsg w=%ld recvmsg r=%ld data=%s errno=%d\n",w,r,buf,errno);
    int master=-1; char name[128]={0};
    int pid=forkpty(&master,name,0,0);
    printf("FORKPTY pid=%d master=%d name=%s errno=%d\n",pid,master,name,errno);
    if (pid==0) { char out[]="FORKPTY_CHILD\n"; write(1,out,sizeof(out)); _exit(0); }
    if (pid>0) { char pb[128]={0}; ssize_t n=read(master,pb,sizeof(pb)-1); int st=0; waitpid(pid,&st,0); printf("FORKPTY read=%zd data=%s status=%d\n",n,pb,st); if (strstr(pb,"FORKPTY_CHILD")) { printf("IPC PASS\n"); return 0; } }
    printf("IPC FAIL\n"); return 1;
}
