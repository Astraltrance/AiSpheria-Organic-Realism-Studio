import unittest
from unittest.mock import patch
import numpy as np
from PIL import Image
from organic_realism import anatomy, ai_skin
from organic_realism.batch import BatchOptions, mask_for
from organic_realism.engine import PRESETS


def face():
    points=np.full((478,2),.5)
    theta=np.linspace(0,2*np.pi,len(anatomy.OVAL),endpoint=False)
    points[anatomy.OVAL]=np.stack((.5+.43*np.sin(theta),.5-.46*np.cos(theta)),axis=1)
    for indices,center in zip(anatomy.FEATURES,[(.3,.4),(.7,.4),(.3,.3),(.7,.3),(.5,.7)]):
        points[indices]=center
    return points


class Mapping(unittest.TestCase):
    def setUp(self):
        self.labels=np.full((200,200),3,'uint8')

    def test_hair_body_and_features(self):
        self.labels[95:106,60:80]=1
        self.labels[95:106,120:140]=2
        mask=anatomy.build_masks(self.labels,[face()])['Protected face']
        for x,y in [(60,80),(140,80),(60,60),(140,60),(100,140),(70,100),(130,100),(5,5)]:
            self.assertEqual(mask[y,x],0)
        self.assertEqual(mask[100,100],255)
        self.assertTrue(((mask>0)&(mask<255)).any())

    def test_no_landmarks_or_invalid(self):
        for faces in ([],[np.zeros((4,2))],[np.full((478,2),np.nan)],[np.zeros((478,2))]):
            masks=anatomy.build_masks(self.labels,faces)
            self.assertTrue(all(not m.any() for m in masks.values()))

    def test_two_faces(self):
        masks=anatomy.build_masks(self.labels,[face()*.5,face()*.5+.5])
        self.assertEqual(masks['Protected face'][50,50],255)
        self.assertEqual(masks['Protected face'][150,150],255)

    def test_batch_refuses_missing_region(self):
        options=BatchOptions(PRESETS['Neutral'],'Cheeks')
        image=Image.new('RGB',(640,480))
        with patch.object(ai_skin,'map_faces',return_value=({'Cheeks':self.labels*0},'CPU')):
            with self.assertRaisesRegex(ValueError,'No mapped skin'):
                mask_for(image,options)

    def test_bad_download_preserves_model(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as d, patch.object(ai_skin,'FACE_MODEL',Path(d)/'model.task'), patch.object(
                ai_skin,'MODEL',Path(d)/'skin'), patch('urllib.request.urlopen') as request:
            ai_skin.FACE_MODEL.write_bytes(b'old')
            request.return_value.__enter__.return_value.read.return_value=b'wrong'
            with self.assertRaisesRegex(RuntimeError,'checksum'):
                ai_skin.install_face_model()
            self.assertEqual(ai_skin.FACE_MODEL.read_bytes(),b'old')
