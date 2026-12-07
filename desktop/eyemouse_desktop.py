"""EyeMouse Desktop experimental receiver. USB/ADB and Bluetooth SPP loopback, no images or clicks."""
import ctypes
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
    def __init__(self):
        self.pairs=[];self.samples=[];self.since=None;self.last_sample=None
        self.model=None;self.result=None;self.failure=None
    @property
    def target(self):
        return TARGETS[len(self.pairs)] if len(self.pairs)<len(TARGETS) and not self.failure else None
    def interrupt(self):
        self.samples=[];self.since=None;self.last_sample=None
    def feed(self,p,now):
        if self.target is None:return
        if p is None:self.interrupt();return
        if self.last_sample is not None and (now<=self.last_sample or now-self.last_sample>.35):
            self.interrupt()
        self.last_sample=now
        if self.since is None:self.since=now
        elapsed=now-self.since
        if elapsed>=.65:self.samples.append(p)
        if elapsed>8:
            self.failure="Poucas amostras; tente novamente.";return
        if elapsed<1.8 or len(self.samples)<8:return
        m=tuple(statistics.median(q[i] for q in self.samples) for i in range(2))
        if statistics.median(math.dist(m,q) for q in self.samples)>.025:
            self.interrupt();return
        self.pairs.append((m,self.target));self.interrupt()
        if len(self.pairs)==len(TRAIN):
            try:self.model=fit(self.pairs)
            except ValueError as e:self.failure=str(e)
        if len(self.pairs)==len(TARGETS):
            self.result=quality(self.model,self.pairs[len(TRAIN):])
            if self.result[0]>.12 or self.result[1]>.19:
                self.failure="Precisão insuficiente; tente recalibrar."

