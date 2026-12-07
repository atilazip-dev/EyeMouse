import unittest
import math
from webcam_capture import extract, Anchor, recovery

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
    def test_anchor_gap(self):
        p=extract(points(),1280)[1];a=Anchor()
        a.update(p,1);a.update(p,1.2)
        self.assertFalse(a.update(p,2))
        self.assertIsNone(a.ref)

if __name__=="__main__":unittest.main()
