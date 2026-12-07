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

def recovery(a,b):
    if b is None:return "Mostre o rosto e os dois olhos"
    if compatible(a,b):return "Posição correta"
    dx=b[0][0]-a[0][0];dy=b[0][1]-a[0][1]
    if math.hypot(dx,dy)>a[1]*.16:
        if abs(dx)>=abs(dy):return "Mova o rosto para "+("direita" if dx>0 else "esquerda")+" na imagem"
        return "Mova o rosto para "+("cima" if dy>0 else "baixo")
    if b[1]<a[1]*math.exp(-.16):return "Aproxime o rosto"
    if b[1]>a[1]*math.exp(.16):return "Afaste o rosto"
    return "Alinhe a inclinação e o nariz com a referência"

class Anchor:
    def __init__(self):self.ref=None;self.candidate=None;self.since=0;self.last=None
    def update(self,pose,now):
        if self.ref is not None:return pose is not None and compatible(self.ref,pose)
        if pose is None:
            self.candidate=None;self.last=None;return False
        if self.last is None or not 0<now-self.last<=.35 or self.candidate is None or not compatible(self.candidate,pose,True):
            self.candidate=pose;self.since=now
        self.last=now
        if now-self.since>=.7:self.ref=pose;return True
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

def template_outline(aspect,low=False):
    """Illustrative guide, not a measured anatomical model. Coordinates in width units."""
    cx=.5;cy=aspect*(.49 if low else .38);w=min(.25,aspect*.28)
    def ellipse(x,y,rx,ry,n=32):
        return tuple((x+rx*math.cos(2*math.pi*i/n),y+ry*math.sin(2*math.pi*i/n)) for i in range(n))
    return (ellipse(cx,cy+w*.20,w*.65,w*.87),
            ellipse(cx-w*.29,cy,w*.18,w*.075,18),
            ellipse(cx+w*.29,cy,w*.18,w*.075,18),
            ellipse(cx,cy+w*.56,w*.22,w*.055,20))

def draw_guide(bgr,points,reference,valid,low=False):
    """Render on the camera frame, then mirror reference and live face together."""
    import cv2
    import numpy as np
    h,w=bgr.shape[:2]
    def draw(groups,color,thickness):
        for group in groups:
            if group:
                xy=np.asarray([(round(x*w),round(y*w)) for x,y in group],dtype=np.int32)
                cv2.polylines(bgr,[xy],True,color,thickness,cv2.LINE_AA)
    guide=reference if reference is not None else template_outline(h/w,low)
    # High-contrast outline with dark halo to remain visible on bright backgrounds.
    thickness=max(2,round(w/480))
    draw(guide,(25,45,65),thickness+3)
    draw(guide,(255,175,55),thickness)
    current=face_outline(points)
    if current:
        color=(75,225,95) if valid else (20,180,255)
        draw(current,color,max(1,thickness-1))
        for i in (468,473):
            x,y=points[i]
            cv2.circle(bgr,(round(x*w),round(y*w)),max(4,thickness*2),color,thickness,cv2.LINE_AA)
    return cv2.flip(bgr,1)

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
        self.capture_reference=threading.Event();self.low_guide=False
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
            backend={"DirectShow":cv2.CAP_DSHOW,"Media Foundation":cv2.CAP_MSMF,"V4L2":cv2.CAP_V4L2}[self.backend]
            cap=cv2.VideoCapture(self.index,backend)
            if not cap.isOpened():raise RuntimeError("Câmera indisponível. Teste outro índice ou backend.")
            if self.backend=="V4L2":cap.set(cv2.CAP_PROP_FOURCC,cv2.VideoWriter_fourcc(*"MJPG"))
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,self.width);cap.set(cv2.CAP_PROP_FRAME_HEIGHT,self.height)
            cap.set(cv2.CAP_PROP_FPS,30)
            anchor=Anchor();reference=None;armed=False;last_ms=0;last_preview=0;last=None;periods=[]
            with create_detector() as detector:
                with self.lock:self.connected=True
                while not self.stopped.is_set():
                    ok,bgr=cap.read();now=time.monotonic()
                    if not ok or bgr is None:
                        self.publish(None,now,"Sem imagem da câmera")
                        self.stopped.wait(.1);continue
                    h,w=bgr.shape[:2]
                    rgb=cv2.cvtColor(bgr,cv2.COLOR_BGR2RGB)
                    stamp=max(last_ms+1,int(now*1000));last_ms=stamp
                    result=detector.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=rgb),stamp)
                    points=[(p.x,p.y*h/w) for p in result.face_landmarks[0]] if len(result.face_landmarks)==1 else []
                    if self.capture_reference.is_set():
                        self.capture_reference.clear();anchor=Anchor();reference=None;armed=True
                    sample=extract(points,w)
                    pose=sample[1] if sample else None
                    if anchor.ref is None and pose is not None and (not .12<=pose[1]<=.60 or not .20<=pose[0][0]<=.80 or abs(pose[2])>.18):
                        pose=None
                    valid=anchor.update(pose,now) if armed else False
                    if valid and reference is None:reference=face_outline(points)
                    if last is not None and 0<now-last<1:
                        periods=(periods+[now-last])[-30:]
                    last=now
                    fps=1/statistics.mean(periods) if periods else 0
                    ms=(time.monotonic()-now)*1000
                    hint=recovery(anchor.ref,pose) if anchor.ref else ("Mantenha a posição confortável por um instante" if armed else "Enquadre o rosto e grave a referência")
                    metrics=f"{w} × {h} | {fps:.1f} amostras/s | análise {ms:.0f} ms"
                    if sample:metrics+=f" | menor largura ocular {sample[2]:.0f} px"
                    preview=None
                    if self.preview_enabled and now-last_preview>=.15:
                        last_preview=now
                        bgr=draw_guide(bgr,points,reference,valid,self.low_guide)
                        preview_img=cv2.resize(bgr,(480,max(1,round(h*480/w))),interpolation=cv2.INTER_AREA)
                        ok,buf=cv2.imencode(".png",preview_img)
                        if ok:preview=buf.tobytes()
                    self.publish(sample[0] if valid and sample and ms<350 else None,now,hint+" | "+metrics,preview)
        except Exception as e:
            self.publish(None,time.monotonic(),"Câmera: "+str(e)[:220])
        finally:
            if cap is not None:cap.release()
            with self.lock:
                self.connected=False;self.frame=(self.frame[0],self.frame[1]+1,time.monotonic(),None)
