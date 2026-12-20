import unittest
from unittest.mock import patch
import numpy as np
from organic_realism.skin import detect_skin
from organic_realism import Engine, Settings

class Detector:
    def __init__(self, faces): self.faces=faces
    def empty(self): return False
    def detectMultiScale(self,*a,**kw): return self.faces

class SkinTest(unittest.TestCase):
    def test_no_face(self):
        rgb=np.full((120,180,3),160,np.uint8)
        mask,n=detect_skin(rgb)
        self.assertEqual(n,0); self.assertFalse(mask.any())
    def test_face_geometry(self):
        rgb=np.full((200,200,3),(195,142,115),np.uint8)
        with patch('organic_realism.skin.cv2.CascadeClassifier',return_value=Detector([(50,40,100,100)])):
            mask,n=detect_skin(rgb)
        self.assertEqual(n,1); self.assertGreater(mask[100,80],.8); self.assertLess(mask[80,80],.2); self.assertLess(mask[120,100],.2); self.assertEqual(mask[0,0],0)
        x=rgb.astype(np.float32)/255
        out=Engine(x).render(Settings(0,4,100,0,0),mask)
        np.testing.assert_array_equal(out[0,0],x[0,0]); self.assertLess(out[100,80,0],x[100,80,0])
