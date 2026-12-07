"""EyeMouse local webcam capture. Átila Haber — developer.
No recording, network transmission or mouse injection in this module.
"""
import math
import statistics
import threading
import time
from pathlib import Path
import sys

def eye_feature(points, ids, frame_width):
    a,b,top,bottom,iris=(points[i] for i in ids)
    dx,dy=b[0]-a[0],b[1]-a[1]
    w=math.hypot(dx,dy)
    if w*frame_width<18:return None
    ux,uy=dx/w,dy/w
    opening=abs((bottom[0]-top[0])*(-uy)+(bottom[1]-top[1])*ux)/w
    if opening<.095:return None
    x,y=iris[0]-(a[0]+b[0])/2,iris[1]-(a[1]+b[1])/2
    p=((x*ux+y*uy)/w,(-x*uy+y*ux)/w)
    if abs(p[0])>=.65 or abs(p[1])>=.5:return None
    return p,w*frame_width

def extract(points,frame_width):
    if len(points)<478 or not all(math.isfinite(v) for p in points for v in p):return None
    left=eye_feature(points,(33,133,159,145,468),frame_width)
    right=eye_feature(points,(362,263,386,374,473),frame_width)
    if left is None or right is None:return None
    a,b=points[33],points[263]
    dx,dy=b[0]-a[0],b[1]-a[1];w=math.hypot(dx,dy)
    if w<.035:return None
    center=((a[0]+b[0])/2,(a[1]+b[1])/2)
    u=(dx/w,dy/w);n=(-u[1],u[0])
    d=(points[1][0]-center[0],points[1][1]-center[1])
    nose=(sum(x*y for x,y in zip(d,u))/w,sum(x*y for x,y in zip(d,n))/w)
    pose=(center,w,math.atan2(dy,dx),nose)
    gaze=tuple((left[0][i]+right[0][i])/2 for i in range(2))
    return gaze,pose,min(left[1],right[1])

def compatible(a,b,strict=False):
    scale=.06 if strict else .16
    return (math.dist(a[0],b[0])<=a[1]*scale and
            abs(math.log(b[1]/a[1]))<=(.07 if strict else .16) and
            abs(math.atan2(math.sin(b[2]-a[2]),math.cos(b[2]-a[2])))<=(.07 if strict else .15) and
            math.dist(a[3],b[3])<=(.05 if strict else .10))

def compensated_compatible(a,b):
    """Bounded 2D similarity tolerance. Gaze features are already eye-local
    and invariant to translation, uniform scale and in-plane rotation.
    Nose geometry still gates out-of-plane changes; this is not 3D correction.
    """
    return (math.dist(a[0],b[0])<=a[1]*.45 and
            abs(math.log(b[1]/a[1]))<=.28 and
            abs(math.atan2(math.sin(b[2]-a[2]),math.cos(b[2]-a[2])))<=.25 and
            math.dist(a[3],b[3])<=.10)

def framing_quality(points,sample,w,h):
    if sample is None:return False,"Olhos não detectados com segurança"
    gaze,pose,eye_pixels=sample
    # No fixed screen center, mouth position or absolute head roll requirement.
    # Both eyes must have a margin inside the actual sensor image.
    ids=(33,133,159,145,468,362,263,386,374,473)
    if any(not (.025<=points[i][0]<=.975 and .025<=points[i][1]*w/h<=.975) for i in ids):
        return False,"Olhos próximos à borda da imagem"
    if eye_pixels<24:return False,"Aproxime um pouco ou ajuste o zoom da câmera"
    if abs(pose[3][0])>.30:return False,"Um olho está muito de lado"
    return True,"Boa visibilidade" if eye_pixels>=35 else "Visibilidade suficiente; mais pixels podem ajudar"

def recovery(a,b):
    if b is None:return "Mostre o rosto e os dois olhos"
    if compensated_compatible(a,b):return "Posição compensada"
    dx=b[0][0]-a[0][0];dy=b[0][1]-a[0][1]
    if math.hypot(dx,dy)>a[1]*.45:
        if abs(dx)>=abs(dy):return "Mova o rosto para "+("direita" if dx>0 else "esquerda")+" na imagem"
        return "Mova o rosto para "+("cima" if dy>0 else "baixo")
    if b[1]<a[1]*math.exp(-.28):return "Aproxime o rosto"
    if b[1]>a[1]*math.exp(.28):return "Afaste o rosto"
    return "Mudança de orientação fora do limite; retome a postura ou regrave"

class Anchor:
    def __init__(self):self.ref=None;self.candidate=None;self.since=0;self.last=None;self.good=0
    def update(self,pose,now):
        if self.ref is not None:
            if pose is None or not compensated_compatible(self.ref,pose):
                self.good=0;self.last=None;return False
            self.good=self.good+1 if self.last is not None and 0<now-self.last<=.35 else 1
            self.last=now
            return self.good>=3
        if pose is None:
            self.candidate=None;self.last=None;return False
        if self.last is None or not 0<now-self.last<=.35 or self.candidate is None or not compatible(self.candidate,pose,True):
            self.candidate=pose;self.since=now
        self.last=now
        if now-self.since>=.7:self.ref=pose;self.good=3;return True
        return False

