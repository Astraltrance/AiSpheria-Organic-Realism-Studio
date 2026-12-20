"""Regression cases for the 0.13.1 audit."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import time
import tkinter as tk
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image
from app import Studio
from organic_realism.batch import run, BatchOptions
from organic_realism.engine import Engine, PRESETS
from organic_realism.image_io import save_png


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.src = self.folder/'input.png'
        image = Image.new('RGBA',(96,96),'white')
        image.putpixel((0,0),(77,88,99,0))
        image.putpixel((1,0),(33,44,55,127))
        image.save(self.src)

    def studio(self, scale=None):
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest('Display required')
        self.addCleanup(root.destroy)
        if scale:
            self.addCleanup(root.tk.call,'tk','scaling',root.tk.call('tk','scaling'))
            root.tk.call('tk','scaling',scale)
        s = Studio(root)
        def cancel_pending():
            if s.pending:
                root.after_cancel(s.pending)
        self.addCleanup(cancel_pending)
        s.auto_on_open.set(False)
        s.open_path(self.src)
        root.update()
        return s

    def wait(self,s,done):
        deadline = time.monotonic()+5
        while not done():
            self.assertLess(time.monotonic(),deadline)
            s.root.update()
            time.sleep(.01)

    def test_export_waits_and_preserves_alpha(self):
        s = self.studio()
        s.preset.set('Neutral')
        s.apply_preset()
        s.values['highlights'].set(100)
        s.mask_mode.set('Auto – All Skin')
        gate = Event()
        self.addCleanup(gate.set)
        def detect(*args):
            gate.wait(5)
            return Image.new('L',(96,96),255),'CPU'
        dest = self.folder/'out.png'
        with patch('app.ai_skin.ready',return_value=True), patch('app.ai_skin.detect',detect), patch(
                'app.filedialog.asksaveasfilename',return_value=str(dest)) as dialog:
            s.auto_mask()
            s.export()
            dialog.assert_not_called()
            self.assertFalse(dest.exists())
            gate.set()
            self.wait(s,lambda:s.pending_mask is None)
            s.export()
            self.wait(s,lambda:not s.busy)
        with Image.open(dest) as out:
            self.assertEqual(out.getpixel((40,40)),(173,173,173,255))
            self.assertEqual([out.getpixel((x,0))[3] for x in range(2)],[0,127])

    def test_late_result_after_edit_and_open(self):
        s = self.studio()
        for change in ('edit','open'):
            s.mask_mode.set('Auto – All Skin')
            jobs = []
            with patch('app.ai_skin.ready',return_value=True), patch(
                    'app.ai_skin.detect',return_value=(Image.new('L',(96,96),255),'CPU')), patch(
                    'app.threading.Thread') as thread:
                thread.side_effect=lambda target,daemon: type('Job',(),{'start':lambda _:jobs.append(target)})()
                s.auto_mask()
                if change=='edit':
                    s.set_mask(Image.new('L',(96,96),90),'Manual mask')
                else:
                    s.open_path(self.src)
                jobs[0]()
                end = time.monotonic()+.15
                self.wait(s,lambda:time.monotonic()>end)
                if change=='edit':
                    self.assertEqual(s.mask.getextrema(),(90,90))
                else:
                    self.assertIsNone(s.mask)

    def test_failed_open_preserves_session_and_undo(self):
        s = self.studio()
        s.auto_original = Image.new('L',(96,96),90)
        s.set_mask(s.auto_original,'Test')
        s.modify_mask('invert')
        original, ticket = s.original, s.mask_ticket
        with patch('app.messagebox.showerror') as error:
            s.open_path(self.folder/'missing.png')
            with patch('app.Engine',side_effect=MemoryError()):
                s.open_path(self.src)
            self.assertEqual(error.call_count,2)
        self.assertIs(s.original,original)
        self.assertEqual(s.mask_ticket,ticket)
        self.assertIsNotNone(s.auto_original)
        s.undo_mask()
        self.assertEqual(s.mask.getextrema(),(90,90))

    def test_invalid_presets_and_bare_zoom(self):
        read = Path.read_text
        def fake(path,*args,**kw):
            return '[]' if path.name=='user_presets.json' else read(path,*args,**kw)
        with patch.object(Path,'read_text',fake):
            s = self.studio()
        self.assertTrue(s.preset_error)
        self.assertEqual(s.presets,PRESETS)
        s.zoom.set('150')
        if s.pending:
            s.root.after_cancel(s.pending)
        s.render()
        self.assertEqual(s.before_display.size,(144,144))

    def test_small_high_dpi_toolbar(self):
        for scale in (1.33,2,2.667):
            s = self.studio(scale)
            s.root.geometry('850x560')
            s.root.update()
            menu = s.more_menu
            visible = set()
            for w in s.toolbar.winfo_children():
                if w.winfo_ismapped():
                    self.assertLessEqual(w.winfo_x()+w.winfo_width(),s.toolbar.winfo_width())
                    self.assertGreaterEqual(w.winfo_width(),w.winfo_reqwidth())
                    visible.add(str(w.cget('text')))
            if 'More' in visible:
                visible.update(menu.entrycget(i,'label') for i in range(menu.index('end')+1))
            self.assertTrue({'Open image','Batch…','Install update','Original','Split','Processed',
                             'Export PNG','Help','Focus','Reset layout'} <= visible,visible)

    def test_batch_alpha(self):
        rows,_,_ = run(self.folder,self.folder/'result',BatchOptions(PRESETS['Neutral'],'Global'))
        self.assertEqual(rows[0].status,'saved')
        with Image.open(self.src) as src, Image.open(rows[0].output) as out:
            self.assertEqual(out.tobytes(),src.tobytes())

    def test_close_waits_for_export(self):
        s = self.studio()
        s.workspace_path = self.folder/'workspace.json'
        gate = Event()
        self.addCleanup(gate.set)
        target = self.folder/'saved.png'
        def delayed(*args):
            gate.wait(5)
            save_png(*args)
        with patch('app.save_png',delayed), patch('app.filedialog.asksaveasfilename',
                return_value=str(target)), patch.object(s.root,'destroy') as destroy:
            s.export()
            s.root.tk.call(s.root.protocol('WM_DELETE_WINDOW'))
            destroy.assert_not_called()
            gate.set()
            self.wait(s,lambda:destroy.called)
            self.assertFalse(s.busy)
            with Image.open(target) as im:
                im.verify()

    def test_failed_ai_requires_confirmation(self):
        s = self.studio()
        s.mask_mode.set('Auto – All Skin')
        with patch('app.ai_skin.ready',return_value=False), patch(
                'app.messagebox.askyesno', return_value=False) as confirm, patch(
                'app.filedialog.asksaveasfilename') as dialog:
            s.auto_mask()
            s.export()
            confirm.assert_called_once()
            dialog.assert_not_called()

    def test_write_failures_and_original(self):
        target = self.folder/'target.png'
        target.write_bytes(b'old')
        before = self.src.read_bytes()
        with Image.open(self.src) as im:
            for name in ('PIL.Image.Image.save','organic_realism.image_io.os.replace'):
                with patch(name,side_effect=OSError()), self.assertRaises(OSError):
                    save_png(im,target,self.src)
                self.assertEqual(target.read_bytes(),b'old')
                self.assertFalse(list(self.folder.glob('*.tmp')))
            with self.assertRaises(ValueError):
                save_png(im,self.src,self.src)
        self.assertEqual(before,self.src.read_bytes())

    def test_grain_continuity(self):
        e = Engine(np.full((128,128,3),.5,np.float32))
        base = replace(PRESETS['Neutral'],grain=100)
        outputs = [e.render(replace(base,roughness=i)) for i in range(45,56)]
        std = np.array([a.std() for a in outputs])
        self.assertLess(np.max(np.abs(np.diff(std))),.0005)
        np.testing.assert_allclose(outputs[5][...,0],.5+.065*e.noise,atol=1e-7)
        try:
            import torch
        except ImportError:
            return
        from organic_realism.accelerated import TensorRenderer
        for device in (['cpu','cuda'] if torch.cuda.is_available() else ['cpu']):
            renderer = TensorRenderer(e,device)
            for i,out in enumerate(outputs,45):
                np.testing.assert_allclose(renderer.render(replace(base,roughness=i)),out,atol=2e-6,rtol=0)
