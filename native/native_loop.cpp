// Temporary process-local adapter for the stock CaptureCmd synchronous API.
// No firmware modification, secure capture, callback bypass, or policy changes.
#include <dlfcn.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <time.h>
#include <errno.h>
#include <signal.h>
#include <string.h>
#include <media/NdkMediaCodec.h>
#include <media/NdkMediaFormat.h>
#include <arm_neon.h>
#include <fcntl.h>
#include <stdarg.h>
#include <sys/mman.h>
#include <sys/ioctl.h>
#include <linux/dma-buf.h>
static int source_dma_fd=-1;
static bool source_mapped=false;
static const char* heap_path(const char* p){if(getenv("SHARP_CACHED") && !strcmp(p,"/dev/dma_heap/mtk_dip_capture_uncached")){fprintf(stderr,"SharpLoop using cached DIP GPU heap\n");return "/dev/dma_heap/mtk_dip_gpu";}return p;}
extern "C" int open(const char*p,int flags,...){int mode=0;if(flags&O_CREAT){va_list a;va_start(a,flags);mode=va_arg(a,int);va_end(a);}auto real=(int(*)(const char*,int,...))dlsym(RTLD_NEXT,"open");return real(heap_path(p),flags,mode);}
extern "C" int __open_2(const char*p,int flags){auto real=(int(*)(const char*,int))dlsym(RTLD_NEXT,"__open_2");return real(heap_path(p),flags);}
extern "C" void* mmap(void*addr,size_t len,int prot,int flags,int fd,off_t off){auto real=(void*(*)(void*,size_t,int,int,int,off_t))dlsym(RTLD_NEXT,"mmap");void*r=real(addr,len,prot,flags,fd,off);if(getenv("SHARP_CACHED")&&!source_mapped&&getenv("SHARP_WIDTH")){size_t pixels=atoi(getenv("SHARP_WIDTH"))*atoi(getenv("SHARP_HEIGHT"));size_t needed=getenv("SHARP_CAPTURE_RGB")?pixels*4:pixels*3/2;if(len>=needed&&len<needed+65536&&r!=MAP_FAILED){source_dma_fd=fd;source_mapped=true;fprintf(stderr,"SharpLoop source map fd=%d len=%u address=%p\n",fd,unsigned(len),r);}}return r;}
static void sync_source(bool end){if(getenv("SHARP_CACHED") && source_dma_fd>=0){dma_buf_sync sync{};sync.flags=DMA_BUF_SYNC_READ|(end?DMA_BUF_SYNC_END:DMA_BUF_SYNC_START);if(ioctl(source_dma_fd,DMA_BUF_IOCTL_SYNC,&sync))fprintf(stderr,"SharpLoop sync failed errno=%d\n",errno);}}
static void copy_neon(void* d,const void* s,size_t n){ auto dst=(uint8_t*)d;auto src=(const uint8_t*)s;while(n>=64){uint8x16_t a=vld1q_u8(src),b=vld1q_u8(src+16),c=vld1q_u8(src+32),e=vld1q_u8(src+48);vst1q_u8(dst,a);vst1q_u8(dst+16,b);vst1q_u8(dst+32,c);vst1q_u8(dst+48,e);dst+=64;src+=64;n-=64;}if(n)memcpy(dst,src,n);}
struct Status { void* p; ~Status() {} };
// Keep a separate ordinary interface reference alive for exit-time cleanup.
// The two-pointer shared_ptr return uses the same nontrivial ARM C++ ABI as
// the stock NDK client; its control block is retained until process exit.
struct SharedInterface {void* p;void* control;~SharedInterface(){}};
static SharedInterface cleanup_interface{};
static int owned_capture_id=-1;
static volatile sig_atomic_t stopping=0;
static void request_stop(int){stopping=1;}
using CloseFn=Status(*)(void*,int,int*);
static CloseFn real_close;
static void close_owned_capture(){
    if(owned_capture_id<0||!cleanup_interface.p||!real_close)return;
    auto okay=(bool(*)(void*))dlsym(RTLD_DEFAULT,"AStatus_isOk");
    auto del=(void(*)(void*))dlsym(RTLD_DEFAULT,"AStatus_delete");
    int id=owned_capture_id,result=-1;
    Status s=real_close(cleanup_interface.p,id,&result);
    bool ok=okay(s.p);del(s.p);
    fprintf(stderr,"SharpLoop close owned id=%x status=%d result=%d\n",id,ok,result);
    if(ok&&!result)owned_capture_id=-1;
}
extern "C" Status open_capture(void*,int*) asm("_ZN4aidl6vendor8mediatek8hardware7capture9BpCapture4openEPNS3_17CaptureOpenReturnE");
extern "C" Status open_capture(void* obj,int* result){
    auto real=(Status(*)(void*,int*))dlsym(RTLD_NEXT,"_ZN4aidl6vendor8mediatek8hardware7capture9BpCapture4openEPNS3_17CaptureOpenReturnE");
    Status s=real(obj,result);
    fprintf(stderr,"SharpLoop open return=%x,%x\n",result[0],result[1]);
    // Only track a successful ID returned to this process by this backend.
    int id=-1;
    if(result[0]==0&&(result[1]&0xffffff00)==0x73000000)id=result[1];
    if(result[1]==0&&(result[0]&0xffffff00)==0x73000000)id=result[0];
    if(id>=0){
        auto service=(void*(*)(const char*))dlsym(RTLD_DEFAULT,"AServiceManager_checkService");
        auto from=(SharedInterface(*)(const void*))dlsym(RTLD_DEFAULT,"_ZN4aidl6vendor8mediatek8hardware7capture8ICapture10fromBinderERKN3ndk10SpAIBinderE");
        real_close=(CloseFn)dlsym(RTLD_NEXT,"_ZN4aidl6vendor8mediatek8hardware7capture9BpCapture5closeEiPNS3_13CaptureReturnE");
        if(service&&from&&real_close){
            void* binder=service("vendor.mediatek.hardware.capture.ICapture/default");
            if(binder)cleanup_interface=from(&binder);
            if(cleanup_interface.p){owned_capture_id=id;atexit(close_owned_capture);}
        }
        signal(SIGTERM,request_stop);signal(SIGINT,request_stop);signal(SIGPIPE,SIG_IGN);
    }
    return s;
}
extern "C" Status close_capture(void*,int,int*) asm("_ZN4aidl6vendor8mediatek8hardware7capture9BpCapture5closeEiPNS3_13CaptureReturnE");
extern "C" Status close_capture(void* obj,int id,int* result){
    if(!real_close)real_close=(CloseFn)dlsym(RTLD_NEXT,"_ZN4aidl6vendor8mediatek8hardware7capture9BpCapture5closeEiPNS3_13CaptureReturnE");
    Status s=real_close(obj,id,result);
    auto okay=(bool(*)(void*))dlsym(RTLD_DEFAULT,"AStatus_isOk");
    bool ok=okay(s.p);
    fprintf(stderr,"SharpLoop stock close id=%x status=%d result=%d\n",id,ok,*result);
    if(ok&&!*result&&id==owned_capture_id)owned_capture_id=-1;
    return s;
}
using CaptureFn=Status(*)(void*,int,int*);
static CaptureFn original;
using SetFn=Status(*)(void*,int,const void*,int*);
static SetFn original_set;
static const void* saved_info;
extern "C" Status set_info(void*,int,const void*,int*) asm("_ZN4aidl6vendor8mediatek8hardware7capture9BpCapture14setCaptureInfoEiRKNS3_11CaptureInfoEPNS3_13CaptureReturnE");
extern "C" Status set_info(void* obj,int id,const void* info,int* result){
 if(!original_set)original_set=(SetFn)dlsym(RTLD_NEXT,"_ZN4aidl6vendor8mediatek8hardware7capture9BpCapture14setCaptureInfoEiRKNS3_11CaptureInfoEPNS3_13CaptureReturnE");
 saved_info=info; return original_set(obj,id,info,result);
}
static void* capture_object;
static int capture_id;
static const void* plane_y;
static size_t bytes_y;
static bool streaming;
static double stream_write_seconds=0;
static uint64_t stream_bytes=0;
static double monotonic_seconds(){timespec t;clock_gettime(CLOCK_MONOTONIC,&t);return double(t.tv_sec)+t.tv_nsec*1e-9;}
extern "C" Status capture_once(void*,int,int*) asm("_ZN4aidl6vendor8mediatek8hardware7capture9BpCapture11captureOnceEiPNS3_13CaptureReturnE");
extern "C" Status capture_once(void* obj,int id,int* result){
    if(!original) original=(CaptureFn)dlsym(RTLD_NEXT,"_ZN4aidl6vendor8mediatek8hardware7capture9BpCapture11captureOnceEiPNS3_13CaptureReturnE");
    capture_object=obj;capture_id=id;
    Status s=original(obj,id,result);
    fprintf(stderr,"SharpLoop capture id=%x result=%d status=%p\n",id,*result,s.p);
    return s;
}
static bool fullwrite(int fd,const void* p,size_t n){
    auto writefn=(ssize_t(*)(int,const void*,size_t))dlsym(RTLD_NEXT,"write");
    const char* b=(const char*)p;
    double begin=monotonic_seconds();bool ok=true;
    while(n){ssize_t r=writefn(fd,b,n);if(r<0&&errno==EINTR&&!stopping)continue;if(r<=0){ok=false;break;}b+=r;n-=r;stream_bytes+=r;}
    stream_write_seconds+=monotonic_seconds()-begin;return ok;
}
extern "C" ssize_t __write_chk(int fd,const void* b,size_t n,size_t cap){
    auto real=(ssize_t(*)(int,const void*,size_t,size_t))dlsym(RTLD_NEXT,"__write_chk");
    bool initial_read=!streaming && n>=20000;
    if(initial_read)sync_source(false);
    ssize_t r=real(fd,b,n,cap);
    if(initial_read)sync_source(true);
    if(!capture_object||streaming||n<20000)return r;
    fprintf(stderr,"SharpLoop raw plane=%p bytes=%u fd=%d\n",b,(unsigned)n,fd);
    const bool rgb=getenv("SHARP_CAPTURE_RGB")!=nullptr;
    const int width=getenv("SHARP_WIDTH")?atoi(getenv("SHARP_WIDTH")):0,height=getenv("SHARP_HEIGHT")?atoi(getenv("SHARP_HEIGHT")):0;
    if(width<=0||height<=0)return r;
    if(rgb){
        if(n!=size_t(width)*height*4){fprintf(stderr,"SharpLoop unexpected RGB plane size; refusing loop\n");return r;}
        plane_y=b;bytes_y=n;
    }else{
        if(!plane_y){plane_y=b;bytes_y=n;return r;}
        if(n*2!=bytes_y){fprintf(stderr,"SharpLoop unexpected plane size; refusing loop\n");return r;}
    }
    streaming=true;
    // Return through CaptureCmd's normal close path, releasing its HAL handle.
    // SIGPIPE must become EPIPE so a lost host also reaches that cleanup path.
    signal(SIGTERM,request_stop);signal(SIGINT,request_stop);signal(SIGPIPE,SIG_IGN);
    int frames=getenv("SHARP_FRAMES")?atoi(getenv("SHARP_FRAMES")):1;
    int out=getenv("SHARP_STREAM_FD")?atoi(getenv("SHARP_STREAM_FD")):3;
    auto del=(void(*)(void*))dlsym(RTLD_DEFAULT,"AStatus_delete");
    auto okay=(bool(*)(void*))dlsym(RTLD_DEFAULT,"AStatus_isOk");
    AMediaCodec* codec=nullptr;
    using ConvertRGB=int(*)(const uint8_t*,int,uint8_t*,int,uint8_t*,int,int,int);
    ConvertRGB convert_rgb=nullptr;
    void* yuv_library=nullptr;
    int encoded=0;
    if(getenv("SHARP_CODEC")){
        if(rgb){
            yuv_library=dlopen("libyuv.so",RTLD_NOW|RTLD_LOCAL);
            if(yuv_library)convert_rgb=(ConvertRGB)dlsym(yuv_library,"ARGBToNV12");
            if(!convert_rgb){fprintf(stderr,"SharpLoop RGB conversion unavailable\n");if(yuv_library)dlclose(yuv_library);return r;}
        }
        int w=atoi(getenv("SHARP_WIDTH")),h=atoi(getenv("SHARP_HEIGHT"));
        codec=AMediaCodec_createCodecByName("c2.mtk.avc.encoder");
        if(!codec){fprintf(stderr,"SharpLoop encoder unavailable\n");return r;}
        AMediaFormat* f=AMediaFormat_new();
        AMediaFormat_setString(f,"mime","video/avc");
        AMediaFormat_setInt32(f,"width",w);AMediaFormat_setInt32(f,"height",h);
        int bitrate=getenv("SHARP_BITRATE")?atoi(getenv("SHARP_BITRATE")):8000000;
        if(bitrate<100000||bitrate>50000000)bitrate=8000000;
        AMediaFormat_setInt32(f,"bitrate",bitrate);AMediaFormat_setInt32(f,"frame-rate",getenv("SHARP_FPS")?atoi(getenv("SHARP_FPS")):30);
        AMediaFormat_setInt32(f,"i-frame-interval",1);AMediaFormat_setInt32(f,"color-format",21);
        // The tested composed-screen (point 10) NV12 output is full range.
        // Leave other capture points unspecified until measured separately.
        if(rgb){
            // libyuv ARGBToNV12 emits BT.601 limited-range YUV from BGRA memory.
            AMediaFormat_setInt32(f,"color-range",2);
            AMediaFormat_setInt32(f,"color-standard",4);
            AMediaFormat_setInt32(f,"color-transfer",3);
        }else if(getenv("SHARP_COLOR_RANGE")&&!strcmp(getenv("SHARP_COLOR_RANGE"),"full"))AMediaFormat_setInt32(f,"color-range",1);
        AMediaFormat_setInt32(f,"profile",1);AMediaFormat_setInt32(f,"max-bframes",0);AMediaFormat_setInt32(f,"bitrate-mode",2);AMediaFormat_setInt32(f,"operating-rate",60);AMediaFormat_setInt32(f,"low-latency",1);AMediaFormat_setInt32(f,"priority",0);AMediaFormat_setInt32(f,"latency",0);
        int ret=AMediaCodec_configure(codec,f,nullptr,nullptr,AMEDIACODEC_CONFIGURE_FLAG_ENCODE);
        fprintf(stderr,"SharpLoop configure encoder=%d %s\n",ret,AMediaFormat_toString(f));
        AMediaFormat_delete(f);
        if(ret!=AMEDIA_OK){AMediaCodec_delete(codec);return r;}
        ret=AMediaCodec_start(codec);fprintf(stderr,"SharpLoop start encoder=%d\n",ret);
        if(ret!=AMEDIA_OK){AMediaCodec_delete(codec);return r;}
        f=AMediaCodec_getInputFormat(codec);fprintf(stderr,"SharpLoop input format %s\n",AMediaFormat_toString(f));AMediaFormat_delete(f);
    }
    auto drain=[&](int64_t wait)->bool{
        if(!codec)return true;
        while(true){
            AMediaCodecBufferInfo bi{};ssize_t index=AMediaCodec_dequeueOutputBuffer(codec,&bi,wait);wait=0;
            if(index==AMEDIACODEC_INFO_OUTPUT_FORMAT_CHANGED){AMediaFormat* f=AMediaCodec_getOutputFormat(codec);fprintf(stderr,"SharpLoop output format %s\n",AMediaFormat_toString(f));AMediaFormat_delete(f);continue;}
            if(index<0)return true;
            size_t capacity=0;uint8_t* data=AMediaCodec_getOutputBuffer(codec,index,&capacity);
            bool ok=true;
            if(bi.size>0){if(bi.offset<0 || size_t(bi.offset)+size_t(bi.size)>capacity)ok=false;else ok=fullwrite(out,data+bi.offset,bi.size);if(!(bi.flags&AMEDIACODEC_BUFFER_FLAG_CODEC_CONFIG))encoded++;}
            AMediaCodec_releaseOutputBuffer(codec,index,false);
            if(!ok)return false;
            if(bi.flags&AMEDIACODEC_BUFFER_FLAG_END_OF_STREAM)return false;
        }
    };
    auto now=monotonic_seconds;double captime=0,settime=0,synctime=0,inputtime=0,copytime=0,maptime=0,queuetime=0,draintime=0;
    bool trace_ids=getenv("SHARP_FRAME_IDS")&&getenv("SHARP_WIDTH")&&atoi(getenv("SHARP_WIDTH"))==1920;
    struct timespec start,end;clock_gettime(CLOCK_MONOTONIC,&start);int done=0;
    for(int i=0;i<frames&&!stopping;i++){
        double tick=now(); if(i){int result=-1; if(original_set && saved_info){Status c=original_set(capture_object,capture_id,saved_info,&result);bool ok=okay(c.p);del(c.p);if(!ok||result){fprintf(stderr,"SharpLoop configure failed %d\n",result);break;}} settime+=now()-tick;tick=now();Status s=original(capture_object,capture_id,&result);bool ok=okay(s.p);del(s.p);s.p=nullptr;if(!ok||result){fprintf(stderr,"SharpLoop capture failed %d\n",result);break;}}
        captime+=now()-tick;tick=now();sync_source(false);synctime+=now()-tick;
        if(trace_ids&&bytes_y>=1920*64){
            unsigned id=0;bool valid=true;const uint8_t* y=(const uint8_t*)plane_y;
            for(int bit=0;bit<16;bit++){unsigned value=y[32*1920+bit*40+20];if(value>64&&value<192)valid=false;if(value>=128)id|=1u<<bit;}
            if(valid)fprintf(stderr,"SharpLoop frame_id=%u index=%d\n",id,i);
        }
        if(codec){
            tick=now(); ssize_t index=AMediaCodec_dequeueInputBuffer(codec,1000000);
            if(index<0){fprintf(stderr,"SharpLoop no encoder input %d\n",int(index));break;}
            inputtime+=now()-tick; tick=now();
            size_t capacity=0;uint8_t* data=AMediaCodec_getInputBuffer(codec,index,&capacity);
            maptime+=now()-tick;tick=now();
            size_t input_bytes=rgb?size_t(width)*height*3/2:bytes_y+n;
            if(capacity<input_bytes){fprintf(stderr,"SharpLoop short encoder input capacity=%u\n",unsigned(capacity));break;}
            if(rgb){
                if(convert_rgb((const uint8_t*)plane_y,width*4,data,width,data+size_t(width)*height,width,width,height)){
                    fprintf(stderr,"SharpLoop RGB conversion failed\n");break;
                }
            }else{copy_neon(data,plane_y,bytes_y);copy_neon(data+bytes_y,b,n);}
            copytime+=now()-tick;tick=now();
            int code=AMediaCodec_queueInputBuffer(codec,index,0,input_bytes,int64_t((now()-start.tv_sec-start.tv_nsec*1e-9)*1000000),0);
            queuetime+=now()-tick;tick=now();
            if(code!=AMEDIA_OK||!drain(0)){fprintf(stderr,"SharpLoop queue failed %d\n",code);break;}
        }else if(!fullwrite(out,plane_y,bytes_y)||(!rgb&&!fullwrite(out,b,n)))break;
        sync_source(true);draintime+=now()-tick;done++;
        if(done%120==0)fprintf(stderr,"SharpLoop progress frames=%d configure_ms=%.2f capture_ms=%.2f sync_ms=%.2f copy_ms=%.2f input_ms=%.2f queue_ms=%.2f drain_ms=%.2f write_ms=%.2f\n",done,settime*1000/done,captime*1000/done,synctime*1000/done,copytime*1000/done,inputtime*1000/done,queuetime*1000/done,draintime*1000/done,stream_write_seconds*1000/done);
    }
    if(codec){
        ssize_t index=AMediaCodec_dequeueInputBuffer(codec,1000000);
        if(index>=0)AMediaCodec_queueInputBuffer(codec,index,0,0,int64_t((now()-start.tv_sec-start.tv_nsec*1e-9)*1000000),AMEDIACODEC_BUFFER_FLAG_END_OF_STREAM);
        for(int tries=0;tries<20;tries++)if(!drain(100000))break;
        AMediaCodec_stop(codec);AMediaCodec_delete(codec);fprintf(stderr,"SharpLoop encoded frames=%d\n",encoded);
    }
    if(yuv_library)dlclose(yuv_library);
    clock_gettime(CLOCK_MONOTONIC,&end);
    double elapsed=end.tv_sec-start.tv_sec+(end.tv_nsec-start.tv_nsec)*1e-9;
    fprintf(stderr,"SharpLoop time configure=%.3f capture=%.3f input=%.3f map=%.3f copy=%.3f queue=%.3f drain=%.3f\n",settime,captime,inputtime,maptime,copytime,queuetime,draintime);
    fprintf(stderr,"SharpLoop frames=%d seconds=%.3f fps=%.3f\n",done,elapsed,done/elapsed);
    fprintf(stderr,"SharpLoop output bytes=%llu write_seconds=%.3f sync_seconds=%.3f\n",(unsigned long long)stream_bytes,stream_write_seconds,synctime);
    return r;
}
