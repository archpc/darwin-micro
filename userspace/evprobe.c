#include <stdio.h>
#include <event2/event.h>
int main(void){
 const char **m=event_get_supported_methods();
 printf("EVPROBE methods:");
 for(int i=0;m&&m[i];i++) printf(" %s",m[i]);
 printf("\n");
 struct event_base *b=event_base_new();
 printf("EVPROBE base=%p method=%s\n",(void*)b,b?event_base_get_method(b):"(null)");
 if(b) event_base_free(b);
 return 0;
}
