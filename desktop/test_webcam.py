import unittest
import math
from webcam_capture import extract, Anchor, recovery, face_outline, adaptive_preview, framing_quality, compensated_compatible, Webcam

def points():
    l=[(.5,.3)]*478
    for a,b,t,bt,i,x in [(33,133,159,145,468,.3),(362,263,386,374,473,.6)]:
        l[a]=(x,.3);l[b]=(x+.1,.3);l[t]=(x+.05,.28);l[bt]=(x+.05,.32);l[i]=(x+.06,.305)
    l[1]=(.5,.42)
    return l

class WebcamTests(unittest.TestCase):
    def test_binocular(self):
        gaze,pose,width=extract(points(),1280)
        self.assertAlmostEqual(gaze[0],.1)
        self.assertAlmostEqual(gaze[1],.05)
        self.assertAlmostEqual(width,128)
    def test_invalid(self):
        l=points();l[145]=l[159]
        self.assertIsNone(extract(l,1280))
        self.assertIsNone(extract(points(),100))
        self.assertIsNone(extract([],1280))
        l=points();l[468]=(math.nan,0)
        self.assertIsNone(extract(l,1280))
    def test_anchor_and_recovery(self):
        p=extract(points(),1280)[1];a=Anchor()
        for i in range(7):self.assertFalse(a.update(p,1+i*.1))
        self.assertTrue(a.update(p,1.8))
        moved=((p[0][0]+.25,p[0][1]),*p[1:])
        self.assertFalse(a.update(moved,1.9))
        self.assertIn("direita",recovery(p,moved))
        self.assertFalse(a.update(None,2))
        self.assertFalse(a.update(p,2.1))
        self.assertFalse(a.update(p,2.2))
        self.assertTrue(a.update(p,2.3))
    def test_guide_reference_is_frozen(self):
        l=points();reference=face_outline(l)
        self.assertEqual(len(reference),4)
        original=reference[0][0]
        l[10]=(.9,.9)
        self.assertEqual(reference[0][0],original)
        self.assertNotEqual(face_outline(l)[0][0],original)
        self.assertIsNone(face_outline([]))
    def test_similarity_compensation(self):
        l=points();base=extract(l,1280)
        c,s=math.cos(.14),math.sin(.14)
        changed=[(.5+.06+1.15*(c*(x-.5)-s*(y-.3)),.3+.03+1.15*(s*(x-.5)+c*(y-.3))) for x,y in l]
        other=extract(changed,1280)
        for a,b in zip(base[0],other[0]):self.assertAlmostEqual(a,b,places=9)
        self.assertTrue(compensated_compatible(base[1],other[1]))
        far=((.9,.7),*base[1][1:])
        self.assertFalse(compensated_compatible(base[1],far))
        turned=(*base[1][:3],(.2,.5))
        self.assertFalse(compensated_compatible(base[1],turned))
    def test_framing_accepts_low_face_and_mouth_expression(self):
        l=[(x,y+.22) for x,y in points()]
        l[17]=(.5,.7)
        sample=extract(l,1280)
        self.assertTrue(framing_quality(l,sample,1280,960)[0])
        self.assertFalse(framing_quality(l,extract(l,200),200,150)[0])
        edge=[(x+.5,y) for x,y in l]
        self.assertFalse(framing_quality(edge,extract(edge,1280),1280,960)[0])
    def test_adaptive_preview_shape_and_visibility(self):
        import numpy as np
        frame=np.zeros((480,640,3),dtype=np.uint8)
        image=adaptive_preview(frame,points(),True,64)
        self.assertEqual(image.shape,(360,480,3))
        self.assertGreater(int(image.sum()),0)
        self.assertEqual(adaptive_preview(frame,[],False).shape,(360,480,3))
    def test_original_preview_exact_pixels(self):
        import numpy as np
        frame=np.arange(120*160*3,dtype=np.uint8).reshape(120,160,3)
        result=adaptive_preview(frame,points(),True,64,stabilize=False,overlay="none",mirror=False)
        self.assertTrue(np.array_equal(result,frame))
        flipped=adaptive_preview(frame,points(),True,64,stabilize=False,overlay="none",mirror=True)
        self.assertTrue(np.array_equal(flipped,frame[:,::-1]))
        self.assertTrue(np.array_equal(adaptive_preview(frame,[],False,stabilize=False,overlay="none",mirror=False),frame))
    def test_four_preview_combinations(self):
        import numpy as np
        frame=np.zeros((480,640,3),dtype=np.uint8)
        for stable in (False,True):
            for overlay in ("none","eyes","face"):
                image=adaptive_preview(frame,points(),True,64,stabilize=stable,overlay=overlay,mirror=False)
                self.assertEqual(image.shape,(360,480,3) if stable else frame.shape)
                if overlay=="none" and not stable:self.assertFalse(image.any())
                if overlay!="none":self.assertGreater(int(image.sum()),0)
    def test_reanchor_invalidates_previous_sample(self):
        cam=Webcam(0,640,480,"V4L2")
        cam.publish((.1,.1),1,"old")
        session=cam.snapshot()[1][0]
        cam.reanchor()
        self.assertEqual(cam.snapshot()[1][0],session+1)
        self.assertIsNone(cam.snapshot()[1][3])
        cam.publish((.1,.1),2,"old pending")
        self.assertIsNone(cam.snapshot()[1][3])
    def test_anchor_gap(self):
        p=extract(points(),1280)[1];a=Anchor()
        a.update(p,1);a.update(p,1.2)
        self.assertFalse(a.update(p,2))
        self.assertIsNone(a.ref)

if __name__=="__main__":unittest.main()
