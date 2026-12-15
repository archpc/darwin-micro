#include <stdio.h>
#include <string.h>
#include <unistd.h>
#include <errno.h>
#include <stddef.h>
#include <sys/event.h>
#define NEVENT 64
int main(void){
 printf("KQC size=%zu ident_off=%zu filter_off=%zu flags_off=%zu data_off=%zu\n",
   sizeof(struct kevent), offsetof(struct kevent,ident), offsetof(struct kevent,filter),
   offsetof(struct kevent,flags), offsetof(struct kevent,data));
 int kq=kqueue(); printf("KQC kqueue=%d errno=%d\n",kq,errno);
 struct kevent changes[NEVENT]; struct kevent events[NEVENT];
 memset(changes,0,sizeof(changes)); memset(events,0,sizeof(events));
 changes[0].ident=-1; changes[0].filter=EVFILT_READ; changes[0].flags=EV_ADD;
 errno=0;
 int r=kevent(kq,changes,1,events,NEVENT,NULL);
 printf("KQC kevent r=%d errno=%d\n",r,errno);
 printf("KQC ev0 ident=%lld filter=%d flags=0x%x data=%lld\n",
   (long long)events[0].ident, events[0].filter, events[0].flags, (long long)events[0].data);
 printf("KQC check=%d\n", r==1 && (int)events[0].ident==-1 && (events[0].flags&EV_ERROR));
 return 0;
}
