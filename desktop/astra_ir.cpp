// EyeMouse — Átila Haber. Read only the native Orbbec IR stream.
#include <OpenNI.h>
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <unistd.h>
#include <algorithm>
#include <limits>
using namespace openni;

static bool u32(FILE* f, uint32_t n) {
    unsigned char b[4]={(unsigned char)n,(unsigned char)(n>>8),(unsigned char)(n>>16),(unsigned char)(n>>24)};
    return fwrite(b,1,4,f)==4;
}
static int fail(const char* message) {
    fprintf(stderr,"EyeMouse IR: %s: %s\n",message,OpenNI::getExtendedError());return 1;
}
static int capture(FILE* out,int wantedW,int wantedH) {
    Array<DeviceInfo> list;
    OpenNI::enumerateDevices(&list);
    const char* uri=nullptr;
    for(int i=0;i<list.getSize();++i) {
        if(list[i].getUsbVendorId()==0x2bc5 && list[i].getUsbProductId()==0x0403) {
            if(uri)return fail("Mais de uma Astra Pro IR conectada");
            uri=list[i].getUri();
        }
    }
    if(!uri)return fail("Astra Pro IR 2bc5:0403 não enumerada; confira SDK/udev");
    Device device;
    if(device.open(uri)!=STATUS_OK)return fail("Abrir Astra Pro");
    VideoStream ir;
    if(ir.create(device,SENSOR_IR)!=STATUS_OK)return fail("Criar SENSOR_IR");
    const auto& modes=ir.getSensorInfo().getSupportedVideoModes();
    int best=-1;long bestScore=std::numeric_limits<long>::max();
    for(int i=0;i<modes.getSize();++i) {
        const auto& m=modes[i];
        if(m.getPixelFormat()!=PIXEL_FORMAT_GRAY16 && m.getPixelFormat()!=PIXEL_FORMAT_GRAY8)continue;
        if(m.getResolutionX()<=0||m.getResolutionY()<=0||m.getResolutionX()>2048||m.getResolutionY()>2048)continue;
        long score=std::abs(m.getResolutionX()-wantedW)+std::abs(m.getResolutionY()-wantedH)
                   +10*std::abs(m.getFps()-30)+(m.getPixelFormat()==PIXEL_FORMAT_GRAY16?0:1000);
        if(score<bestScore){best=i;bestScore=score;}
    }
    if(best<0)return fail("Nenhum modo IR GRAY16/GRAY8");
    if(ir.setVideoMode(modes[best])!=STATUS_OK)return fail("Configurar modo IR");
    ir.setMirroringEnabled(false);
    if(ir.start()!=STATUS_OK)return fail("Iniciar IR");
    int rc=0;
    // Request-driven protocol: one fresh SDK read per request, no queued frames in pipe.
    while(getchar()=='F') {
        int changed=0;VideoStream* streams[]={&ir};
        if(OpenNI::waitForAnyStream(streams,1,&changed,1500)!=STATUS_OK){rc=fail("Timeout IR");break;}
        VideoFrameRef frame;
        if(ir.readFrame(&frame)!=STATUS_OK||!frame.isValid()){rc=fail("Quadro IR inválido");break;}
        int w=frame.getWidth(),h=frame.getHeight(),stride=frame.getStrideInBytes();
        int bytes=frame.getVideoMode().getPixelFormat()==PIXEL_FORMAT_GRAY16?2:
                  frame.getVideoMode().getPixelFormat()==PIXEL_FORMAT_GRAY8?1:0;
        if(w<=0||h<=0||w>2048||h>2048||!bytes||stride<w*bytes||
           (int64_t)stride*(h-1)+w*bytes>frame.getDataSize()){rc=fail("Formato IR inválido");break;}
        if(fwrite("EIR1",1,4,out)!=4||!u32(out,w)||!u32(out,h)||!u32(out,bytes))break;
        const auto* data=static_cast<const unsigned char*>(frame.getData());
        bool ok=true;
        for(int y=0;y<h;++y)if(fwrite(data+(size_t)y*stride,1,w*bytes,out)!=(size_t)w*bytes){ok=false;break;}
        if(!ok||fflush(out)!=0)break;
    }
    ir.stop();ir.destroy();device.close();return rc;
}
int main(int argc,char** argv) {
    // Keep SDK logs away from the binary pipe.
    FILE* out=fdopen(dup(STDOUT_FILENO),"wb");
    if(!out||dup2(STDERR_FILENO,STDOUT_FILENO)<0)return 1;
    if(argc!=3)return 2;
    int w=atoi(argv[1]),h=atoi(argv[2]);
    if(w<1||h<1||w>2048||h>2048)return 2;
    if(OpenNI::initialize()!=STATUS_OK)return fail("Inicializar OpenNI2");
    int rc=capture(out,w,h);
    OpenNI::shutdown();fclose(out);return rc;
}
