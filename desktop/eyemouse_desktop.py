"""EyeMouse Desktop experimental receiver. USB/ADB and Bluetooth SPP loopback, no images; optional standard mouse clicks."""
import ctypes
import base64
from webcam_capture import Webcam, smoke
from pathlib import Path
import shutil
import subprocess
import hmac
import json
import math
import secrets
import socket
import statistics
import sys
import threading
import time

PORT = 8765
TRAIN = [(0.5,0.5),(.15,.18),(.85,.18),(.85,.82),(.15,.82),(.5,.18),(.85,.5),(.5,.82),(.15,.5)]
CHECK = [(.32,.34),(.68,.66),(.68,.34),(.32,.66),(.08,.5),(.92,.5),(.5,.08),(.5,.92)]
TARGETS = TRAIN + CHECK

def solve(a, b):
    m = [list(row)+[rhs] for row,rhs in zip(a,b)]
    for i in range(3):
        j = max(range(i,3),key=lambda j:abs(m[j][i]))
        if abs(m[j][i])<1e-8:
            raise ValueError("Dados insuficientes para calibrar")
        m[i],m[j]=m[j],m[i]
        d=m[i][i];m[i]=[x/d for x in m[i]]
        for j in range(3):
            if j!=i:
                d=m[j][i];m[j]=[x-d*y for x,y in zip(m[j],m[i])]
    return [row[-1] for row in m]

def fit(pairs):
    rows=[(1.,p[0],p[1]) for p,_ in pairs]
    a=[[sum(f[i]*f[j] for f in rows) for j in range(3)] for i in range(3)]
    c=[solve(a,[sum(f[i]*t[k] for f,(_,t) in zip(rows,pairs)) for i in range(3)]) for k in range(2)]
    if any(not math.isfinite(x) for row in c for x in row) or any(math.hypot(*row[1:])>=200 for row in c):
        raise ValueError("Movimento ocular insuficiente")
    return c

def fit_centered(pairs):
    """Affine mapping anchored to the observed center, learning camera offset
    and cross-axis coupling for the current session."""
    if len(pairs)<3 or pairs[0][1]!=(.5,.5):
        raise ValueError("Referência central ausente")
    center=pairs[0][0]
    rows=[(p[0]-center[0],p[1]-center[1]) for p,t in pairs[1:]]
    xx=sum(x*x for x,y in rows);xy=sum(x*y for x,y in rows);yy=sum(y*y for x,y in rows)
    det=xx*yy-xy*xy
    if det<=1e-10 or det<=1e-5*xx*yy:
        raise ValueError("Movimento ocular insuficiente em dois eixos")
    model=[]
    for k in range(2):
        xt=sum(x*(t[k]-.5) for (x,y),(p,t) in zip(rows,pairs[1:]))
        yt=sum(y*(t[k]-.5) for (x,y),(p,t) in zip(rows,pairs[1:]))
        a=(yy*xt-xy*yt)/det;b=(xx*yt-xy*xt)/det
        model.append([.5-a*center[0]-b*center[1],a,b])
    if any(not math.isfinite(x) for row in model for x in row) or any(math.hypot(*row[1:])>=200 for row in model):
        raise ValueError("Movimento ocular insuficiente")
    return model

def project(model,p):
    return tuple(c[0]+c[1]*p[0]+c[2]*p[1] for c in model)

def quality(model,pairs):
    errors=[math.dist(project(model,p),t) for p,t in pairs]
    return math.sqrt(sum(e*e for e in errors)/len(errors)),max(errors)

def parse_sample(data):
    if type(data) is not dict or data.get("valid") is not True:
        return None
    x,y=data.get("x"),data.get("y")
    if type(x) not in (int,float) or type(y) not in (int,float):
        return None
    if not (math.isfinite(x) and math.isfinite(y) and abs(x)<=.65 and abs(y)<=.5):
        return None
    return float(x),float(y)

class Receiver:
    """Exactly one authenticated connection at a time, bound only to loopback."""
    def __init__(self,port=PORT):
        self.code=secrets.token_hex(4)
        self.lock=threading.Lock()
        self.frame=(0,0,0.,None)
        self.session=0
        self.connected=False
        self.stopped=threading.Event()
        self.listener=socket.socket()
        self.listener.bind(("127.0.0.1",port))
        self.port=self.listener.getsockname()[1]
        self.listener.listen(1);self.listener.settimeout(.25)
        self.peer=None
        self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start()
    def snapshot(self):
        with self.lock:
            return self.connected,self.frame
    def publish(self,p):
        with self.lock:
            self.frame=(self.session,self.frame[1]+1,time.monotonic(),p)
    def run(self):
        while not self.stopped.is_set():
            try: conn,_=self.listener.accept()
            except socket.timeout: continue
            except OSError: break
            with conn:
                self.peer=conn
                try:
                    conn.settimeout(1.0)
                    with conn.makefile("rb") as stream:
                        hello=json.loads(stream.readline(256))
                        token=hello.get("token") if isinstance(hello,dict) else None
                        if not isinstance(token,str) or not token.isascii() or hello.get("v")!=1 or not hmac.compare_digest(token,self.code):
                            continue
                        with self.lock:
                            self.session+=1
                            self.connected=True
                        self.publish(None)
                        conn.sendall(b'OK\n')
                        while not self.stopped.is_set():
                            line=stream.readline(256)
                            if not line or not line.endswith(b"\n"):break
                            self.publish(parse_sample(json.loads(line)))
                except (OSError,ValueError,TypeError,OverflowError):
                    pass
                finally:
                    with self.lock:
                        self.connected=False
                    self.publish(None)
                    self.peer=None
    def close(self):
        self.stopped.set()
        if self.peer:
            try:self.peer.shutdown(socket.SHUT_RDWR)
            except OSError:pass
        self.listener.close()
        self.thread.join(timeout=1.5)

