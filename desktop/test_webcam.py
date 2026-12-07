import unittest
import math
from webcam_capture import extract, Anchor, recovery, face_outline, template_outline, draw_guide, Webcam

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
        moved=((p[0][0]+.15,p[0][1]),*p[1:])
        self.assertFalse(a.update(moved,1.9))
        self.assertIn("direita",recovery(p,moved))
        self.assertFalse(a.update(None,2))
        self.assertTrue(a.update(p,2.1))
    def test_guide_reference_is_frozen(self):
        l=points();reference=face_outline(l)
        self.assertEqual(len(reference),4)
        original=reference[0][0]
        l[10]=(.9,.9)
        self.assertEqual(reference[0][0],original)
        self.assertNotEqual(face_outline(l)[0][0],original)
        self.assertIsNone(face_outline([]))
    def test_lower_template(self):
        normal=template_outline(.75);low=template_outline(.75,True)
        self.assertGreater(low[1][0][1],normal[1][0][1])
        self.assertTrue(all(0<=x<=1 and 0<=y<=.75 for group in low for x,y in group))
    def test_guide_visible_without_detection(self):
        import numpy as np
        frame=np.zeros((480,640,3),dtype=np.uint8)
        image=draw_guide(frame,[],None,False,True)
        self.assertEqual(image.shape,(480,640,3))
        self.assertGreater(int(image.sum()),0)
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
