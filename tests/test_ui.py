import tkinter as tk
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from PIL import Image
from app import Studio
from organic_realism import PRESETS

class TestUI(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        # Reproducibility: never let a locally installed MediaPipe model (.ai_venv + models/)
        # decide which mask path the tests take. Tests that want the AI path patch
        # app.ai_skin.ready/detect explicitly; the inner patch overrides this default.
        ready=patch('app.ai_skin.ready',return_value=False); ready.start(); self.addCleanup(ready.stop)
        try: self.root=tk.Tk()
        except tk.TclError: self.skipTest('Display required')
        self.studio=Studio(self.root); self.root.update()
        self.studio.render_gpu.set(False); self.studio.prefer_gpu.set(False)  # CPU only, no CUDA needed
    def tearDown(self):
        if hasattr(self,'studio') and self.studio.pending:self.root.after_cancel(self.studio.pending)
        if hasattr(self,'root'):self.root.destroy()
    def test_open_neutral(self):
        from unittest.mock import patch
        s = self.studio
        s.auto_on_open.set(False)
        with TemporaryDirectory() as d:
            for n in range(2):
                path = Path(d)/f'{n}.png'
                Image.new('RGB',(90,80),'tan').save(path)
                s.open_path(path)
                self.assertEqual(s.preset.get(), 'Neutral')
                self.assertEqual(s.settings(), PRESETS['Neutral'])
                self.assertEqual(s.strength.get(), 100)
                self.assertFalse(s.past or s.future)
                s.preset.set('Warm Skin')
                s.apply_preset()
                s.strength.set(0)
                self.assertEqual(s.settings(), PRESETS['Neutral'])
                s.strength.set(100)
                with patch('app.messagebox.showerror') as error:
                    s.open_path(path.with_suffix('.missing'))
                    error.assert_called_once()
                self.assertEqual(s.settings(), PRESETS['Warm Skin'])

    def test_resize_reuses_fit_pixels(self):
        from unittest.mock import patch
        s = self.studio
        s.auto_on_open.set(False)
        with TemporaryDirectory() as d:
            path = Path(d)/'resize.png'
            Image.new('RGB',(800,600),'tan').save(path)
            s.open_path(path)
            self.root.after_cancel(s.pending)
            s.render()
            with patch.object(s.engine,'render',wraps=s.engine.render) as engine:
                for _ in range(10):
                    s.schedule_resize()
                self.root.after_cancel(s.pending)
                s.render()
                engine.assert_not_called()
                s.schedule_resize()
                s.schedule()
                s.schedule_resize()
                self.root.after_cancel(s.pending)
                s.render()
                engine.assert_called_once()

    def test_dark_pressed_controls(self):
        from tkinter import ttk
        style = ttk.Style(self.root)
        for widget in ('TCheckbutton','TRadiobutton','TMenubutton','TButton'):
            for state in (('active',),('pressed','active'),('selected',)):
                rgb = self.root.winfo_rgb(style.lookup(widget,'background',state))
                self.assertLess(max(rgb),32768)

    def test_frequency_strength(self):
        s = self.studio
        s.preset.set('Adaptive Skin Detail')
        s.apply_preset()
        self.assertGreater(s.settings().adaptive_pores,0)
        s.strength.set(0)
        for key in ('micro_detail','mid_detail','even_tone','adaptive_pores'):
            self.assertEqual(getattr(s.settings(),key),0)

    def test_mapped_region_cache_and_manual_restore(self):
        import time
        import numpy as np
        from unittest.mock import patch
        s = self.studio
        s.auto_on_open.set(False)
        maps = {'Nose': np.full((32,32),90,'uint8'), 'Chin': np.full((32,32),180,'uint8')}
        def select(mode):
            s.mask_mode.set(mode)
            s.auto_mask()
            limit = time.monotonic()+3
            while s.pending_mask == s.mask_ticket:
                self.assertLess(time.monotonic(),limit)
                self.root.update()
                time.sleep(.01)
        with TemporaryDirectory() as d, patch('app.ai_skin.ready',return_value=True), patch(
                'app.ai_skin.FACE_MODEL') as model, patch('app.ai_skin.map_faces',return_value=(maps,'CPU')) as detect:
            model.is_file.return_value = True
            path=Path(d)/'input.png'
            Image.new('RGB',(100,80),'tan').save(path)
            s.open_path(path)
            select('Nose')
            self.assertEqual(s.mask.getextrema(),(90,90))
            select('Chin')
            detect.assert_called_once()
            self.assertEqual(s.mask.getextrema(),(180,180))
            s.modify_mask('invert')
            self.assertEqual(s.mask.getextrema(),(75,75))
            s.reset_mask()
            self.assertEqual(s.mask.getextrema(),(180,180))
            s.undo_mask()
            self.assertEqual(s.mask.getextrema(),(75,75))
            s.open_path(path)
            select('Chin')
            self.assertEqual(detect.call_count,2)

    def test_missing_mapping_model_blocks_local_effect(self):
        from unittest.mock import patch
        s=self.studio
        s.auto_on_open.set(False)
        with TemporaryDirectory() as d, patch('app.ai_skin.FACE_MODEL') as model:
            model.is_file.return_value=False
            path=Path(d)/'input.png'
            Image.new('RGB',(80,80),'tan').save(path)
            s.open_path(path)
            s.mask_mode.set('Protected face')
            s.auto_mask()
            self.assertEqual(s.failed_mask,s.mask_ticket)
            self.assertIsNone(s.mask.getbbox())

    def test_history_drag_and_branch(self):
        s=self.studio
        before=s.controls_state()
        s.begin_drag(None)
        for value in (10,25,40):
            s.values['texture'].set(value)
            s.slider_changed()
        s.end_drag(None)
        self.assertEqual(len(s.past),1)
        s.undo_button.invoke()
        self.assertEqual(s.controls_state(),before)
        s.redo_button.invoke()
        self.assertEqual(s.values['texture'].get(),40)
        s.history_step()
        s.preset.set('Clear')
        s.apply_preset()
        self.assertTrue(s.redo_button.instate(['disabled']))
        s.history_step()
        self.assertEqual(s.controls_state(),before)

    def test_history_keys(self):
        s=self.studio
        self.root.geometry('850x560')
        self.root.update()
        self.assertTrue(s.undo_button.winfo_ismapped() and s.redo_button.winfo_ismapped())
        start=s.controls_state()
        s.strength.set(41)
        s.slider_changed()
        s.view.focus_force()
        self.root.update()
        for key,expected in [('<Control-z>',start[2]),('<Control-y>',41),
                             ('<Control-z>',start[2]),('<Control-Shift-Z>',41)]:
            s.view.event_generate(key)
            self.root.update()
            self.assertEqual(s.strength.get(),expected)

    def test_history_mixed(self):
        s=self.studio
        s.auto_on_open.set(False)
        with TemporaryDirectory() as d:
            p=Path(d)/'edit.png'
            Image.new('RGB',(90,90),'tan').save(p)
            s.open_path(p)
            s.empty_mask()
            s.apply_suggestion(PRESETS['Frequency Natural'])
            s.modify_mask('invert')
            s.history_step()
            self.assertEqual(s.mask.getextrema(),(0,0))
            s.history_step()
            s.history_step()
            self.assertIsNone(s.mask)
            for i in range(3):
                s.history_step(True)
            self.assertEqual(s.mask.getextrema(),(255,255))
            self.assertEqual(s.settings(),PRESETS['Frequency Natural'])
            s.open_path(p)
            self.assertFalse(s.past or s.future)

    def test_optical_history_strength(self):
        s = self.studio
        s.preset.set('Analog Portrait')
        s.apply_preset()
        self.assertEqual(s.settings(), PRESETS['Analog Portrait'])
        s.strength.set(0)
        s.slider_changed()
        self.assertEqual(s.settings(), PRESETS['Neutral'])
        s.history_step()
        self.assertEqual(s.settings(), PRESETS['Analog Portrait'])

    def test_light_history_strength(self):
        s=self.studio
        s.preset.set('Soft Highlights')
        s.apply_preset()
        self.assertEqual(s.settings(),PRESETS['Soft Highlights'])
        s.strength.set(0)
        s.slider_changed()
        self.assertEqual((s.settings().gloss,s.settings().rolloff),(0,0))
        s.history_step()
        self.assertEqual(s.settings(),PRESETS['Soft Highlights'])

    def test_preset_reset(self):
        s=self.studio; s.preset.set('Clear'); s.apply_preset(); s.values['texture'].set(91); s.slider_changed(); self.assertEqual(s.preset.get(),'Custom'); s.reset_preset(); self.assertEqual(s.preset.get(),'Clear'); self.assertEqual(s.settings(),PRESETS['Clear'])
    def test_drop_zoom(self):
        s=self.studio
        with TemporaryDirectory() as d:
            p=Path(d)/'bild med mellanslag.png'; Image.new('RGB',(640,480),'tan').save(p)
            s.drop(SimpleNamespace(data='{'+str(p)+'}')); self.assertEqual(s.path,p)
            for level in ('100%','200%','400%'):
                s.zoom.set(level); s.zoom_changed(); s.original_view.set(True); self.root.after_cancel(s.pending); s.render(); self.assertEqual(s.tkimage.width(),640*int(level[:-1])//100)
                s.original_view.set(False); s.render(); self.assertEqual(s.tkimage.width(),640*int(level[:-1])//100)
    def test_split_drag(self):
        s=self.studio
        with TemporaryDirectory() as d:
            p=Path(d)/'test.png'; Image.new('RGB',(320,240),'tan').save(p); s.open_path(p)
            self.root.after_cancel(s.pending); s.render()
            self.assertEqual(s.compare.get(),'Split'); self.assertEqual(s.before_display.size,s.after_display.size)
            ox,oy=s.image_origin; x=ox+s.before_display.width/2; y=oy+s.before_display.height/2
            s.press_image(SimpleNamespace(x=x,y=y)); self.assertTrue(s.drag_split)
            s.drag_image(SimpleNamespace(x=ox+s.before_display.width*.75,y=y)); self.assertAlmostEqual(s.split,.75,places=2)
            s.compare.set('Original'); s.compare_changed(); self.assertTrue(s.original_view.get())
            s.compare.set('Processed'); s.compare_changed(); self.assertFalse(s.original_view.get())
    def test_strength_and_single_reset(self):
        s=self.studio; s.preset.set('Clear'); s.apply_preset(); s.values['texture'].set(92); s.reset_one('texture'); self.assertEqual(s.values['texture'].get(),PRESETS['Clear'].texture)
        s.strength.set(0); self.assertEqual(s.settings().texture,0); self.assertEqual(s.settings().dewax,0); self.assertEqual(s.settings().grain,0)
        s.reset_preset(); self.assertEqual(s.strength.get(),100); self.assertEqual(s.settings(),PRESETS['Clear'])
    def test_save_preset(self):
        from unittest.mock import patch
        import json
        s=self.studio
        with TemporaryDirectory() as d:
            s.preset_file=Path(d)/'user_presets.json'; s.values['texture'].set(88)
            with patch('app.simpledialog.askstring',return_value='My preset'):s.save_preset()
            self.assertEqual(s.preset.get(),'My preset'); self.assertEqual(json.loads(s.preset_file.read_text())['My preset']['texture'],88)
    def _assert_overlay_toggles(self,s):
        """Mask Overlay must work the same whichever engine produced the mask.
        The overlay is display-only: the processed image (clean_after) must be identical
        with the overlay on and off, and identical to the render before the overlay was shown."""
        self.assertIsNotNone(s.mask); self.assertGreater(s.mask.getextrema()[1],0); self.assertFalse(s.show_mask.get())
        if s.pending:self.root.after_cancel(s.pending)
        s.render(); processed_before=s.clean_after.tobytes(); plain=s.after_display.copy()
        s.show_mask.set(True); s.toggle_overlay(); self.assertEqual(s.compare.get(),'Split')
        self.root.after_cancel(s.pending); s.render(); overlay=s.after_display.copy(); processed_overlay=s.clean_after.tobytes()
        s.show_mask.set(False); s.toggle_overlay(); self.root.after_cancel(s.pending); s.render()
        self.assertNotEqual(overlay.getpixel((20,20)),s.after_display.getpixel((20,20)))
        self.assertEqual(plain.tobytes(),s.after_display.tobytes())
        self.assertEqual(processed_before,processed_overlay); self.assertEqual(processed_before,s.clean_after.tobytes())
        s.clear_mask(); self.assertIsNone(s.mask)
    def _open_with_ai(self,s,p,mode,mask):
        """Open p with the MediaPipe path forced on and ai_skin.detect mocked (no model, no GPU needed)."""
        from unittest.mock import patch
        import time
        s.mask_mode.set(mode)
        with patch('app.ai_skin.ready',return_value=True),patch('app.ai_skin.detect',return_value=(mask,'CPU')) as detect:
            s.open_path(p)
            deadline=time.monotonic()+3
            while s.auto_original is None and time.monotonic()<deadline:
                self.root.update(); time.sleep(.02)
        self.assertIsNotNone(s.auto_original,'AI mask worker did not finish')
        self.assertEqual(detect.call_count,1)
        return detect
    def test_auto_mask_overlay(self):
        # Legacy OpenCV face path. The AI path is disabled explicitly so the test does not
        # depend on whether the MediaPipe model is installed on this machine.
        from unittest.mock import patch
        import numpy as np
        s=self.studio
        with TemporaryDirectory() as d:
            p=Path(d)/'test.png'; Image.new('RGB',(320,240),'tan').save(p)
            s.mask_mode.set('Auto – Face Only')
            with patch('app.ai_skin.ready',return_value=False),patch('app.detect_skin',return_value=(np.ones((240,320),np.float32),1)) as legacy:
                s.open_path(p)
            self.assertEqual(legacy.call_count,1); self.assertIn('Legacy face mask',s.mask_label.cget('text'))
            self._assert_overlay_toggles(s)
    def test_mediapipe_face_only_overlay(self):
        s=self.studio
        with TemporaryDirectory() as d:
            p=Path(d)/'test.png'; Image.new('RGB',(320,240),'tan').save(p)
            m=Image.new('L',(320,240),255)
            detect=self._open_with_ai(s,p,'Auto – Face Only',m)
            self.assertIs(detect.call_args.args[1],True)  # face_only
            self.assertEqual(s.mask.tobytes(),m.tobytes()); self.assertIn('Auto – Face Only · CPU',s.mask_label.cget('text'))
            self._assert_overlay_toggles(s)
    def test_mediapipe_all_skin_overlay(self):
        s=self.studio
        with TemporaryDirectory() as d:
            p=Path(d)/'test.png'; Image.new('RGB',(320,240),'tan').save(p)
            m=Image.new('L',(320,240),255)
            detect=self._open_with_ai(s,p,'Auto – All Skin',m)
            self.assertIs(detect.call_args.args[1],False)  # all skin, not face only
            self.assertEqual(s.mask.tobytes(),m.tobytes()); self.assertIn('Auto – All Skin · CPU',s.mask_label.cget('text'))
            self._assert_overlay_toggles(s)
    def test_manual_brush(self):
        s=self.studio
        with TemporaryDirectory() as d:
            p=Path(d)/'test.png'; Image.new('RGB',(320,240),'tan').save(p); s.open_path(p)
            s.empty_mask(); s.compare.set('Processed'); s.compare_changed(); self.root.after_cancel(s.pending); s.render()
            ox,oy=s.image_origin; w,h=s.before_display.size; ev=SimpleNamespace(x=ox+w/2,y=oy+h/2)
            s.brush_mode.set('Add skin'); s.press_image(ev); s.release_image(ev)
            self.assertGreater(s.mask.getpixel((160,120)),240); self.assertEqual(s.mask.getpixel((0,0)),0)
            s.brush_mode.set('Remove skin'); s.press_image(ev); s.release_image(ev)
            self.assertLess(s.mask.getpixel((160,120)),15)

    def test_brush_split_priority_and_deferred_render(self):
        from unittest.mock import patch
        s=self.studio
        with TemporaryDirectory() as d:
            p=Path(d)/'test.png'; Image.new('RGB',(320,240),'tan').save(p); s.auto_on_open.set(False); s.open_path(p)
            s.empty_mask(); self.root.after_cancel(s.pending); s.render()
            ox,oy=s.image_origin; w,h=s.before_display.size
            s.brush_mode.set('Add skin'); initial=s.mask.tobytes()
            e=SimpleNamespace(x=ox+w*.5,y=oy+h*.5); s.press_image(e)
            s.drag_image(SimpleNamespace(x=ox+w*.75,y=e.y)); s.release_image(e)
            self.assertAlmostEqual(s.split,.75); self.assertEqual(s.mask.tobytes(),initial)
            e=SimpleNamespace(x=ox+w*.25,y=oy+h*.5)
            with patch.object(s.engine,'render',wraps=s.engine.render) as render:
                s.press_image(e); s.drag_image(SimpleNamespace(x=e.x+15,y=e.y)); s.render()
                self.assertEqual(render.call_count,0); self.assertEqual(s.compare.get(),'Split'); self.assertEqual(s.gesture,'brush')
                s.root.after_cancel(s.overlay_pending); s.refresh_brush_overlay()
                self.assertNotEqual(s.mask.tobytes(),initial)
                s.release_image(e); self.assertIsNotNone(s.pending); self.root.after_cancel(s.pending); s.render(); self.assertEqual(render.call_count,1)

    def test_all_skin_missing_model_safe(self):
        from unittest.mock import patch
        s=self.studio
        with TemporaryDirectory() as d:
            p=Path(d)/'test.png'; Image.new('RGB',(320,240),'tan').save(p)
            with patch('app.ai_skin.ready',return_value=False):s.open_path(p)
            self.assertEqual(s.mask.getextrema(),(0,0)); self.assertIn('needs AI model',s.mask_label.cget('text'))
    def test_ai_result_and_undo(self):
        from unittest.mock import patch
        import time
        s=self.studio
        with TemporaryDirectory() as d:
            p=Path(d)/'test.png'; Image.new('RGB',(320,240),'tan').save(p)
            m=Image.new('L',(320,240),0); m.paste(255,(20,20,100,100))
            with patch('app.ai_skin.ready',return_value=True),patch('app.ai_skin.detect',return_value=(m,'CPU')) as detect:
                s.open_path(p)
                deadline=time.monotonic()+3
                while s.auto_original is None and time.monotonic()<deadline:
                    self.root.update(); time.sleep(.02)
                self.assertEqual(s.mask.tobytes(),m.tobytes()); self.assertIn('CPU',s.mask_label.cget('text'))
                s.modify_mask('invert'); self.assertEqual(s.mask.getpixel((0,0)),255); s.undo_mask(); self.assertEqual(s.mask.tobytes(),m.tobytes())
                s.modify_mask('expand',2); s.reset_mask(); self.assertEqual(s.mask.tobytes(),m.tobytes()); self.assertEqual(detect.call_count,1)

    def test_advanced_controls(self):
        s=self.studio; s.advanced_tools(); s.preset.set('Organic Ultra'); s.apply_preset()
        self.assertEqual(s.settings(),PRESETS['Organic Ultra']); s.values['sheen'].set(20); s.slider_changed(); self.assertEqual(s.preset.get(),'Custom')
        s.reset_one('sheen'); self.assertEqual(s.settings().sheen,75); s.strength.set(50); self.assertEqual(s.settings().sheen,37.5)
        s.reset_preset(); self.assertEqual(s.settings(),PRESETS['Organic Ultra'])
        self.assertIsNone(s.advanced_window); self.assertTrue(s.adjustment_rows['sheen'].winfo_manager()); s.schedule()

    def test_smart_adjust_custom_reset(self):
        from organic_realism.analysis import analyze,recommend
        import numpy as np
        s=self.studio; s.preset.set('Clear'); s.apply_preset()
        a=analyze(np.full((128,128,3),.55,np.float32),np.ones((128,128),np.float32))
        suggested=recommend(a,.75); s.apply_suggestion(suggested)
        self.assertEqual(s.preset.get(),'Custom'); self.assertEqual(s.settings(),suggested)
        s.reset_preset(); self.assertEqual(s.settings(),PRESETS['Clear'])

    def test_smart_adjust_dialog(self):
        from unittest.mock import patch
        from tkinter import ttk
        s=self.studio
        with TemporaryDirectory() as d:
            p=Path(d)/'smart.png'; Image.new('RGB',(320,240),'tan').save(p)
            s.open_path(p); s.preset.set('Clear'); s.apply_preset()
            with patch('app.messagebox.showinfo') as info:
                s.smart_adjust(); self.assertTrue(info.called)  # empty mask is safe
            m=Image.new('L',(320,240),255); s.set_mask(m,'Test skin mask')
            before=s.settings(); s.smart_adjust(); self.root.update()
            self.assertEqual(s.settings(),before)
            self.assertFalse(s.smart_apply_button.instate(['disabled']))
            s.smart_apply_button.invoke(); self.assertEqual(s.preset.get(),'Custom'); self.assertEqual(s.settings().grain,0)
            s.reset_preset(); self.assertEqual(s.settings(),PRESETS['Clear'])

    def test_adaptive_wheel_and_modes(self):
        s=self.studio; s.preset.set('Clear'); s.apply_preset(); self.root.update()
        scale=s.adjustment_rows['texture'].scale; start=s.values['texture'].get()
        scale.event_generate('<MouseWheel>',delta=120); self.assertEqual(s.values['texture'].get(),start+1); self.assertEqual(s.preset.get(),'Custom')
        scale.event_generate('<MouseWheel>',delta=-120,state=1); self.assertEqual(s.values['texture'].get(),start-4)
        s.reset_preset(); self.assertEqual(s.settings(),PRESETS['Clear'])
        s.workspace_mode.set('Essential'); s.update_workspace_mode(); self.assertFalse(s.adjustment_rows['sheen'].winfo_manager())
        s.advanced_tools(); self.assertTrue(s.adjustment_rows['sheen'].winfo_manager())

    def test_fractional_zoom_brush_cursor(self):
        s=self.studio
        with TemporaryDirectory() as d:
            p=Path(d)/'zoom.png'; Image.new('RGB',(320,240),'tan').save(p); s.open_path(p); s.zoom.set('137.5'); s.zoom_changed(); self.root.after_cancel(s.pending); s.render()
            self.assertEqual(s.before_display.size,(440,330)); self.assertEqual(s.zoom.get(),'137.5%')
            s.brush_mode.set('Add skin'); x,y=s.image_origin; s.brush_cursor(SimpleNamespace(x=x+60,y=y+60)); rings=s.view.find_withtag('brush_cursor'); self.assertEqual(len(rings),3)
            coords=s.view.coords(rings[0]); self.assertAlmostEqual(coords[2]-coords[0],2*s.brush_size.get()*1.375)
            s.hide_brush_cursor(); self.assertFalse(s.view.find_withtag('brush_cursor'))

    def test_focus_and_mask_tools(self):
        from organic_realism.workspace import focus
        s=self.studio; self.root.update(); focus(s); self.assertTrue(s.focused); self.assertEqual(len(s.workspace_split.panes()),1); focus(s); self.assertEqual(len(s.workspace_split.panes()),2)
        s.sections['Mask Tools'][1].set(False); s.refresh_sections(); s.mask_tools(); self.assertTrue(s.sections['Mask Tools'][0].winfo_manager())

    def test_numeric_input_and_wheel_limits(self):
        from organic_realism.workspace import wheel_value,parse_zoom
        s=self.studio; s.preset.set('Clear'); s.apply_preset(); self.root.update()
        entry=s.adjustment_rows['radius'].entry
        entry.event_generate('<FocusOut>'); self.assertEqual(s.preset.get(),'Clear')
        entry.delete(0,'end'); entry.insert(0,'7.25'); entry.event_generate('<FocusOut>')
        self.assertEqual(s.values['radius'].get(),7.25); self.assertEqual(s.preset.get(),'Custom')
        entry.delete(0,'end'); entry.insert(0,'nan'); entry.event_generate('<FocusOut>'); self.assertEqual(s.values['radius'].get(),7.25)
        self.assertEqual(wheel_value(99,0,100,1,1,True),100); self.assertEqual(wheel_value(.5,.5,12,.1,-1),.5)
        self.assertEqual(parse_zoom('1000'),800); self.assertEqual(parse_zoom('0'),5)
        with self.assertRaises(ValueError):parse_zoom('nan')

    def test_zoom_pointer_anchor(self):
        s=self.studio
        # Both axes must be scrollable regardless of saved workspace geometry.
        self.root.geometry('1000x700')
        self.root.update()
        with TemporaryDirectory() as d:
            p=Path(d)/'zoom.png'; Image.new('RGB',(640,480),'tan').save(p); s.open_path(p); s.zoom.set('200%'); s.zoom_changed(); self.root.after_cancel(s.pending); s.render()
            self.assertGreater(s.before_display.width,s.view.winfo_width())
            self.assertGreater(s.before_display.height,s.view.winfo_height())
            s.view.xview_moveto(.15); s.view.yview_moveto(.1); x,y=150,100; ox,oy=s.image_origin
            fx=(s.view.canvasx(x)-ox)/s.before_display.width; fy=(s.view.canvasy(y)-oy)/s.before_display.height
            self.assertTrue(0 < fx < 1 and 0 < fy < 1)
            s.zoom_step(1,SimpleNamespace(x=x,y=y)); self.root.after_cancel(s.pending); s.render(); ox,oy=s.image_origin
            self.assertAlmostEqual((s.view.canvasx(x)-ox)/s.before_display.width,fx,delta=.003)
            self.assertAlmostEqual((s.view.canvasy(y)-oy)/s.before_display.height,fy,delta=.003)

    def test_workspace_persistence(self):
        import json
        s=self.studio
        with TemporaryDirectory() as d:
            s.workspace_path=Path(d)/'workspace.json'; self.root.update()
            s.workspace_mode.set('Essential'); s.update_workspace_mode(); s.sections['Mask Tools'][1].set(False); s.refresh_sections(); s.save_workspace()
            data=json.loads(s.workspace_path.read_text(encoding='utf-8')); self.assertEqual(data['mode'],'Essential'); self.assertFalse(data['sections']['Mask Tools']); self.assertGreater(data['width'],0); self.assertIn('geometry',data)

    def test_batch_dialog(self):
        s=self.studio; win=s.batch_tools(); self.root.update()
        self.assertEqual(win.title(),'Batch processing'); self.assertFalse(s.busy)
        win.destroy()


class TestWorkspaceLayout(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        import json
        # Reproduce the reported persisted full-window sidebar without touching user files.
        original=Path.read_text
        def read(path,*args,**kwargs):
            if path.name=='workspace.json':return json.dumps({'geometry':'1250x800','width':1240})
            return original(path,*args,**kwargs)
        try:self.root=tk.Tk()
        except tk.TclError:self.skipTest('Display required')
        self.addCleanup(self.root.destroy)
        with patch.object(Path,'read_text',read),patch('app.ai_skin.ready',return_value=False):
            self.studio=Studio(self.root)
        self.root.update()

    def assert_layout(self):
        s=self.studio; self.root.update_idletasks()
        self.assertTrue(s.view.winfo_ismapped())
        self.assertTrue(s.zoom_toolbar.winfo_ismapped())
        self.assertGreaterEqual(s.view.winfo_width(),380)
        self.assertGreaterEqual(s.view.winfo_height(),250)
        self.assertGreaterEqual(s.side.winfo_width(),330)
        self.assertLessEqual(s.side.winfo_width(),650)
        self.assertGreaterEqual(s.side.winfo_rootx(),s.view.winfo_rootx()+s.view.winfo_width())
        self.assertLessEqual(s.side.winfo_rootx()+s.side.winfo_width(),self.root.winfo_rootx()+self.root.winfo_width()+1)

    def test_invalid_saved_width_and_loaded_image(self):
        s=self.studio
        self.assert_layout(); self.assertEqual(s.side.winfo_width(),s.workspace_split.default_side)
        with TemporaryDirectory() as d:
            p=Path(d)/'portrait.png'; Image.new('RGB',(768,1152),'tan').save(p)
            s.auto_on_open.set(False); s.open_path(p); self.root.update_idletasks()
            if s.pending:self.root.after_cancel(s.pending)
            s.render(); self.assertGreater(s.before_display.width,100); self.assert_layout()

    def test_resize_drag_focus_reset_and_scaling(self):
        from organic_realism.workspace import focus,reset_layout
        s=self.studio; layout=s.workspace_split
        self.addCleanup(self.root.tk.call,'tk','scaling',self.root.tk.call('tk','scaling'))
        for scale in (1.0,1.67,2.0):
            self.root.tk.call('tk','scaling',scale)
            for geometry in ('1600x900','850x560','1250x800'):
                self.root.geometry(geometry); self.root.update()
                layout._start_drag(SimpleNamespace(x_root=1000)); layout._drag(SimpleNamespace(x_root=-10000)); self.assert_layout()
                focus(s); self.root.update(); self.assertFalse(s.side.winfo_ismapped()); self.assertTrue(s.view.winfo_ismapped())
                focus(s); self.assert_layout()
                reset_layout(s); self.assert_layout()
                self.assertEqual(layout.preferred_width,layout.default_side)
                available = layout.winfo_width()-layout.MIN_IMAGE-layout.HANDLE
                self.assertEqual(s.side.winfo_width(),min(layout.default_side,available))