class Calibration:
    CENTER_DELAY=3.0
    TARGET_DELAY=.65
    COLLECT_TIME=1.15
    def __init__(self):
        self.pairs=[];self.samples=[];self.since=None;self.last_sample=None
        self.model=None;self.result=None;self.failure=None
    @property
    def target(self):
        return TARGETS[len(self.pairs)] if len(self.pairs)<len(TARGETS) and not self.failure else None
    @property
    def delay(self):
        return self.CENTER_DELAY if not self.pairs else self.TARGET_DELAY
    @property
    def countdown(self):
        if self.since is None:return math.ceil(self.delay)
        return max(0,math.ceil(self.delay-(self.last_sample-self.since)))
    @property
    def progress(self):
        if self.since is None:return 0.
        return max(0.,min(1.,(self.last_sample-self.since-self.delay)/self.COLLECT_TIME))
    def interrupt(self):
        self.samples=[];self.since=None;self.last_sample=None
    def feed(self,p,now):
        if self.target is None:return
        if p is None or not all(math.isfinite(v) for v in p):self.interrupt();return
        if self.last_sample is not None and (now<=self.last_sample or now-self.last_sample>.35):
            self.interrupt()
        self.last_sample=now
        if self.since is None:self.since=now
        elapsed=now-self.since
        if elapsed>=self.delay:self.samples.append(p)
        if elapsed>self.delay+7:
            self.failure="Poucas amostras; tente novamente.";return
        if elapsed<self.delay+self.COLLECT_TIME or len(self.samples)<8:return
        m=tuple(statistics.median(q[i] for q in self.samples) for i in range(2))
        if statistics.median(math.dist(m,q) for q in self.samples)>.025:
            self.interrupt();return
        self.pairs.append((m,self.target));self.interrupt()
        if len(self.pairs)==len(TRAIN):
            try:self.model=fit_centered(self.pairs)
            except ValueError as e:self.failure=str(e)
        if len(self.pairs)==len(TARGETS):
            self.result=quality(self.model,self.pairs[len(TRAIN):])
            if self.result[0]>.12 or self.result[1]>.19:
                self.failure="Precisão insuficiente; tente recalibrar."

class CursorFilter:
    PROFILES={"stable":(.025,.050),"balanced":(.015,.032),"responsive":(.008,.018)}
    def __init__(self,profile="stable"):
        self.lock,self.release=self.PROFILES[profile];self.reset()
    def reset(self):
        self.p=None;self.t=None;self.history=[];self.moving=False;self.pending=None
    def update(self,p,t):
        if not all(math.isfinite(x) for x in p):raise ValueError("Amostra inválida")
        p=tuple(max(0.,min(1.,x)) for x in p)
        if self.p is None or t<=self.t or t-self.t>.25:
            self.reset();self.p=p;self.t=t;self.history=[p]*3;return p
        dt=t-self.t;self.t=t
        self.history=self.history[1:]+[p]
        target=tuple(statistics.median(q[i] for q in self.history) for i in range(2))
        distance=math.dist(target,self.p)
        if not self.moving:
            if distance<self.release:self.pending=None;return self.p
            candidate=self.pending;self.pending=target
            if candidate is None or math.dist(candidate,target)>self.release:return self.p
            self.moving=True;self.pending=None
        if distance<=self.lock:self.moving=False;return self.p
        tau=.09 if distance>.12 else .16
        alpha=1-math.exp(-dt/tau)
        self.p=tuple(a+(b-a)*alpha for a,b in zip(self.p,target))
        return self.p

class MinimalMouse:
    """Explicit opt-in dwell click; cursor-only never emits a click."""
    def __init__(self,mode="cursor",delay=1.5,radius=.025):
        if mode not in ("cursor","left","right") or delay not in (1.,1.5,2.,3.):
            raise ValueError("Modo ou tempo inválido")
        self.mode=mode;self.delay=delay;self.radius=radius
        self.anchor=None;self.since=None;self.last=None
        self.latched=None;self.cooldown=0.
    def interrupt(self):
        self.anchor=None;self.since=None;self.last=None
        # Preserve the anti-repeat latch during loss of tracking.
    def update(self,raw,point,now):
        if self.mode=="cursor":return None
        if raw is None or point is None or not math.isfinite(now) or not all(math.isfinite(v) and 0<=v<=1 for v in (*raw,*point)):
            self.interrupt();return None
        if self.last is not None and (now<=self.last or now-self.last>.25):
            self.interrupt()
        self.last=now
        if self.latched is not None:
            if math.dist(raw,self.latched)>self.radius*2 and math.dist(point,self.latched)>self.radius*2:
                self.latched=None
            else:return None
        if now<self.cooldown or math.dist(raw,point)>self.radius:
            self.anchor=None;return None
        if self.anchor is None or math.dist(raw,self.anchor)>self.radius or math.dist(point,self.anchor)>self.radius:
            self.anchor=point;self.since=now;return None
        if now-self.since>=self.delay:
            self.latched=point;self.cooldown=now+1.;self.anchor=None
            return self.mode
        return None

