#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <fcntl.h>
#include <sys/socket.h>
#ifndef AF_UNIX
#define AF_UNIX 1
#endif
extern int socketpair(int,int,int,int*);
int main(void){
 int sv[2]; if(socketpair(AF_UNIX,1,0,sv)) return 1;
 int fd=open("/dev/console",O_RDWR); printf("RCONS open fd=%d errno=%d\n",fd,errno);
 if(fd<0) return 1;
 char c='X'; struct iovec iov={&c,1}; char cbuf[CMSG_SPACE(sizeof(int))]; memset(cbuf,0,sizeof(cbuf));
 struct msghdr mh; memset(&mh,0,sizeof(mh)); mh.msg_iov=&iov; mh.msg_iovlen=1; mh.msg_control=cbuf; mh.msg_controllen=sizeof(cbuf);
 struct cmsghdr *cm=CMSG_FIRSTHDR(&mh); cm->cmsg_level=SOL_SOCKET; cm->cmsg_type=SCM_RIGHTS; cm->cmsg_len=CMSG_LEN(sizeof(int)); memcpy(CMSG_DATA(cm),&fd,sizeof(int));
 errno=0; ssize_t w=sendmsg(sv[0],&mh,0); printf("RCONS sendmsg w=%zd errno=%d\n",w,errno);
 char rc; char rbuf[CMSG_SPACE(sizeof(int))]; memset(rbuf,0,sizeof(rbuf)); struct iovec riov={&rc,1};
 struct msghdr rmh; memset(&rmh,0,sizeof(rmh)); rmh.msg_iov=&riov; rmh.msg_iovlen=1; rmh.msg_control=rbuf; rmh.msg_controllen=sizeof(rbuf);
 errno=0; ssize_t r=recvmsg(sv[1],&rmh,0); int rfd=-1; struct cmsghdr *rcm=CMSG_FIRSTHDR(&rmh);
 if(rcm && rcm->cmsg_type==SCM_RIGHTS) memcpy(&rfd,CMSG_DATA(rcm),sizeof(int));
 printf("RCONS recvmsg r=%zd rfd=%d errno=%d\n",r,rfd,errno);
 printf("RCONS %s\n",(w==1&&r==1&&rfd>=0)?"PASS":"FAIL"); return 0;
}
