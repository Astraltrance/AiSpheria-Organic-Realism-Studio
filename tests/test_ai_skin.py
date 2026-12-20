import unittest
import numpy as np
from organic_realism.ai_skin import skin_from_labels

class TestAiSkin(unittest.TestCase):
    def test_all_skin(self):
        labels=np.array([[0,1,2,3,4,5]],dtype=np.uint8)
        np.testing.assert_array_equal(skin_from_labels(labels),[[0,0,255,255,0,0]])
    def test_face_only(self):
        np.testing.assert_array_equal(skin_from_labels(np.arange(6)[None,:],True),[[0,0,0,255,0,0]])
    def test_invalid_labels(self):
        with self.assertRaises(ValueError):skin_from_labels(np.array([[6]]))
    def test_singleton_channel(self):
        a=np.arange(6,dtype=np.uint8)[None,:]
        for face in (False,True):
            np.testing.assert_array_equal(skin_from_labels(a[...,None],face),skin_from_labels(a,face))
    def test_invalid_multichannel(self):
        with self.assertRaises(ValueError):skin_from_labels(np.zeros((2,2,3),np.uint8))
    def test_invalid_fractional(self):
        with self.assertRaises(ValueError):skin_from_labels(np.array([[2.5]]))