def click_quality(result):
    return result is not None and len(result)==2 and all(math.isfinite(x) and x>=0 for x in result) and result[0]<=.06 and result[1]<=.10

def send_mouse_click(user32,button):
    """Windows SendInput paired button events, with release on partial failure."""
    from ctypes import wintypes
    class MOUSEINPUT(ctypes.Structure):
        _fields_=[("dx",wintypes.LONG),("dy",wintypes.LONG),("mouseData",wintypes.DWORD),
                  ("dwFlags",wintypes.DWORD),("time",wintypes.DWORD),("dwExtraInfo",ctypes.c_size_t)]
    class INPUTUNION(ctypes.Union):
        _fields_=[("mi",MOUSEINPUT)]
    class INPUT(ctypes.Structure):
        _anonymous_=("u",)
        _fields_=[("type",wintypes.DWORD),("u",INPUTUNION)]
    if button not in ("left","right"):return False
    down,up=(0x0002,0x0004) if button=="left" else (0x0008,0x0010)
    def event(flag):return INPUT(0,INPUTUNION(mi=MOUSEINPUT(0,0,0,flag,0,0)))
    events=(INPUT*2)(event(down),event(up))
    sent=user32.SendInput(2,events,ctypes.sizeof(INPUT))
    if sent==1:
        release=(INPUT*1)(event(up))
        user32.SendInput(1,release,ctypes.sizeof(INPUT))
    return sent==2

def find_adb():
    """Use only an explicitly installed/bundled platform-tools executable."""
    name="adb.exe" if sys.platform=="win32" else "adb"
    base=Path(sys.executable if getattr(sys,"frozen",False) else __file__).resolve().parent
    for candidate in (base/"platform-tools"/name,base/name):
        if candidate.is_file():return str(candidate)
    return shutil.which(name)

def select_usb_device(output):
    devices=[]
    for line in output.splitlines():
        parts=line.split()
        if len(parts)>=2 and parts[0]!="List" and not parts[0].startswith("*"):
            if parts[0].startswith("emulator-") or ":" in parts[0] or "_adb-tls-" in parts[0]:
                continue
            devices.append((parts[0],parts[1]))
    if len(devices)!=1:
        raise RuntimeError("Conecte somente um celular USB (sem emuladores).")
    serial,state=devices[0]
    if state!="device":
        raise RuntimeError("Autorize a depuração USB neste computador e tente novamente.")
    return serial

def prepare_usb(adb,run=subprocess.run):
    options=dict(capture_output=True,text=True,timeout=12,check=False)
    if sys.platform=="win32":options["creationflags"]=subprocess.CREATE_NO_WINDOW
    def call(args):
        result=run([adb]+args,**options)
        if result.returncode:
            raise RuntimeError((result.stderr or result.stdout or "Falha ADB").strip()[:350])
        return result.stdout
    serial=select_usb_device(call(["devices"]))
    # Never replace another application's existing mapping.
    mappings=call(["-s",serial,"reverse","--list"])
    for line in mappings.splitlines():
        fields=line.split()
        if len(fields)>=2 and fields[-2]=="tcp:8765":
            if fields[-1]=="tcp:8765":return serial,False
            raise RuntimeError("Porta USB 8765 ocupada por outro encaminhamento.")
    call(["-s",serial,"reverse","--no-rebind","tcp:8765","tcp:8765"])
    return serial,True

def fresh_sample(connected,frame,now):
    return connected and frame[3] is not None and 0<=now-frame[2]<=.35

def serial_line(port,deadline,stopped):
    """Read a bounded newline-delimited message across partial serial reads."""
    data=bytearray()
    while not stopped.is_set() and time.monotonic()<deadline:
        chunk=port.read(1)
        if not chunk:continue
        data.extend(chunk)
        if len(data)>256:raise ValueError("Mensagem Bluetooth grande demais")
        if data[-1]==10:return bytes(data)
    raise TimeoutError("Bluetooth sem dados recentes")