# Face oval, eye contours and mouth contour (MediaPipe indices).
# Iris centers are intentionally not part of the frozen reference.
FACE_OVAL=(10,338,297,332,284,251,389,356,454,323,361,288,397,365,379,378,400,377,152,148,176,149,150,136,172,58,132,93,234,127,162,21,54,103,67,109)
EYE_CONTOURS=((33,246,161,160,159,158,157,173,133,155,154,153,145,144,163,7),
              (362,398,384,385,386,387,388,466,263,249,390,373,374,380,381,382))
MOUTH=(61,185,40,39,37,0,267,269,270,409,291,375,321,405,314,17,84,181,91,146)
GUIDE_GROUPS=(FACE_OVAL,*EYE_CONTOURS,MOUTH)

def face_outline(points):
    if len(points)<478 or not all(math.isfinite(v) for p in points for v in p):return None
    return tuple(tuple(points[i] for i in group) for group in GUIDE_GROUPS)

def adaptive_preview(bgr,points,valid,eye_pixels=0,show_iris=True,
                     stabilize=True,overlay="face",mirror=True):
    """Preview only. Original mode preserves sensor geometry; no crop or warp.
    Display options never change the gaze features or calibration.
    """
    import cv2
    import numpy as np
    h,w=bgr.shape[:2]
    groups=face_outline(points) if len(points)>=478 else None
    mat=None
    if stabilize and groups is not None:
        left,right=points[33],points[263]
        dx,dy=right[0]-left[0],right[1]-left[1]
        span=math.hypot(dx,dy)*w
        if span>=1:
            center=((left[0]+right[0])*w/2,(left[1]+right[1])*w/2)
            roll=math.degrees(math.atan2(dy,dx))
            scale=min(2.,170/span)
            mat=cv2.getRotationMatrix2D(center,roll,scale)
            mat[0,2]+=240-center[0];mat[1,2]+=130-center[1]
    if mat is not None:
        image=cv2.warpAffine(bgr,mat,(480,360),flags=cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_CONSTANT,borderValue=(24,30,37))
    elif stabilize:
        # Fit whole frame without distortion while waiting for a face.
        scale=min(480/w,360/h)
        nw,nh=max(1,round(w*scale)),max(1,round(h*scale))
        image=np.full((360,480,3),30,dtype=np.uint8)
        ox,oy=(480-nw)//2,(360-nh)//2
        image[oy:oy+nh,ox:ox+nw]=cv2.resize(bgr,(nw,nh),interpolation=cv2.INTER_AREA if scale<1 else cv2.INTER_LINEAR)
        mat=np.array([[nw/w,0,ox],[0,nh/h,oy]],dtype=float)
    else:
        image=bgr.copy()
    def mapped(p):
        x,y=p[0]*w,p[1]*w
        if mat is None:return round(x),round(y)
        return (round(mat[0,0]*x+mat[0,1]*y+mat[0,2]),round(mat[1,0]*x+mat[1,1]*y+mat[1,2]))
    color=(75,225,95) if valid else (30,180,255)
    if groups is not None and overlay in ("face","eyes"):
        if overlay=="face":
            for group in groups:
                xy=np.asarray([mapped(p) for p in group],dtype=np.int32)
                cv2.polylines(image,[xy],True,color,1,cv2.LINE_AA)
        if show_iris:
            for i in (468,473):
                x,y=mapped(points[i])
                # Thin outline leaves the pupil itself visible.
                cv2.circle(image,(x,y),5,color,1,cv2.LINE_AA)
    return cv2.flip(image,1) if mirror else image

def model_path():
    base=Path(getattr(sys,"_MEIPASS",Path(__file__).resolve().parent))
    return base/"face_landmarker.task"

def create_detector():
    import mediapipe as mp
    path=model_path()
    if not path.is_file():raise FileNotFoundError("Modelo face_landmarker.task não encontrado")
    return mp.tasks.vision.FaceLandmarker.create_from_options(
        mp.tasks.vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(path)),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,num_faces=2))

def smoke():
    import cv2
    import mediapipe as mp
    import numpy as np
    with create_detector() as detector:
        image=mp.Image(image_format=mp.ImageFormat.SRGB,data=np.zeros((240,320,3),dtype=np.uint8))
        detector.detect_for_video(image,1)
    return True

