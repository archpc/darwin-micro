#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <event2/event.h>
#include <event2/event_compat.h>
#include <event2/event_struct.h>
extern int socketpair(int,int,int,int*);
static int hit;
static void cb(int fd, short ev, void *arg){ (void)fd;(void)ev;(void)arg; hit=1; printf("EVLOOP cb\n"); }
int main(void){
 setenv("EVENT_NOKQUEUE","1",1); setenv("EVENT_NOPOLL","1",1);
 struct event_base *b=event_init(); unsetenv("EVENT_NOKQUEUE"); unsetenv("EVENT_NOPOLL");
 printf("EVLOOP method=%s\n", b?event_get_method():"null");
 int sv[2]; if(socketpair(1,1,0,sv)) return 1;
 struct event ev; event_set(&ev, sv[0], EV_READ|EV_WRITE, cb, NULL);
 int ar=event_add(&ev,NULL); printf("EVLOOP add=%d\n",ar);
 event_loop(EVLOOP_ONCE);
 printf("EVLOOP hit=%d\n",hit); return hit?0:1;
}