class BluetoothBridge:
    """Explicitly chosen outgoing SPP COM port; forward only to existing local receiver."""
    def __init__(self,port,receiver_port,report,serial_factory=None):
        self.stopped=threading.Event()
        self.port=None;self.local=None
        self.thread=threading.Thread(target=self.run,args=(port,receiver_port,report,serial_factory),daemon=True)
    def start(self):self.thread.start()
    def close(self):
        self.stopped.set()
        for obj in (self.port,self.local):
            if obj is not None:
                try:obj.close()
                except (OSError,ValueError):pass
    def run(self,port,receiver_port,report,serial_factory):
        try:
            if serial_factory is None:
                from serial import Serial
                serial_factory=Serial
            with serial_factory(port,baudrate=115200,timeout=.10,write_timeout=1) as serial:
                self.port=serial
                if self.stopped.is_set():return
                hello=serial_line(serial,time.monotonic()+10,self.stopped)
                # Receiver checks the pairing token; no separate authentication bypass.
                with socket.create_connection(("127.0.0.1",receiver_port),timeout=2) as local:
                    self.local=local
                    local.settimeout(2);local.sendall(hello)
                    with local.makefile("rb") as reader:
                        if reader.readline(16)!=b"OK\n":raise ValueError("Código incorreto ou USB em uso")
                        serial.write(b"OK\n");serial.flush()
                        report("Bluetooth conectado. Calibre no monitor.")
                        while not self.stopped.is_set():
                            line=serial_line(serial,time.monotonic()+1,self.stopped)
                            local.sendall(line)
        except (OSError,ValueError,ImportError) as e:
            if not self.stopped.is_set():report("Bluetooth: "+str(e)[:240])
        finally:
            self.local=None;self.port=None

