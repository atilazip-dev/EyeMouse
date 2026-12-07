import json
import math
import socket
import threading
import queue
import time
import unittest
from subprocess import CompletedProcess
from eyemouse_desktop import Calibration, CursorFilter, Receiver, TARGETS, fit, fit_centered, parse_sample, project, fresh_sample, prepare_usb, select_usb_device, serial_line, BluetoothBridge, MinimalMouse, click_quality, send_mouse_click

def wait_until(predicate, timeout=2):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        if predicate():return
        time.sleep(.01)
    raise AssertionError("timed out")

class DesktopTests(unittest.TestCase):
    def test_samples(self):
        self.assertEqual(parse_sample({"valid":True,"x":.12,"y":-.1}),(.12,-.1))
        for bad in (None,[],{"valid":False,"x":0,"y":0},{"valid":True,"x":True,"y":0},
                    {"valid":True,"x":math.nan,"y":0},{"valid":True,"x":1,"y":0}):
            self.assertIsNone(parse_sample(bad))
    def test_calibration(self):
        cal=Calibration()
        for i,(x,y) in enumerate(TARGETS):
            for j in range(60):
                cal.feed(((x-.5)*.2,(y-.5)*.16),i*6+j*.1)
                if len(cal.pairs)>i:break
            self.assertEqual(len(cal.pairs),i+1)
        self.assertIsNone(cal.failure)
        self.assertIsNone(cal.target)
        self.assertLess(cal.result[0],1e-8)
        self.assertAlmostEqual(project(cal.model,(.06,-.032))[0],.8)
    def test_center_countdown_and_offset(self):
        cal=Calibration()
        self.assertEqual(cal.target,(.5,.5))
        self.assertEqual(cal.countdown,3)
        for j in range(30):cal.feed((-.2,.1),j*.1)
        self.assertFalse(cal.samples)
        self.assertFalse(cal.pairs)
        self.assertEqual(cal.countdown,1)
        for j in range(30,45):cal.feed((.08,-.04),j*.1)
        self.assertEqual(cal.pairs,[((.08,-.04),(.5,.5))])
        self.assertEqual(cal.target,TARGETS[1])
    def test_centered_mapping_for_skewed_camera(self):
        center=(.09,-.06)
        def sample(x,y):
            dx,dy=x-.5,y-.5
            return (center[0]+.16*dx+.05*dy,center[1]-.04*dx+.12*dy)
        pairs=[(sample(x,y),(x,y)) for x,y in TARGETS[:9]]
        model=fit_centered(pairs)
        for x,y in TARGETS:
            q=project(model,sample(x,y))
            self.assertAlmostEqual(q[0],x,places=9)
            self.assertAlmostEqual(q[1],y,places=9)
        noisy=pairs[:]
        noisy[1]=((noisy[1][0][0]+.01,noisy[1][0][1]),noisy[1][1])
        self.assertLess(math.dist(project(fit_centered(noisy),center),(.5,.5)),1e-12)
        with self.assertRaises(ValueError):fit_centered([(center,t) for t in TARGETS[:9]])
    def test_center_countdown_restarts_after_loss(self):
        cal=Calibration()
        for j in range(25):cal.feed((.08,-.04),j*.1)
        cal.interrupt()
        self.assertEqual(cal.countdown,3)
        cal.feed((.08,-.04),5)
        self.assertEqual(cal.countdown,3)
        self.assertFalse(cal.samples)
    def test_gap_restarts_calibration_window(self):
        cal=Calibration()
        for j in range(12):cal.feed((.01,.02),j*.1)
        cal.feed((.01,.02),3.0)
        self.assertEqual(cal.since,3.0)
        self.assertEqual(cal.samples,[])
        self.assertEqual(len(cal.pairs),0)
    def test_degenerate_calibration(self):
        with self.assertRaises(ValueError):fit([((0,0),p) for p in TARGETS])
    def test_filter(self):
        f=CursorFilter()
        self.assertEqual(f.update((.5,.5),1),(.5,.5))
        self.assertEqual(f.update((.52,.5),1.03),(.5,.5))
        f.reset()
        self.assertEqual(f.update((1.2,-.1),2),(1,0))
    def test_filter_jitter_and_spike(self):
        f=CursorFilter();p=(.5,.5);f.update(p,1)
        for i in range(1,101):
            self.assertEqual(f.update((.5+(.035 if i%2 else -.035),.5),1+i*.04),p)
        self.assertEqual(f.update((.99,.99),5.04),p)
        self.assertEqual(f.update(p,5.08),p)
    def test_filter_sustained_movement(self):
        f=CursorFilter();p=(.5,.5);q=(.9,.5);f.update(p,1)
        self.assertEqual(f.update(q,1.04),p)
        self.assertEqual(f.update(q,1.08),p)
        self.assertGreater(f.update(q,1.12)[0],.5)
        for i in range(4,26):result=f.update(q,1+i*.04)
        self.assertLessEqual(math.dist(result,q),.025)
    def test_filter_profiles_and_gap(self):
        p=(.5,.5);q=(.53,.5);stable=CursorFilter();fast=CursorFilter("responsive")
        stable.update(p,1);fast.update(p,1)
        for i in range(1,21):
            self.assertEqual(stable.update(q,1+i*.04),p)
            result=fast.update(q,1+i*.04)
        self.assertGreater(result[0],.52)
        self.assertEqual(fast.update((.2,.3),3),(.2,.3))
    def test_fresh_sample(self):
        frame=(1,1,10.,(.1,.1))
        self.assertTrue(fresh_sample(True,frame,10.2))
        self.assertFalse(fresh_sample(True,frame,10.36))
        self.assertFalse(fresh_sample(True,frame,9.9))
        self.assertFalse(fresh_sample(False,frame,10.2))
        self.assertFalse(fresh_sample(True,(1,2,10.,None),10.2))
    def test_usb_selection(self):
        self.assertEqual(select_usb_device("List of devices attached\nABC123 device\nemulator-5554 device\n192.168.0.2:5555 device\n"),"ABC123")
        for listing in ("", "A unauthorized\n", "A device\nB device\n"):
            with self.assertRaises(RuntimeError):select_usb_device(listing)
    def test_usb_mapping_no_overwrite(self):
        def fake(existing):
            calls=[]
            def run(args,**kwargs):
                calls.append(args)
                output="List of devices attached\nABC device\n" if args[-1]=="devices" else existing if args[-1]=="--list" else ""
                return CompletedProcess(args,0,output,"")
            return calls,run
        calls,run=fake("")
        self.assertEqual(prepare_usb("adb",run),("ABC",True))
        self.assertEqual(calls[-1],["adb","-s","ABC","reverse","--no-rebind","tcp:8765","tcp:8765"])
        calls,run=fake("UsbFfs tcp:8765 tcp:8765")
        self.assertEqual(prepare_usb("adb",run),("ABC",False))
        self.assertEqual(len(calls),2)
        calls,run=fake("UsbFfs tcp:8765 tcp:9000")
        with self.assertRaises(RuntimeError):prepare_usb("adb",run)
        self.assertEqual(len(calls),2)
    def test_serial_line_bounded(self):
        class Port:
            def __init__(self,data):self.data=bytearray(data)
            def read(self,n):
                b=bytes(self.data[:n]);del self.data[:n];return b
        stop=threading.Event()
        self.assertEqual(serial_line(Port(b'{"valid":false}\n'),time.monotonic()+1,stop),b'{"valid":false}\n')
        with self.assertRaises(ValueError):serial_line(Port(b"x"*257+b"\n"),time.monotonic()+1,stop)
        stop.set()
        with self.assertRaises(TimeoutError):serial_line(Port(b""),time.monotonic()+1,stop)
    def test_bluetooth_bridge_auth_and_samples(self):
        class FakeSerial:
            def __init__(self):
                self.q=queue.Queue();self.sent=queue.Queue();self.closed=False
            def __enter__(self):return self
            def __exit__(self,*args):self.close()
            def feed(self,data):
                for b in data:self.q.put(bytes([b]))
            def read(self,n):
                if self.closed:raise OSError("closed")
                try:return self.q.get(timeout=.01)
                except queue.Empty:return b""
            def write(self,data):self.sent.put(data);return len(data)
            def flush(self):pass
            def close(self):self.closed=True
        r=Receiver(0);bridge=None
        try:
            bad=FakeSerial();bad.feed(b'{"v":1,"token":"wrong"}\n')
            bridge=BluetoothBridge("COM9",r.port,lambda msg:None,lambda *a,**k:bad)
            bridge.start();bridge.thread.join(timeout=3)
            self.assertFalse(bridge.thread.is_alive());self.assertFalse(r.snapshot()[0])
            self.assertTrue(bad.sent.empty())
            good=FakeSerial();good.feed((json.dumps({"v":1,"token":r.code})+"\n").encode())
            bridge=BluetoothBridge("COM9",r.port,lambda msg:None,lambda *a,**k:good)
            bridge.start();self.assertEqual(good.sent.get(timeout=3),b"OK\n")
            good.feed(b'{"valid":true,"x":0.12,"y":-0.1}\n')
            wait_until(lambda:r.snapshot()[1][3]==(.12,-.1))
            good.feed(b'{"valid":false}\n')
            wait_until(lambda:r.snapshot()[1][3] is None)
            bridge.close();bridge.thread.join(timeout=2)
            wait_until(lambda:not r.snapshot()[0])
        finally:
            if bridge:bridge.close()
            r.close()
    def test_minimal_cursor_never_clicks(self):
        m=MinimalMouse()
        for i in range(100):
            self.assertIsNone(m.update((.5,.5),(.5,.5),i*.1))
    def test_dwell_buttons_and_rearm(self):
        for mode in ("left","right"):
            m=MinimalMouse(mode,1.)
            p=(.5,.5)
            actions=[m.update(p,p,i*.125) for i in range(25)]
            self.assertEqual(actions.count(mode),1)
            m.interrupt()
            self.assertTrue(all(m.update(p,p,4+i*.125) is None for i in range(20)))
            q=(.8,.7)
            actions=[m.update(q,q,7+i*.125) for i in range(20)]
            self.assertEqual(actions.count(mode),1)
    def test_dwell_rejects_gaps_invalid_and_motion(self):
        m=MinimalMouse("left",1.)
        p=(.5,.5)
        for i in range(8):self.assertIsNone(m.update(p,p,i*.1))
        self.assertIsNone(m.update(p,p,1.3))
        self.assertIsNone(m.update(None,None,1.4))
        for i in range(20):self.assertIsNone(m.update((.8,.5),p,1.5+i*.1))
        for i in range(15):self.assertIsNone(m.update((1.01,.5),p,4+i*.1))
    def test_click_quality_gate(self):
        self.assertTrue(click_quality((.06,.1)))
        for q in (None,(.061,.09),(.04,.11),(math.nan,.1),(-.1,.01)):
            self.assertFalse(click_quality(q))
    def test_windows_button_pairs(self):
        class Fake:
            def __init__(self,results):self.results=iter(results);self.events=[]
            def SendInput(self,count,events,size):
                self.events.append([events[i].mi.dwFlags for i in range(count)])
                return next(self.results)
        for mode,flags in (("left",[2,4]),("right",[8,16])):
            f=Fake([2]);self.assertTrue(send_mouse_click(f,mode));self.assertEqual(f.events,[flags])
            f=Fake([1,1]);self.assertFalse(send_mouse_click(f,mode));self.assertEqual(f.events,[flags,[flags[1]]])
        f=Fake([]);self.assertFalse(send_mouse_click(f,"invalid"))
        self.assertEqual(f.events,[])
    def test_auth_and_disconnect(self):
        r=Receiver(0)
        try:
            self.assertEqual(r.listener.getsockname()[0],"127.0.0.1")
            with socket.create_connection(("127.0.0.1",r.port),timeout=2) as bad:
                bad.sendall(b'{"v":1,"token":"incorrect"}\n')
                self.assertEqual(bad.recv(16),b"")
            with socket.create_connection(("127.0.0.1",r.port),timeout=2) as good:
                good.sendall((json.dumps({"v":1,"token":r.code})+"\n").encode())
                self.assertEqual(good.makefile("rb").readline(),b"OK\n")
                good.sendall(b'{"valid":true,"x":0.1,"y":-0.1}\n')
                wait_until(lambda:r.snapshot()[1][3]==(.1,-.1))
                good.sendall(b'{"valid":false}\n')
                wait_until(lambda:r.snapshot()[1][3] is None)
            wait_until(lambda:not r.snapshot()[0])
            self.assertIsNone(r.snapshot()[1][3])
        finally:r.close()

if __name__=="__main__":unittest.main()
