#include <aaudio/AAudio.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include <stdint.h>
int main(int argc,char**argv){
 if(argc<4)return 2;
 int device=atoi(argv[1]),channels=atoi(argv[2]),preset=atoi(argv[3]);
 if(device!=3&&device!=4)return 3; // Only known digital reference / loopback devices.
 AAudioStreamBuilder*b=nullptr;AAudioStream*s=nullptr;
 AAudio_createStreamBuilder(&b);
 AAudioStreamBuilder_setDirection(b,AAUDIO_DIRECTION_INPUT);
 AAudioStreamBuilder_setDeviceId(b,device);
 AAudioStreamBuilder_setChannelCount(b,channels);
 AAudioStreamBuilder_setSampleRate(b,device==3?16000:48000);
 AAudioStreamBuilder_setFormat(b,AAUDIO_FORMAT_PCM_I16);
 AAudioStreamBuilder_setSharingMode(b,AAUDIO_SHARING_MODE_SHARED);
 AAudioStreamBuilder_setPerformanceMode(b,AAUDIO_PERFORMANCE_MODE_NONE);
 AAudioStreamBuilder_setInputPreset(b,(aaudio_input_preset_t)preset);
 int r=AAudioStreamBuilder_openStream(b,&s);AAudioStreamBuilder_delete(b);
 fprintf(stderr,"open=%d %s\n",r,AAudio_convertResultToText(r));
 if(r!=AAUDIO_OK)return 4;
 int actual=AAudioStream_getDeviceId(s),count=AAudioStream_getChannelCount(s),rate=AAudioStream_getSampleRate(s);
 fprintf(stderr,"device=%d wanted=%d channels=%d rate=%d preset=%d\n",actual,device,count,rate,int(AAudioStream_getInputPreset(s)));
 if(actual!=device){fprintf(stderr,"Refusing to record: fallback device selected\n");AAudioStream_close(s);return 5;}
 r=AAudioStream_requestStart(s);fprintf(stderr,"start=%d\n",r);
 if(r!=AAUDIO_OK){AAudioStream_close(s);return 6;}
 usleep(50000);
 int routed=AAudioStream_getDeviceId(s);fprintf(stderr,"post-start device=%d\n",routed);
 if(routed!=device){AAudioStream_requestStop(s);AAudioStream_close(s);return 7;}
 int16_t buffer[4800*16];int total=0;int peak=0;int nonzero=0;
 int blocks=getenv("SHARP_AUDIO_BLOCKS")?atoi(getenv("SHARP_AUDIO_BLOCKS")):50;
 if(blocks<1||blocks>36000)blocks=50;
 for(int i=0;i<blocks;i++){
  int n=AAudioStream_read(s,buffer,rate/10,1000000000);
  if(n<0){fprintf(stderr,"read=%d\n",n);break;}
  for(int j=0;j<n*count;j++){int v=abs(int(buffer[j]));if(v>peak)peak=v;if(v)nonzero++;}
  fwrite(buffer,sizeof(int16_t),n*count,stdout);fflush(stdout);total+=n;
 }
 AAudioStream_requestStop(s);AAudioStream_close(s);
 fprintf(stderr,"frames=%d peak=%d nonzero=%d\n",total,peak,nonzero);return 0;
}