def main():
    if sys.platform not in ("win32","linux"):
        raise SystemExit("Sistema operacional não suportado.")
    linux=sys.platform=="linux"
    import os
    preview_only=linux and ("--preview-only" in sys.argv or os.environ.get("XDG_SESSION_TYPE","").lower()=="wayland" or bool(os.environ.get("WAYLAND_DISPLAY")))
    import tkinter as tk
    from tkinter import ttk
    if preview_only:
        user32=None
    elif linux:
        from linux_pointer import X11Pointer
        try:user32=X11Pointer()
        except Exception as e:raise SystemExit("EyeMouse Linux: "+str(e))
    else:
        user32=ctypes.windll.user32
        try:ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except (AttributeError,OSError):
            try:user32.SetProcessDPIAware()
            except (AttributeError,OSError):pass
    root=tk.Tk();root.title("EyeMouse Desktop — Átila Haber")
    width,height=(root.winfo_screenwidth(),root.winfo_screenheight()) if preview_only else (user32.GetSystemMetrics(0),user32.GetSystemMetrics(1))
    root.geometry(f"740x{min(780,max(480,height-110))}+20+20")
    root.minsize(600,440)
    class LocalOnly:
        code="não necessário"
        def snapshot(self):return False,(0,0,0.,None)
        def close(self):pass
    try: receiver=LocalOnly() if linux else Receiver()
    except OSError as e:
        from tkinter import messagebox
        messagebox.showerror("EyeMouse","Não foi possível abrir a porta local: "+str(e))
        root.destroy();return
    shell=tk.Frame(root)
    shell.pack(fill="both",expand=True)
    scroll=tk.Canvas(shell,highlightthickness=0)
    bar=ttk.Scrollbar(shell,orient="vertical",command=scroll.yview)
    scroll.configure(yscrollcommand=bar.set)
    bar.pack(side="right",fill="y");scroll.pack(side="left",fill="both",expand=True)
    home=tk.Frame(scroll,padx=18,pady=12)
    window=scroll.create_window((0,0),window=home,anchor="nw")
    home.bind("<Configure>",lambda e:scroll.configure(scrollregion=scroll.bbox("all")))
    scroll.bind("<Configure>",lambda e:scroll.itemconfigure(window,width=e.width))
    tk.Label(home,text="EyeMouse Desktop 0.7.7 — Calibração central",font=("Segoe UI",20,"bold")).pack()
    tk.Label(home,text="Átila Haber — Desenvolvedor",font=("Segoe UI",10)).pack()
    if preview_only:
        tk.Label(home,text="Wayland — laboratório visual: sem controle do mouse global. Esc ou F8 na janela para sair.",wraplength=630,fg="#805000").pack(pady=6)
    camera=None
    source=tk.StringVar(value="Webcam do PC" if linux else "Celular USB / Bluetooth")
    cam_index=tk.StringVar(value="0")
    cam_res=tk.StringVar(value="640 × 480" if linux else "1280 × 720")
    cam_backend=tk.StringVar(value="Orbbec IR (OpenNI2)" if linux else "DirectShow")
    cam_status=tk.StringVar(value="Câmera local desligada")
    floating_guide=tk.BooleanVar(value=True)
    stabilize_image=tk.BooleanVar(value=False)
    mirror_image=tk.BooleanVar(value=False)
    overlay_mode=tk.StringVar(value="Sem referência")
    overlay_modes={"Sem referência":"none","Somente pontos dos olhos":"eyes","Contorno do rosto e olhos":"face"}
    tone_mode=tk.StringVar(value="Linear 0–1023")
    tone_modes={"Linear 0–1023":"linear1023","Linear 0–4095":"linear4095","Linear 0–65535":"linear65535","Contraste automático":"auto"}
    gamma=tk.DoubleVar(value=1.0)
    preview_label=tk.Label(home)
    def snapshot():
        if source.get()=="Webcam do PC":
            return camera.snapshot() if camera and not camera.stopped.is_set() else (False,(0,0,0.,None))
        return receiver.snapshot()
    def switch_camera():
        nonlocal camera,model,calibration_result
        stop();model=None;calibration_result=None
        if camera:
            camera.close()
            if camera.thread.is_alive():
                cam_status.set("Aguardando liberação da câmera; tente novamente.");return
        disconnect_bt()
        source.set("Webcam do PC")
        w,h=map(int,cam_res.get().split(" × "))
        device=cam_index.get()
        camera=Webcam(int(device) if device.isdigit() else device,w,h,cam_backend.get())
        camera.preview_options=(stabilize_image.get(),overlay_modes[overlay_mode.get()],mirror_image.get(),tone_modes[tone_mode.get()],gamma.get())
        camera.start()
        cam_status.set("Abrindo câmera; aguarde a prévia.")
    def switch_phone():
        nonlocal camera,model,calibration_result
        stop();model=None;calibration_result=None
        if camera:camera.close()
        source.set("Webcam do PC" if linux else "Celular USB / Bluetooth")
        preview_label.configure(image="");preview_label.image=None
        cam_status.set("Câmera desligada" if linux else "Modo celular selecionado")
    tk.Label(home,text="Fonte de rastreamento",font=("Segoe UI",12,"bold")).pack(pady=(8,2))
    tk.Label(home,textvariable=source).pack()
    row=tk.Frame(home);row.pack()
    tk.Label(row,text="Câmera").pack(side="left")
    ttk.Combobox(row,textvariable=cam_index,values=([str(p) for p in sorted(Path("/dev/v4l/by-id").glob("*video-index0"))]+[str(p) for p in sorted(Path("/dev").glob("video[0-9]*"))]+[str(i) for i in range(8)] if linux else [str(i) for i in range(8)]),state="readonly",width=24 if linux else 4).pack(side="left",padx=4)
    ttk.Combobox(row,textvariable=cam_res,values=["640 × 480","1280 × 720","1920 × 1080","2560 × 1440"],state="readonly",width=15).pack(side="left",padx=4)
    ttk.Combobox(row,textvariable=cam_backend,values=["Orbbec IR (OpenNI2)","V4L2"] if linux else ["DirectShow","Media Foundation"],state="readonly",width=18).pack(side="left",padx=4)
    if linux:
        tk.Label(home,text="IR OpenNI2 usa a Astra Pro 2bc5:0403 diretamente; o índice /dev/video é ignorado. Para RGB, selecione V4L2.",wraplength=630).pack()
    row=tk.Frame(home);row.pack(pady=4)
    tk.Button(row,text="Iniciar / trocar webcam",command=switch_camera).pack(side="left",padx=4)
    tk.Button(row,text="Desligar webcam" if linux else "Desligar webcam / usar celular",command=switch_phone).pack(side="left",padx=4)
    def record_reference():
        nonlocal model,calibration_result
        if not camera or camera.stopped.is_set() or not camera.snapshot()[0]:
            cam_status.set("Inicie a webcam primeiro.");return
        stop();model=None;calibration_result=None
        camera.reanchor()
        status.set("Nova referência automática em preparação; mantenha sua postura natural.")
    tk.Label(home,text="Visualização da câmera (independente do rastreamento)",font=("Segoe UI",12,"bold"),wraplength=630).pack(pady=(8,2))
    image_row=tk.Frame(home);image_row.pack()
    tk.Checkbutton(image_row,text="Estabilizar imagem (zoom e alinhamento)",variable=stabilize_image).pack(side="left")
    tk.Checkbutton(image_row,text="Espelhar",variable=mirror_image).pack(side="left")
    image_row=tk.Frame(home);image_row.pack()
    tk.Label(image_row,text="Referência visual:").pack(side="left")
    ttk.Combobox(image_row,textvariable=overlay_mode,values=list(overlay_modes),state="readonly",width=29).pack(side="left")
    if linux:
        image_row=tk.Frame(home);image_row.pack(pady=3)
        tk.Label(image_row,text="Tons IR:").pack(side="left")
        ttk.Combobox(image_row,textvariable=tone_mode,values=list(tone_modes),state="readonly",width=22).pack(side="left")
        tk.Label(image_row,text="Gamma:").pack(side="left")
        tk.Scale(image_row,from_=.5,to=2.,resolution=.1,orient="horizontal",variable=gamma,length=120).pack(side="left")
        tk.Button(image_row,text="Restaurar",command=lambda:(tone_mode.set("Linear 0–1023"),gamma.set(1.0))).pack(side="left")
    tk.Label(home,text="Sem estabilização: quadro integral, resolução nativa. As opções visuais não alteram a calibração nem os dados IR usados na detecção.",fg="#34495e",wraplength=630).pack()
    tk.Button(home,text="Redefinir referência (se mudar de posição)",command=record_reference).pack(pady=4)
    tk.Checkbutton(home,text="Mostrar guia flutuante na calibração e no teste visual",variable=floating_guide).pack()
    tk.Label(home,textvariable=cam_status,wraplength=630).pack()
    preview_label.pack()
    status=tk.StringVar(value="Selecione a webcam" if linux else "Aguardando celular")
    tk.Label(home,textvariable=status,wraplength=590).pack(pady=12)
    phone_controls=tk.Frame(home)
    if not linux:phone_controls.pack(fill="x")
    tk.Label(phone_controls,text="Código de pareamento: "+receiver.code,font=("Consolas",20)).pack(pady=10)
    tk.Label(phone_controls,text="Escolha USB (ADB) ou Bluetooth (porta COM de saída pareada).\nAbra o modo computador no celular e informe o código.\nF8 = parar globalmente. Modo minimalista: ponteiro real, sem painel sobre outros aplicativos.",justify="left",wraplength=590).pack()
    usb_status=tk.StringVar(value="USB: configuração manual ou pelo botão")
    tk.Label(phone_controls,textvariable=usb_status,wraplength=630).pack(pady=4)
    usb_results=[]
    usb_lock=threading.Lock()
    usb_busy=False
    def setup_usb():
        nonlocal usb_busy
        if source.get()=="Webcam do PC":
            usb_status.set("Selecione usar celular primeiro.");return
        if usb_busy:return
        adb=find_adb()
        if not adb:
            usb_status.set("ADB não encontrado. Instale o Android Platform-Tools oficial e adicione ao PATH ou à pasta platform-tools ao lado do programa.")
            return
        usb_busy=True;usb_status.set("Verificando conexão USB...")
        def work():
            try:
                serial,created=prepare_usb(adb)
                msg="USB preparado. Informe o código no celular."
            except (OSError,RuntimeError,subprocess.SubprocessError) as e:
                msg="USB: "+str(e)
            with usb_lock:usb_results.append(msg)
        threading.Thread(target=work,daemon=True).start()
    tk.Button(phone_controls,text="Preparar conexão USB",command=setup_usb).pack(pady=3)
    bt_status=tk.StringVar(value="Bluetooth: pareie o celular e selecione a porta COM de saída.")
    tk.Label(phone_controls,textvariable=bt_status,wraplength=630).pack(pady=4)
    bt_port=ttk.Combobox(phone_controls,state="readonly",width=20)
    bt_port.pack()
    bridge=None
    bt_events=[]
    bt_lock=threading.Lock()
    bt_generation=0
    def refresh_ports():
        try:
            from serial.tools import list_ports
            ports=sorted(p.device for p in list_ports.comports())
            bt_port["values"]=ports
            if bt_port.get() not in ports:bt_port.set("")
        except (ImportError,OSError) as e:bt_status.set("Portas COM indisponíveis: "+str(e))
    def disconnect_bt():
        nonlocal bridge,bt_generation
        bt_generation+=1
        if bridge is not None:bridge.close();bridge=None
        bt_status.set("Bluetooth desconectado.")
    def connect_bt():
        nonlocal bridge,bt_generation
        if source.get()=="Webcam do PC":
            bt_status.set("Selecione usar celular primeiro.");return
        if receiver.snapshot()[0]:
            bt_status.set("Pare a conexão atual no celular antes de trocar o transporte.");return
        port=bt_port.get()
        if not port:
            bt_status.set("Selecione a porta COM de saída Bluetooth do celular.");return
        disconnect_bt();bt_generation+=1;generation=bt_generation
        def report(msg):
            with bt_lock:bt_events.append((generation,msg))
        bridge=BluetoothBridge(port,receiver.port,report)
        bt_status.set("Abrindo "+port+"...");bridge.start()
    buttons=tk.Frame(phone_controls);buttons.pack(pady=4)
    tk.Button(buttons,text="Atualizar portas COM",command=refresh_ports).pack(side="left")
    tk.Button(buttons,text="Conectar Bluetooth",command=connect_bt).pack(side="left",padx=4)
    tk.Button(buttons,text="Desconectar Bluetooth",command=disconnect_bt).pack(side="left")
    if not linux:refresh_ports()
    canvas=tk.Canvas(root,bg="#101923",highlightthickness=0,cursor="none")
    calibration=None;calibrating=False;active=False;model=None;session=None;lastseq=-1
    calibration_result=None
    mouse=MinimalMouse()
    mouse_mode=tk.StringVar(value='Somente ponteiro — outro aplicativo faz a seleção')
    modes={'Somente ponteiro — outro aplicativo faz a seleção':'cursor','Clique esquerdo por fixação':'left','Clique direito por fixação':'right'}
    if linux:modes={next(iter(modes)):'cursor'}
    tk.Label(home,text='Mouse minimalista — escolha quem controla os cliques').pack(pady=(8,2))
    ttk.Combobox(home,textvariable=mouse_mode,values=list(modes),state='readonly',width=51).pack()
    dwell_time=tk.StringVar(value='1.5')
    row=tk.Frame(home);row.pack(pady=2)
    tk.Label(row,text='Fixação (segundos):').pack(side='left')
    ttk.Combobox(row,textvariable=dwell_time,values=['1','1.5','2','3'],state='readonly',width=6).pack(side='left')
    tk.Label(home,text='Botões físicos continuam funcionando. Se outro app gera cliques, use somente ponteiro.',wraplength=630).pack()
    profiles={"Estável — antitremor (padrão)":"stable","Equilibrado":"balanced","Responsivo — movimentos pequenos":"responsive"}
    stability=tk.StringVar(value=next(iter(profiles)))
    tk.Label(home,text="Estabilização do ponteiro").pack(pady=(8,2))
    ttk.Combobox(home,textvariable=stability,values=list(profiles),state="readonly",width=40).pack()
    filt=CursorFilter()
    def stop():
        nonlocal calibrating,active
        active=False;calibrating=False;filt.reset();mouse.interrupt()
        canvas.pack_forget();root.attributes("-fullscreen",False);root.deiconify()
        shell.pack(fill="both",expand=True);status.set("Pausado. Recalibre ou inicie novamente.")
    def start_calibration():
        nonlocal calibration,calibrating,active,model,session,lastseq,calibration_result
        connected,frame=snapshot()
        local=source.get()=="Webcam do PC" and camera is not None
        if not connected or (not local and not fresh_sample(connected,frame,time.monotonic())):
            status.set("Inicie a câmera e aguarde a conexão.");return
        # Relearn comfortable head pose with the central target already on screen.
        # Invalidate previous session and never reuse the previous gaze model.
        if local:
            camera.reanchor()
            connected,frame=snapshot()
        mouse.interrupt();filt.reset();calibration=Calibration();calibrating=True;active=False;model=None;calibration_result=None;session=frame[0];lastseq=frame[1]
        shell.pack_forget();root.geometry("+0+0");root.attributes("-fullscreen",True)
        canvas.pack(fill="both",expand=True);root.focus_force()
    def enable():
        nonlocal active,mouse,lastseq,filt
        connected,frame=snapshot()
        if active:return
        if model is None or not connected or frame[0]!=session:
            status.set("Calibre novamente antes de controlar o mouse.");return
        if frame[3] is None or time.monotonic()-frame[2]>.35:
            status.set("Alinhe o rosto na câmera antes de iniciar.");return
        mode=modes[mouse_mode.get()]
        if linux and mode!="cursor":
            status.set("Linux alpha: somente ponteiro. Os cliques oculares ainda não foram habilitados.");return
        if mode!="cursor" and not click_quality(calibration_result):
            status.set("Precisão insuficiente para cliques oculares. Use somente ponteiro ou recalibre.");return
        mouse=MinimalMouse(mode,float(dwell_time.get()))
        filt=CursorFilter(profiles[stability.get()]);lastseq=frame[1];active=True
        if preview_only:
            status.set("Laboratório visual ativo — sem injeção de mouse.")
            shell.pack_forget();root.attributes("-fullscreen",True)
            canvas.pack(fill="both",expand=True);root.focus_force()
        else:
            status.set("Mouse minimalista ativo. F8 para parar.")
            root.iconify()
    tk.Button(home,text="1. Calibrar no monitor",command=start_calibration).pack(pady=3)
    tk.Button(home,text="2. Testar ponteiro visual" if preview_only else "2. Iniciar mouse minimalista",command=enable).pack(pady=3)
    tk.Button(home,text="Parar (F8)",command=stop).pack(pady=3)
    root.bind("<Escape>",lambda _:stop());root.bind("<F8>",lambda _:stop())
    last_preview=None
    floating_img=None
    def draw_floating(w,h,target=None):
        if not floating_guide.get() or floating_img is None or not camera or camera.stopped.is_set():return
        if target is None:target=(.15,.85)
        x=w-14 if target[0]<.5 else 14
        y=h-54 if target[1]<.5 else 14
        corner=("s" if target[1]<.5 else "n")+("e" if target[0]<.5 else "w")
        canvas.create_image(x,y,image=floating_img,anchor=corner)
    def tick():
        nonlocal active,model,lastseq,calibrating,usb_busy,calibration_result,last_preview,floating_img
        with usb_lock:
            if usb_results:
                usb_status.set(usb_results.pop(0));usb_busy=False
        with bt_lock:
            while bt_events:
                generation,msg=bt_events.pop(0)
                if generation==bt_generation:bt_status.set(msg)
        if not preview_only and user32.GetAsyncKeyState(0x77)&0x8000 and (active or calibrating):stop()
        if source.get()=="Webcam do PC" and camera and not camera.stopped.is_set():
            camera.preview_options=(stabilize_image.get(),overlay_modes[overlay_mode.get()],mirror_image.get(),tone_modes[tone_mode.get()],gamma.get())
            camera.preview_enabled=(not active and not calibrating) or (floating_guide.get() and (calibrating or preview_only))
            message,preview=camera.display()
            cam_status.set(message)
            if preview is not None and preview is not last_preview:
                last_preview=preview
                img=tk.PhotoImage(data=base64.b64encode(preview).decode("ascii"))
                # Keep native 640×480 IR at 1:1; larger frames fit the UI with integer downsampling.
                factor=max(1,math.ceil(img.width()/680),math.ceil(img.height()/540))
                shown=img if factor==1 else img.subsample(factor,factor)
                preview_label.configure(image=shown);preview_label.image=shown
                small=max(1,math.ceil(img.width()/240),math.ceil(img.height()/180))
                floating_img=img.subsample(small,small)
            elif preview is None:
                last_preview=None;floating_img=None
                preview_label.configure(image="");preview_label.image=None
        else:
            last_preview=None;floating_img=None
        connected,frame=snapshot();sid,seq,received,p=frame
        now=time.monotonic();valid=fresh_sample(connected,frame,now)
        if (calibrating or active) and (not connected or sid!=session):
            stop();model=None;calibration_result=None;status.set("Conexão perdida. Recalibre após reconectar.")
        if calibrating:
            if not valid:calibration.interrupt()
            elif seq!=lastseq:calibration.feed(p,received);lastseq=seq
            canvas.delete("all");w=canvas.winfo_width();h=canvas.winfo_height()
            target=calibration.target
            if target is None:
                stop()
                if calibration.failure:status.set(calibration.failure)
                else:
                    model=calibration.model;calibration_result=calibration.result
                    rms,worst=calibration.result
                    status.set(f"Calibrado: RMS {rms*100:.1f}% | pior {worst*100:.1f}%. "+("Inicie o teste visual." if preview_only else "Clique em iniciar cursor."))
            else:
                draw_floating(w,h,target)
                x,y=target[0]*w,target[1]*h
                center=not calibration.pairs
                radius=24 if center else 14
                canvas.create_oval(x-radius,y-radius,x+radius,y+radius,fill="#ffe05d" if valid else "#ffac59",outline="")
                if center and calibration.countdown:
                    canvas.create_text(x,y,text=str(calibration.countdown),fill="#101923",font=("Segoe UI",20,"bold"))
                else:
                    canvas.create_oval(x-3,y-3,x+3,y+3,fill="#101923",outline="")
                canvas.create_arc(x-radius-7,y-radius-7,x+radius+7,y+radius+7,
                                  start=90,extent=-359.9*calibration.progress,style="arc",outline="#55df98",width=4)
                hint=("Olhe para o centro — mantenha a postura natural" if center else "Olhe para o ponto amarelo") if valid else "Olhe para o alvo; aguardando olhos válidos"
                if valid and not calibration.countdown:hint="Registrando o centro" if center else "Registrando alvo"
                canvas.create_text(w/2,h*.96,text=f"Alvo {len(calibration.pairs)+1}/{len(TARGETS)} — "+hint,fill="white",font=("Segoe UI",14))
        elif active and preview_only:
            canvas.delete("all")
            w,h=canvas.winfo_width(),canvas.winfo_height()
            draw_floating(w,h)
            for tx,ty in TARGETS:
                x,y=tx*w,ty*h
                canvas.create_oval(x-8,y-8,x+8,y+8,outline="#9fb4c3",width=2)
            canvas.create_text(w/2,h*.96,text="Laboratório visual — Esc/F8 para parar • "+("olhe os pontos" if valid else "rastreamento perdido"),fill="white",font=("Segoe UI",14))
            if not valid:
                filt.reset()
            elif seq!=lastseq or filt.p is not None:
                q=project(model,p)
                if all(math.isfinite(v) and -.20<=v<=1.20 for v in q):
                    if seq!=lastseq:
                        lastseq=seq;filt.update(q,received)
                    if filt.p is not None:
                        x,y=filt.p[0]*w,filt.p[1]*h
                        canvas.create_oval(x-12,y-12,x+12,y+12,outline="#ffe05d",width=3)
                        canvas.create_oval(x-3,y-3,x+3,y+3,fill="#ffe05d",outline="")
                else:filt.reset()
        elif active:
            if not valid:
                filt.reset();mouse.interrupt();status.set("Rastreamento pausado — alinhe o rosto na câmera. F8 para parar.")
            elif seq!=lastseq:
                lastseq=seq
                q=project(model,p)
                if all(math.isfinite(v) and -.20<=v<=1.20 for v in q):
                    status.set("Mouse minimalista ativo. F8 para parar.")
                    x,y=filt.update(q,received)
                    if not user32.SetCursorPos(round(x*(width-1)),round(y*(height-1))):
                        stop();status.set("O sistema não aceitou o movimento do cursor.")
                    else:
                        # Do not synthesize a click while another mouse button is held.
                        if any(user32.GetAsyncKeyState(k)&0x8000 for k in (1,2,4)):
                            mouse.interrupt()
                        else:
                            command=mouse.update(q,(x,y),received)
                            if command is not None:
                                still,current=snapshot()
                                if current[:2]==frame[:2] and fresh_sample(still,current,time.monotonic()) and not (user32.GetAsyncKeyState(0x77)&0x8000):
                                    if not send_mouse_click(user32,command):
                                        stop();status.set("Windows recusou o clique. Controle pausado.")
                else:
                    filt.reset();mouse.interrupt()
        root.after(20,tick)
    def close():
        stop();disconnect_bt();
        if camera:camera.close()
        receiver.close()
        if linux and user32 is not None:user32.close()
        root.destroy()
    root.protocol("WM_DELETE_WINDOW",close)
    root.after(20,tick)
    if "--ui-smoke" in sys.argv and preview_only:root.after(300,close)
    root.mainloop()

if __name__=="__main__":
    if "--camera-smoke" in sys.argv:
        # Frozen executable smoke test uses a file marker, no GUI or camera required.
        marker=Path(sys.argv[sys.argv.index("--camera-smoke")+1])
        try:
            smoke();marker.write_text("OK",encoding="utf-8")
        except Exception as e:
            marker.write_text("ERROR: "+str(e),encoding="utf-8")
            raise SystemExit(1)
    else:main()
