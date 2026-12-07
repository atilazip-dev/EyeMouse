import unittest
import numpy as np
import cv2
from infrared import normalize_ir, pupil_candidate, refine_eyes

def artificial_eye():
    raw=np.full((90,140),900,dtype=np.uint16)
    poly=np.array([(28,45),(38,30),(57,23),(78,23),(100,30),(112,45),(100,60),(78,67),(57,67),(38,60)],np.int32)
    cv2.fillPoly(raw,[poly],680)
    cv2.circle(raw,(73,44),10,110,-1)
    cv2.circle(raw,(76,41),2,1023,-1)
    return raw,poly

class InfraredTests(unittest.TestCase):
    def test_normalize_native16(self):
        a=np.arange(1024,dtype=np.uint16).reshape(32,32)
        b=normalize_ir(a)
        self.assertEqual(b.dtype,np.uint8)
        self.assertEqual(int(b.min()),0)
        self.assertEqual(int(b.max()),255)
    def test_uniform_rejected(self):
        raw,poly=artificial_eye()
        raw[:]=800
        self.assertIsNone(pupil_candidate(raw,poly))
        self.assertFalse(normalize_ir(raw).any())
    def test_dark_center_with_glint(self):
        raw,poly=artificial_eye()
        result=pupil_candidate(raw,poly,(71,44))
        self.assertIsNotNone(result)
        self.assertLess(np.linalg.norm(np.array(result)-[73,44]),3)
    def test_low_contrast_rejected(self):
        raw,poly=artificial_eye()
        raw[:]=700
        cv2.circle(raw,(73,44),10,698,-1)
        self.assertIsNone(pupil_candidate(raw,poly))
    def test_outside_sensor_rejected(self):
        raw,poly=artificial_eye()
        self.assertIsNone(pupil_candidate(raw,poly-100))
        self.assertIsNone(refine_eyes(raw,[],()))