class CursorFilter:
    def __init__(self):self.reset()
    def reset(self):self.p=None;self.t=None
    def update(self,p,t):
        p=tuple(max(0.,min(1.,x)) for x in p)
        if self.p is None or t<=self.t or t-self.t>.25:
            self.p=p
        else:
            d=math.dist(p,self.p)
            tau=.32 if d<.035 else .15 if d<.12 else .055
            alpha=1-math.exp(-(t-self.t)/tau)
            self.p=tuple(a+(b-a)*alpha for a,b in zip(self.p,p))
        self.t=t
        return self.p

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
    if sys.platform!="win32":
        raise SystemExit("O controle do mouse desta versão experimental exige Windows.")
    import tkinter as tk
    from tkinter import ttk
    user32=ctypes.windll.user32
    try:ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except (AttributeError,OSError):
        try:user32.SetProcessDPIAware()
        except (AttributeError,OSError):pass
    width,height=user32.GetSystemMetrics(0),user32.GetSystemMetrics(1)
    root=tk.Tk();root.title("EyeMouse Desktop — experimental")
    root.geometry("720x660+40+40")
    try: receiver=Receiver()
    except OSError as e:
        from tkinter import messagebox
        messagebox.showerror("EyeMouse","Não foi possível abrir a porta local: "+str(e))
        root.destroy();return
    home=tk.Frame(root,padx=18,pady=18)
    home.pack(fill="both",expand=True)
    tk.Label(home,text="EyeMouse Desktop",font=("Segoe UI",20,"bold")).pack()
    tk.Label(home,text="Código de pareamento: "+receiver.code,font=("Consolas",20)).pack(pady=10)
    tk.Label(home,text="Escolha USB (ADB) ou Bluetooth (porta COM de saída pareada).\nAbra o modo computador no celular e informe o código.\nF8 = parar globalmente. Esta versão move o cursor, sem cliques.",justify="left",wraplength=590).pack()
    status=tk.StringVar(value="Aguardando celular")
    tk.Label(home,textvariable=status,wraplength=590).pack(pady=12)
    usb_status=tk.StringVar(value="USB: configuração manual ou pelo botão")
    tk.Label(home,textvariable=usb_status,wraplength=630).pack(pady=4)
    usb_results=[]
    usb_lock=threading.Lock()
    usb_busy=False
    def setup_usb():
        nonlocal usb_busy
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
    tk.Button(home,text="Preparar conexão USB",command=setup_usb).pack(pady=3)
    bt_status=tk.StringVar(value="Bluetooth: pareie o celular e selecione a porta COM de saída.")
    tk.Label(home,textvariable=bt_status,wraplength=630).pack(pady=4)
    bt_port=ttk.Combobox(home,state="readonly",width=20)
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
    buttons=tk.Frame(home);buttons.pack(pady=4)
    tk.Button(buttons,text="Atualizar portas COM",command=refresh_ports).pack(side="left")
    tk.Button(buttons,text="Conectar Bluetooth",command=connect_bt).pack(side="left",padx=4)
    tk.Button(buttons,text="Desconectar Bluetooth",command=disconnect_bt).pack(side="left")
    refresh_ports()
    canvas=tk.Canvas(root,bg="#101923",highlightthickness=0,cursor="none")
    calibration=None;calibrating=False;active=False;model=None;session=None;lastseq=-1
    filt=CursorFilter()
    def stop():
        nonlocal calibrating,active
        active=False;calibrating=False;filt.reset()
        canvas.pack_forget();root.attributes("-fullscreen",False)
        home.pack(fill="both",expand=True);status.set("Pausado. Recalibre ou inicie novamente.")
    def start_calibration():
        nonlocal calibration,calibrating,active,model,session,lastseq
        connected,frame=receiver.snapshot()
        if not connected or frame[3] is None or time.monotonic()-frame[2]>.35:
            status.set("Alinhe o rosto no celular e aguarde a conexão.");return
        calibration=Calibration();calibrating=True;active=False;model=None;session=frame[0];lastseq=-1
        home.pack_forget();root.geometry("+0+0");root.attributes("-fullscreen",True)
        canvas.pack(fill="both",expand=True);root.focus_force()
    def enable():
        nonlocal active
        connected,frame=receiver.snapshot()
        if model is None or not connected or frame[0]!=session:
            status.set("Calibre novamente antes de controlar o mouse.");return
        if frame[3] is None or time.monotonic()-frame[2]>.35:
            status.set("Alinhe o rosto no celular antes de iniciar.");return
        filt.reset();active=True;status.set("Cursor ativo. F8 para parar.")
    tk.Button(home,text="1. Calibrar no monitor",command=start_calibration).pack(pady=3)
    tk.Button(home,text="2. Iniciar cursor",command=enable).pack(pady=3)
    tk.Button(home,text="Parar (F8)",command=stop).pack(pady=3)
    root.bind("<Escape>",lambda _:stop());root.bind("<F8>",lambda _:stop())
    def tick():
        nonlocal active,model,lastseq,calibrating,usb_busy
        with usb_lock:
            if usb_results:
                usb_status.set(usb_results.pop(0));usb_busy=False
        with bt_lock:
            while bt_events:
                generation,msg=bt_events.pop(0)
                if generation==bt_generation:bt_status.set(msg)
        if user32.GetAsyncKeyState(0x77)&0x8000 and (active or calibrating):stop()
        connected,frame=receiver.snapshot();sid,seq,received,p=frame
        now=time.monotonic();valid=fresh_sample(connected,frame,now)
        if (calibrating or active) and (not connected or sid!=session):
            stop();model=None;status.set("Conexão perdida. Recalibre após reconectar.")
        if calibrating:
            if not valid:calibration.interrupt()
            elif seq!=lastseq:calibration.feed(p,received);lastseq=seq
            canvas.delete("all");w=canvas.winfo_width();h=canvas.winfo_height()
            target=calibration.target
            if target is None:
                stop()
                if calibration.failure:status.set(calibration.failure)
                else:
                    model=calibration.model
                    rms,worst=calibration.result
                    status.set(f"Calibrado: RMS {rms*100:.1f}% | pior {worst*100:.1f}%. Clique em iniciar cursor.")
            else:
                x,y=target[0]*w,target[1]*h
                canvas.create_oval(x-12,y-12,x+12,y+12,fill="#ffe05d",outline="")
                canvas.create_oval(x-3,y-3,x+3,y+3,fill="#101923",outline="")
                canvas.create_text(w/2,h*.96,text=f"Alvo {len(calibration.pairs)+1}/{len(TARGETS)} — "+("olhe para o ponto amarelo" if valid else "alinhe o rosto no celular"),fill="white",font=("Segoe UI",14))
        elif active:
            if not valid:
                filt.reset();status.set("Rastreamento pausado — alinhe o rosto no celular. F8 para parar.")
            elif seq!=lastseq:
                lastseq=seq
                q=project(model,p)
                if all(math.isfinite(v) and -.20<=v<=1.20 for v in q):
                    status.set("Cursor ativo. F8 para parar.")
                    x,y=filt.update(q,received)
                    if not user32.SetCursorPos(round(x*(width-1)),round(y*(height-1))):
                        stop();status.set("O Windows não aceitou o movimento do cursor.")
                else:filt.reset()
        root.after(20,tick)
    def close():
        stop();disconnect_bt();receiver.close();root.destroy()
    root.protocol("WM_DELETE_WINDOW",close)
    root.after(20,tick);root.mainloop()

if __name__=="__main__":main()
