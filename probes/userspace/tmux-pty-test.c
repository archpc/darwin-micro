#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <sys/wait.h>
#include <sys/select.h>
extern int forkpty(int*,char*,void*,void*);
static int rd(int fd,char*b,int n){fd_set r;FD_ZERO(&r);FD_SET(fd,&r);struct timeval tv={2,0};if(select(fd+1,&r,0,0,&tv)<=0)return 0;return (int)read(fd,b,n);}
int main(void){
 int m=-1; char name[128]={0}; pid_t p=forkpty(&m,name,0,0);
 if(p==0){ setenv("TERM","xterm-256color",1); setenv("LC_ALL","C.UTF-8",1); setenv("TERMINFO","/usr/share/terminfo",1); setenv("PATH","/bin:/usr/bin:/usr/libexec:/opt/homebrew/bin",1); execl("/opt/homebrew/bin/tmux-src","tmux-src","new-session","-s","t","/bin/sh -c 'echo PTY_OK; sleep 30'",NULL); _exit(127); }
 printf("TPTY pty=%s pid=%d\n",name,p);
 char b[2048]; int total=0, ok=0;
 for(int i=0;i<6;i++){ int n=rd(m,b,sizeof(b)-1); if(n<=0) break; b[n]=0; printf("TPTY out[%d]=%s\n",n,b); if(strstr(b,"PTY_OK")) ok=1; if(ok) break; }
 if(ok){ char det=2; write(m,&det,1); det='d'; write(m,&det,1); }
 int st=0; for(int i=0;i<20;i++){ pid_t w=waitpid(p,&st,WNOHANG); if(w==p) break; usleep(100000);} 
 printf("TPTY ok=%d status=%d\n",ok,st);
 return ok?0:1;
}