class Webcam:
    def __init__(self,index,width,height,backend="DirectShow"):
        self.index=index;self.width=width;self.height=height;self.backend=backend
        self.lock=threading.Lock();self.stopped=threading.Event()
        self.connected=False;self.frame=(1,0,0.,None);self.preview=None
        self.message="Abrindo câmera…";self.preview_enabled=True
        self.preview_options=(False,"none",False,"linear1023",1.0)
        self.capture_reference=threading.Event()
        self.thread=threading.Thread(target=self.run,daemon=True)
    def start(self):self.thread.start()
    def reanchor(self):
        # Immediately invalidate prior observations; worker replaces the pose on next frame.
        with self.lock:
            self.capture_reference.set()
            self.frame=(self.frame[0]+1,self.frame[1]+1,time.monotonic(),None)
    def close(self):self.stopped.set()
    def snapshot(self):
        with self.lock:return self.connected,self.frame
    def display(self):
        with self.lock:return self.message,self.preview
    def publish(self,gaze,now,message,preview=None):
        with self.lock:
            self.frame=(self.frame[0],self.frame[1]+1,now,None if self.capture_reference.is_set() else gaze);self.message=message
            if preview is not None:self.preview=preview
            elif message.startswith(("Sem imagem","Câmera:")):self.preview=None
    def run(self):
        cap=None
        try:
            import cv2
            import mediapipe as mp
            infrared=self.backend=="Orbbec IR (OpenNI2)"
            if infrared:
                from infrared import AstraIR, normalize_ir, refine_eyes, display_ir
                cap=AstraIR(self.width,self.height)
            else:
                backend={"DirectShow":cv2.CAP_DSHOW,"Media Foundation":cv2.CAP_MSMF,"V4L2":cv2.CAP_V4L2}[self.backend]
                cap=cv2.VideoCapture(self.index,backend)
                if not cap.isOpened():raise RuntimeError("Câmera indisponível. Teste outro índice ou backend.")
                if self.backend=="V4L2":cap.set(cv2.CAP_PROP_FOURCC,cv2.VideoWriter_fourcc(*"MJPG"))
                cap.set(cv2.CAP_PROP_FRAME_WIDTH,self.width);cap.set(cv2.CAP_PROP_FRAME_HEIGHT,self.height)
                cap.set(cv2.CAP_PROP_FPS,30)
            anchor=Anchor();last_ms=0;last_preview=0;last=None;periods=[]
            with create_detector() as detector:
                with self.lock:self.connected=True
                while not self.stopped.is_set():
                    ok,bgr=cap.read();now=time.monotonic()
                    if not ok or bgr is None:
                        self.publish(None,now,"Sem imagem da câmera")
                        self.stopped.wait(.1);continue
                    raw_ir=bgr if infrared else None
                    if infrared:
                        gray=normalize_ir(raw_ir)
                        bgr=cv2.cvtColor(gray,cv2.COLOR_GRAY2BGR)
                    h,w=bgr.shape[:2]
                    rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
                    stamp=max(last_ms+1,int(now*1000));last_ms=stamp
                    result=detector.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb),stamp)
                    points=[(p.x,p.y*h/w) for p in result.face_landmarks[0]] if len(result.face_landmarks)==1 else []
                    with self.lock:
                        if self.capture_reference.is_set():
                            self.capture_reference.clear();anchor=Anchor()
                    # Preserve the face for preview even if IR pupil detection fails.
                    detected=refine_eyes(raw_ir,points,EYE_CONTOURS) if infrared else points
                    sample=extract(detected,w) if detected is not None else None
                    good,hint=framing_quality(detected or points,sample,w,h)
                    if infrared and detected is None:hint="IR: pupilas não confirmadas; ajuste visibilidade/contraste"
                    pose=sample[1] if good else None
                    valid=anchor.update(pose,now)
                    if last is not None and 0<now-last<1:
                        periods=(periods+[now-last])[-30:]
                    last=now
                    fps=1/statistics.mean(periods) if periods else 0
                    ms=(time.monotonic()-now)*1000
                    if good:
                        hint=("Enquadramento automático: "+recovery(anchor.ref,pose)) if anchor.ref else "Registrando sua postura natural automaticamente"
                        if sample[2]<35:hint+="; mais pixels nos olhos podem ajudar"
                    metrics=f"{w} × {h} | {fps:.1f} amostras/s | análise {ms:.0f} ms"
                    if infrared:metrics=f"IR nativo {raw_ir.dtype.itemsize*8} bits | "+metrics
                    if sample:
                        metrics+=f" | menor largura ocular {sample[2]:.0f} px"
                        if anchor.ref:metrics+=f" | escala relativa {sample[1][1]/anchor.ref[1]*100:.0f}%"
                    preview=None
                    if self.preview_enabled and now-last_preview>=.15:
                        last_preview=now
                        stabilize,overlay,mirror,tone,gamma=self.preview_options
                        display_frame=cv2.cvtColor(display_ir(raw_ir,tone,gamma),cv2.COLOR_GRAY2BGR) if infrared else bgr
                        preview_img=adaptive_preview(display_frame,detected if detected is not None else points,valid,sample[2] if sample else 0,show_iris=not infrared or detected is not None,stabilize=stabilize,overlay=overlay,mirror=mirror)
                        ok,buf=cv2.imencode(".png",preview_img)
                        if ok:preview=buf.tobytes()
                    self.publish(sample[0] if valid and sample and ms<350 else None,now,hint+" | "+metrics,preview)
        except Exception as e:
            self.publish(None,time.monotonic(),"Câmera: "+str(e)[:220])
        finally:
            if cap is not None:cap.release()
            with self.lock:
                self.connected=False;self.frame=(self.frame[0],self.frame[1]+1,time.monotonic(),None)
