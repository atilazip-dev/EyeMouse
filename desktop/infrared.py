"""Native Astra IR capture and experimental dark-pupil candidates.
No recording, no network, no emitter/exposure changes. Átila Haber.
"""
import os
from pathlib import Path
import select
import struct
import subprocess
import time
import math

class AstraIR:
    def __init__(self,w,h):
        base=Path(__file__).resolve().parent/".ir"
        exe=base/"astra_ir"
        if not exe.is_file() or not (base/"redist").is_file():
            raise RuntimeError("Prepare o SDK: bash build-ir.sh /caminho/OpenNI-Linux-x64")
        redist=Path((base/"redist").read_text().strip())
        if not (redist/"libOpenNI2.so").is_file():raise RuntimeError("SDK OpenNI2 não encontrado")
        env=os.environ.copy()
        env["OPENNI2_REDIST"]=str(redist)
        env["LD_LIBRARY_PATH"]=str(redist)+(":"+env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
        self.proc=subprocess.Popen([str(exe),str(w),str(h)],cwd=redist,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0)
        self.first=True
    def _read(self,n,deadline):
        out=bytearray()
        fd=self.proc.stdout.fileno()
        while len(out)<n:
            remain=deadline-time.monotonic()
            if remain<=0 or not select.select([fd],[],[],remain)[0]:
                raise TimeoutError("Tempo limite do sensor IR; feche outros visualizadores")
            chunk=os.read(fd,n-len(out))
            if not chunk:raise RuntimeError("Fluxo IR encerrado; confira SDK, udev e mensagens no terminal")
            out.extend(chunk)
        return out
    def read(self):
        import numpy as np
        self.proc.stdin.write(b"F")
        deadline=time.monotonic()+(8 if self.first else 2.5)
        magic,w,h,bytes_per=struct.unpack("<4sIII",self._read(16,deadline))
        if magic!=b"EIR1" or not 1<=w<=2048 or not 1<=h<=2048 or bytes_per not in (1,2):
            raise RuntimeError("Cabeçalho do sensor IR inválido")
        raw=self._read(w*h*bytes_per,deadline)
        self.first=False
        return True,np.frombuffer(raw,dtype="<u2" if bytes_per==2 else "u1").reshape(h,w)
    def release(self):
        if self.proc.stdin:self.proc.stdin.close()
        try:self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.proc.terminate()
            try:self.proc.wait(timeout=1)
            except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
        if self.proc.stdout:self.proc.stdout.close()

def normalize_ir(raw):
    import cv2
    import numpy as np
    if raw.ndim!=2 or raw.dtype not in (np.uint8,np.uint16):raise ValueError("Formato IR inválido")
    lo,hi=np.percentile(raw,(1,99))
    if hi-lo<4:return np.zeros(raw.shape,dtype=np.uint8)
    return np.clip((raw.astype(np.float32)-lo)*(255./(hi-lo)),0,255).astype(np.uint8)

def display_ir(raw,mode="linear1023",gamma=1.0):
    """Display mapping only. Retain native intensities for pupil segmentation.
    1023 and 4095 are selectable display ranges, not claimed sensor bit depth.
    """
    import numpy as np
    if raw.ndim!=2 or raw.dtype not in (np.uint8,np.uint16):raise ValueError("Formato IR inválido")
    if mode=="auto":
        image=normalize_ir(raw)
    else:
        ceiling=255 if raw.dtype==np.uint8 else {"linear1023":1023,"linear4095":4095,"linear65535":65535}[mode]
        image=np.clip(raw.astype(np.float32)*(255./ceiling),0,255).astype(np.uint8)
    if gamma!=1.:
        if not .5<=gamma<=2.:raise ValueError("Gamma fora do limite")
        lut=np.rint(255*(np.arange(256)/255.)**(1./gamma)).astype(np.uint8)
        image=lut[image]
    return image

def pupil_candidate(raw,polygon,prior=None):
    """Dark component within the actual eyelid contour. Not a certified pupil measurement.
    Coordinates in sensor pixels; reject weak/ambiguous components instead of falling back.
    """
    import cv2
    import numpy as np
    p=np.asarray(polygon,dtype=np.float32)
    if p.ndim!=2 or p.shape[1]!=2 or len(p)<5 or not np.isfinite(p).all():return None
    x,y,w,h=cv2.boundingRect(p)
    if x<0 or y<0 or x+w>raw.shape[1] or y+h>raw.shape[0] or w<18 or h<5:return None
    roi=raw[y:y+h,x:x+w].astype(np.float32)
    mask=np.zeros((h,w),np.uint8)
    cv2.fillPoly(mask,[np.rint(p-[x,y]).astype(np.int32)],255)
    # Keep eyelid boundaries out of candidate centers.
    inner=cv2.erode(mask,np.ones((3,3),np.uint8))
    vals=roi[inner>0]
    if len(vals)<25:return None
    lo,hi=np.percentile(vals,(5,90))
    if hi-lo<5:return None
    g=np.clip((roi-lo)*255/(hi-lo),0,255).astype(np.uint8)
    g=cv2.GaussianBlur(g,(3,3),0)
    distances=cv2.distanceTransform(inner,cv2.DIST_L2,3)
    best=None
    thresholds={35.,70.,110.,*(float(np.percentile(g[inner>0],q)) for q in (10,20,30,40))}
    for threshold in sorted(thresholds):
        binary=np.uint8((g<=threshold)&(inner>0))*255
        binary=cv2.morphologyEx(binary,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
        binary=cv2.bitwise_and(binary,inner)
        contours,_=cv2.findContours(binary,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        for c in contours:
            area=cv2.contourArea(c);perim=cv2.arcLength(c,True)
            if area<5 or not perim or area>len(vals)*.45:continue
            bx,by,bw,bh=cv2.boundingRect(c)
            if not .08*w<=bw<=.56*w or bh<3 or not .40<=bw/bh<=2.5:continue
            circularity=4*math.pi*area/(perim*perim)
            if circularity<.35:continue
            m=cv2.moments(c)
            if not m["m00"]:continue
            cx,cy=m["m10"]/m["m00"],m["m01"]/m["m00"]
            ix,iy=round(cx),round(cy)
            if distances[iy,ix]<1.5:continue
            blob=np.zeros_like(mask);cv2.drawContours(blob,[c],-1,255,-1)
            ring=cv2.bitwise_and(cv2.dilate(blob,np.ones((5,5),np.uint8)),inner)
            outside=(ring>0)&(blob==0)
            if outside.sum()<5:continue
            contrast=float(np.median(g[outside])-np.median(g[blob>0]))
            if contrast<16:continue
            center=(cx+x,cy+y)
            penalty=math.dist(center,prior)/w if prior is not None else 0.
            if penalty>.25:continue
            score=contrast/255+.3*circularity-.5*penalty
            if best is None or score>best[0]:best=(score,center)
    return best[1] if best is not None else None

def refine_eyes(raw,points,contours):
    if len(points)<478:return None
    w=raw.shape[1]
    result=list(points)
    for ids,iris in zip(contours,(468,473)):
        poly=[(points[i][0]*w,points[i][1]*w) for i in ids]
        prior=tuple(v*w for v in points[iris])
        center=pupil_candidate(raw,poly,prior)
        if center is None:return None
        result[iris]=tuple(v/w for v in center)
    return result
