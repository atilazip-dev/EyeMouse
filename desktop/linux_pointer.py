"""X11-only pointer backend; no elevated privileges or synthetic clicks."""
import os
import sys
import subprocess

def check_session():
    if sys.platform!="linux":raise RuntimeError("Backend Linux exclusivo")
    if os.environ.get("XDG_SESSION_TYPE","").lower()!="x11" or os.environ.get("WAYLAND_DISPLAY"):
        raise RuntimeError("Entre na sessão Ubuntu on Xorg. Wayland não é suportado nesta versão.")
    if not os.environ.get("DISPLAY"):raise RuntimeError("Sessão gráfica X11 não encontrada")
    if "microsoft" in os.uname().release.lower():
        raise RuntimeError("WSL não controla o ponteiro global do Windows. Use a versão Windows no host.")

class X11Pointer:
    def __init__(self):
        check_session()
        from Xlib import display,XK
        self.d=display.Display()
        self.root=self.d.screen().root
        self.width=self.d.screen().width_in_pixels
        self.height=self.d.screen().height_in_pixels
        try:
            monitors=subprocess.check_output(["xrandr","--listactivemonitors"],text=True,timeout=3).splitlines()
            if not monitors or monitors[0].strip()!="Monitors: 1":
                raise RuntimeError("Use apenas um monitor ativo nesta versão experimental.")
            self.key=self.d.keysym_to_keycode(XK.string_to_keysym("F8"))
            if not self.key:raise RuntimeError("Tecla F8 indisponível")
        except Exception:
            self.d.close();raise
    def GetSystemMetrics(self,index):return (self.width,self.height)[index]
    def GetAsyncKeyState(self,key):
        from Xlib import X
        if key==0x77:
            mask=self.d.query_keymap()
            return 0x8000 if mask[self.key//8]&(1<<(self.key%8)) else 0
        masks={1:X.Button1Mask,2:X.Button3Mask,4:X.Button2Mask}
        return 0x8000 if self.root.query_pointer().mask&masks.get(key,0) else 0
    def SetCursorPos(self,x,y):
        if not (0<=x<self.width and 0<=y<self.height):return False
        self.root.warp_pointer(x,y);self.d.sync();return True
    def close(self):self.d.close()
