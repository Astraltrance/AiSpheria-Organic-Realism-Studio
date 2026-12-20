import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from threading import Event
from unittest.mock import patch
from PIL import Image
from organic_realism.batch import run, BatchOptions, discover
from organic_realism import PRESETS

class BatchTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.src=Path(self.tmp.name)/'in';self.src.mkdir();self.out=Path(self.tmp.name)/'out'
        self.p=self.src/'portrait.png';Image.new('RGB',(64,64),'tan').save(self.p)
    def test_no_overwrite(self):
        before=self.p.read_bytes();opts=BatchOptions(PRESETS['Neutral'],'Global')
        a,_,_=run(self.src,self.out,opts);b,_,_=run(self.src,self.out,opts)
        for result in (a,b):
            self.assertEqual(len(result),1)
            self.assertEqual(result[0].status,'saved')
            with Image.open(result[0].output) as actual, Image.open(self.p) as expected:
                self.assertEqual(actual.size,expected.size)
                self.assertEqual(actual.tobytes(),expected.tobytes())
        self.assertNotEqual(a[0].output,b[0].output);self.assertEqual(self.p.read_bytes(),before)
        self.assertEqual(Image.open(a[0].output).tobytes(),Image.open(self.p).tobytes())
    def test_bad_image_continues(self):
        (self.src/'a.png').write_text('bad'); rows,total,_=run(self.src,self.out,BatchOptions(PRESETS['Neutral'],'Global'))
        self.assertEqual(total,2);self.assertEqual([r.status for r in rows],['failed','saved'])
    def test_cancel(self):
        Image.new('RGB',(64,64)).save(self.src/'z.png');cancel=Event()
        rows,total,stopped=run(self.src,self.out,BatchOptions(PRESETS['Neutral'],'Global'),cancel,lambda e:cancel.set() if e[0]=='result' else None)
        self.assertEqual((len(rows),total,stopped),(1,2,True))
    def test_empty_mask_fails(self):
        with patch('organic_realism.batch.ai_skin.ready',return_value=True),patch('organic_realism.batch.ai_skin.detect',return_value=(Image.new('L',(64,64)), 'CPU')):
            rows,_,_=run(self.src,self.out,BatchOptions(PRESETS['Extreme']))
        self.assertEqual(rows[0].status,'failed');self.assertFalse(list(self.out.glob('*.png')))
    def test_locality(self):
        m=Image.new('L',(64,64));m.paste(255,(0,0,32,64))
        from dataclasses import replace
        with patch('organic_realism.batch.ai_skin.ready',return_value=True),patch('organic_realism.batch.ai_skin.detect',return_value=(m,'CPU')) as detect:
            rows,_,_=run(self.src,self.out,BatchOptions(replace(PRESETS['Extreme'],grain=0)))
        self.assertEqual(detect.call_count,1);out=Image.open(rows[0].output);original=Image.open(self.p);self.assertEqual(out.getpixel((50,30)),original.getpixel((50,30)));self.assertNotEqual(out.getpixel((10,30)),original.getpixel((10,30)))
    def test_smart(self):
        with patch('organic_realism.batch.ai_skin.ready',return_value=True),patch('organic_realism.batch.ai_skin.detect',return_value=(Image.new('L',(64,64),255),'CPU')):
            rows,_,_=run(self.src,self.out,BatchOptions(PRESETS['Neutral'],smart=True))
        self.assertEqual(rows[0].status,'saved')
    def test_same_folder(self):
        with self.assertRaises(ValueError):discover(self.src,self.src)

    def test_missing_model(self):
        with patch('organic_realism.batch.ai_skin.ready',return_value=False):
            rows,_,_=run(self.src,self.out,BatchOptions(PRESETS['Extreme']))
        self.assertEqual(rows[0].status,'failed');self.assertIn('requires installed',rows[0].detail)

    def test_smart_global_rejected(self):
        with self.assertRaises(ValueError):run(self.src,self.out,BatchOptions(PRESETS['Neutral'],'Global',smart=True))
