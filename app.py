import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk, ImageOps, ImageDraw, ImageFilter
import numpy as np
import threading, queue, json, subprocess, sys
from dataclasses import replace
from tkinter import simpledialog
try:
    from tkinterdnd2 import TkinterDnD, DND_FILES
except ImportError:
    TkinterDnD = None
from pathlib import Path
from organic_realism import Settings, PRESETS
from organic_realism.accelerated import Engine
from organic_realism.skin import detect_skin
from organic_realism import ai_skin, anatomy
from organic_realism.image_io import read_image, output_image, save_png
from organic_realism.preset_io import parse_presets

class Studio:
    def __init__(self,root):
        self.render_gpu=tk.BooleanVar(value=False); self.root=root; self.presets=dict(PRESETS); self.preset_file=Path(__file__).resolve().parent/'user_presets.json'; self.strength=tk.DoubleVar(value=100); self.show_mask=tk.BooleanVar(value=False); self.auto_on_open=tk.BooleanVar(value=True); self.mask_mode=tk.StringVar(value="Auto – All Skin"); self.prefer_gpu=tk.BooleanVar(value=False); self.mask_ticket=0; self.ai_installing=False; self.auto_original=None; self.overlay_opacity=tk.DoubleVar(value=43)
        self.alpha = None
        self.pending_mask = self.failed_mask = None
        self.face_cache = None
        self.preset_error = None
        try:
            self.presets.update(parse_presets(self.preset_file.read_text(encoding='utf-8'), local=True))
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError, OverflowError, RecursionError) as exc:
            self.preset_error = str(exc)
        self.root=root; root.title('AiSpheria Organic Realism Studio 0.19.0 — Adaptive Studio'); root.geometry('1250x800'); root.minsize(850,560)
        self.original=None; self.engine=None; self.pending=None; self.tkimage=None; self.path=None; self.mask=None; self.preview_mask=None; self.busy=False
        self.base_preset="Realism Master"; self.applying=False; self.zoom=tk.StringVar(value="Fit"); self.full_engine=None; self.display_image=None; self.split=0.5; self.drag_split=False; self.before_display=None; self.after_display=None; self.image_origin=(0,0); self.brush_mode=tk.StringVar(value="Navigate"); self.brush_size=tk.DoubleVar(value=35); self.brush_last=None; self.gesture=None; self.clean_after=None; self.overlay_pending=None
        self.past, self.future = [], []
        self.last_controls = None
        self.dragging_control = False
        self.drag_recorded = False
        self.active_mode = 'Global'
        self.build_workspace()
        if self.preset_error:
            self.status.config(text='Invalid user_presets.json. Defaults loaded. Repair the file before saving presets.')
        self.fit_source = None
        self.resize_only = False
        self.apply_preset()
        self.reset_history()
        self.view.bind('<Configure>', self.schedule_resize)

    def build_workspace(self):
        from organic_realism.workspace import build
        build(self)

    def batch_tools(self):
        from organic_realism.batch_ui import open_batch
        return open_batch(self)
    def smart_adjust(self):
        from organic_realism.analysis import analyze, recommend
        self.smart_result=None; self.smart_apply_button.state(['disabled']); self.smart_summary.set('Analyze masked skin for a suggested treatment.')
        if self.engine is None:
            messagebox.showinfo('Smart Adjust','Open a portrait first.'); return
        if self.preview_mask is None:
            messagebox.showinfo('Smart Adjust','Select or paint a skin mask first.'); return
        try: a=analyze(self.engine.rgb,self.preview_mask,self.engine.scale)
        except ValueError as exc:
            messagebox.showinfo('Smart Adjust',str(exc)); return
        self.smart_result=(a,self.engine,self.mask_ticket)
        self.smart_refresh()
        self.smart_apply_button.state(['!disabled'])
    def smart_refresh(self,*_):
        from organic_realism.analysis import recommend
        if self.smart_result is None:return
        a,_,_=self.smart_result; v=recommend(a,self.smart_intensity.get()/100)
        self.smart_summary.set(f'Mask {a.coverage:.1%} · Luminance {a.median:.3f}\nBright skin {a.bright_fraction:.1%} · Fine {a.fine_detail:.4f}\nLocal peaks {a.local_peaks:.4f}\nSuggested: Microtexture {v.texture:g} · Fine {v.fine:g}\nContrast {v.contrast:g} · Sheen {v.sheen:g}\nHighlights {v.highlights:g} · Organic {v.organic:g}\nExperimental estimate · grain off')
    def smart_apply(self):
        from organic_realism.analysis import recommend
        if self.smart_result is None:return
        a,engine,ticket=self.smart_result
        if self.engine is not engine or self.mask_ticket!=ticket or self.gesture=='brush':
            self.smart_summary.set('Image or mask changed. Analyze again.'); self.smart_apply_button.state(['disabled']); return
        self.apply_suggestion(recommend(a,self.smart_intensity.get()/100))
    def apply_suggestion(self,settings):
        self.applying=True
        try:
            self.strength.set(100)
            for k,v in vars(settings).items(): self.values[k].set(v)
        finally:self.applying=False
        self.slider_changed()
    def change_backend(self):
        for eng in (self.engine,self.full_engine):
            if eng is not None:
                eng.cuda_error=None
                if not self.render_gpu.get(): eng.accelerator=None
        self.schedule()
    def advanced_tools(self):
        self.workspace_mode.set('Professional'); self.update_workspace_mode()
    def update_workspace_mode(self):
        from organic_realism.workspace import update_mode
        update_mode(self)
    def compare_changed(self,event=None):
        self.original_view.set(self.compare.get()=='Original'); self.schedule()
    def empty_mask(self):
        if self.original is None:return
        self.mask_mode.set('Manual'); self.remember_mask(); self.set_mask(Image.new('L',self.original.size,0),'Manual mask')
        self.show_mask.set(True); self.toggle_overlay()
    def brush_point(self,e):
        if self.original is None or self.before_display is None:return
        ox,oy=self.image_origin; dw,dh=self.before_display.size; w,h=self.original.size
        x=(self.view.canvasx(e.x)-ox)*w/dw; y=(self.view.canvasy(e.y)-oy)*h/dh
        if 0<=x<w and 0<=y<h:return x,y
    def brush_paint(self,e):
        point=self.brush_point(e)
        if point is None:self.brush_last=None;return
        if self.mask is None:self.mask=Image.new('L',self.original.size,0 if self.brush_mode.get()=='Add skin' else 255)
        r=max(1,round(self.brush_size.get())); x,y=point; px,py=self.brush_last or point
        # Local soft stroke, no full-frame temporary blur.
        w,h=self.original.size; pad=3*r
        box=(max(0,int(min(x,px))-pad),max(0,int(min(y,py))-pad),min(w,int(max(x,px))+pad+1),min(h,int(max(y,py))+pad+1))
        a,b,c,d=box; stroke=Image.new('L',(c-a,d-b),0); draw=ImageDraw.Draw(stroke)
        draw.line((px-a,py-b,x-a,y-b),fill=255,width=2*r)
        for xx,yy in ((px,py),(x,y)):draw.ellipse((xx-a-r,yy-b-r,xx-a+r,yy-b+r),fill=255)
        stroke=stroke.filter(ImageFilter.GaussianBlur(max(1,r*.2)))
        self.mask.paste(255 if self.brush_mode.get()=='Add skin' else 0,box,stroke)
        self.brush_last=point; self.set_mask_status('Manual mask (edited)')
        if self.overlay_pending is None:self.overlay_pending=self.root.after(25,self.refresh_brush_overlay)
    def refresh_brush_overlay(self):
        self.overlay_pending=None
        if self.clean_after is None or self.mask is None:return
        self.after_display=self.with_overlay(self.clean_after)
        self.paint_comparison()
    def with_overlay(self,after):
        if not self.show_mask.get() or self.mask is None:return after
        overlay=self.mask.resize(after.size,Image.Resampling.BILINEAR).point([round(i*self.overlay_opacity.get()/100) for i in range(256)])
        return Image.composite(Image.new('RGB',after.size,(255,40,40)),after,overlay)
    def release_image(self,e):
        painting=self.gesture=='brush'
        self.gesture=None; self.drag_split=False; self.brush_last=None
        if painting:
            if self.overlay_pending is not None:
                self.root.after_cancel(self.overlay_pending); self.overlay_pending=None
            self.set_mask(self.mask,'Manual mask (edited)')
        self.brush_cursor(e)
    def press_image(self,e):
        x=self.view.canvasx(e.x); y=self.view.canvasy(e.y)
        ox,oy=self.image_origin
        self.drag_split=(self.compare.get()=='Split' and self.before_display is not None and abs(x-(ox+self.split*self.before_display.width))<=14 and oy<=y<=oy+self.before_display.height)
        if self.drag_split:
            self.gesture='split'; return
        if self.brush_mode.get()!='Navigate' and self.brush_point(e) is not None:
            self.remember_mask(); self.mask_ticket+=1; self.gesture='brush'; self.brush_last=None; self.show_mask.set(True)
            if self.pending is not None:self.root.after_cancel(self.pending); self.pending=None
            self.brush_paint(e); return
        self.gesture='pan'; self.view.scan_mark(e.x,e.y)
    def drag_image(self,e):
        self.cursor_position=(e.x,e.y)
        if self.gesture=='split':
            self.split=max(0.02,min(0.98,(self.view.canvasx(e.x)-self.image_origin[0])/self.before_display.width)); self.paint_comparison()
        elif self.gesture=='brush':self.brush_paint(e)
        elif self.gesture=='pan':self.view.scan_dragto(e.x,e.y,gain=1)
        self.brush_cursor(e)
    def paint_comparison(self):
        if self.before_display is None:return
        before,after=self.before_display,self.after_display
        mode='Original' if self.original_view.get() else self.compare.get()
        ox,oy=self.image_origin; self.view.delete('all')
        if mode=='Split':
            cut=round(before.width*self.split); im=after.copy(); left=self.with_overlay(before) if self.show_mask.get() else before; im.paste(left.crop((0,0,cut,before.height)),(0,0))
        else:im=before if mode=='Original' else after
        self.tkimage=ImageTk.PhotoImage(im); self.view.create_image(ox,oy,anchor='nw',image=self.tkimage)
        if mode=='Split':
            x=ox+cut; y=oy+before.height/2
            self.view.create_line(x,oy,x,oy+before.height,fill='white',width=2)
            self.view.create_oval(x-12,y-12,x+12,y+12,fill='#303030',outline='white',width=2)
            self.view.create_text(x,y,text='↔',fill='white')
            for x,anchor,label in ((ox+8,'nw','Original'),(ox+before.width-8,'ne','Processed')):
                tag=self.view.create_text(x,oy+8,anchor=anchor,text=label,fill='white',font=('Segoe UI',10,'bold'))
                l,t,r,b=self.view.bbox(tag); badge=self.view.create_rectangle(l-3,t-2,r+3,b+2,fill='#292b2d',outline=''); self.view.tag_lower(badge,tag)
        self.brush_cursor()
    def settings(self):
        s=Settings(**{k:v.get() for k,v in self.values.items()}); a=self.strength.get()/100
        return replace(s,texture=s.texture*a,dewax=s.dewax*a,grain=s.grain*a,highlights=s.highlights*a,fine=s.fine*a,contrast=s.contrast*a,sheen=s.sheen*a,organic=s.organic*a,skin_grain=s.skin_grain*a,
                       micro_detail=s.micro_detail*a,mid_detail=s.mid_detail*a,
                       even_tone=s.even_tone*a,adaptive_pores=s.adaptive_pores*a,
                       gloss=s.gloss*a,rolloff=s.rolloff*a,fill=s.fill*a,
                       chroma=50+(s.chroma-50)*a,warmth=50+(s.warmth-50)*a,tint=50+(s.tint-50)*a,
                       softness=s.softness*a,shoulder=s.shoulder*a,film_grain=s.film_grain*a)
    def reset_one(self,key):
        self.values[key].set(getattr(self.presets[self.base_preset],key)); self.slider_changed()
    def save_preset(self):
        if self.preset_error:
            return messagebox.showerror('Preset', self.preset_error)
        name=simpledialog.askstring('Save preset','Preset name:',parent=self.root)
        if not name or not name.strip():return
        name=name.strip()
        if len(name)>100 or name in PRESETS or name=='Custom': messagebox.showerror('Preset','Choose a different name'); return
        if name in self.presets and not messagebox.askyesno('Preset','Replace existing preset?'):return
        try:
            presets=dict(self.presets); presets[name]=self.settings()
            temp=self.preset_file.with_suffix('.tmp'); temp.write_text(json.dumps({k:vars(v) for k,v in presets.items() if k not in PRESETS},indent=2),encoding='utf-8'); temp.replace(self.preset_file)
            self.presets=presets; self.preset_combo.configure(values=list(presets)); self.preset.set(name); self.apply_preset()
        except OSError as e:messagebox.showerror('Save failed',str(e))
    def preset_tools(self):
        win=tk.Toplevel(self.root); win.title('Preset library'); win.transient(self.root)
        category=tk.StringVar(value='All'); choice=tk.StringVar(value=self.base_preset)
        categories=('All','Studio','Affinity Original','Affinity V2','Affinity V3','Affinity V4','Custom','Favorites')
        favorite_path=self.preset_file.with_name('favorite_presets.json')
        try: favorites=set(json.loads(favorite_path.read_text(encoding='utf-8')))
        except (OSError,ValueError,TypeError): favorites=set()
        box=ttk.Combobox(win,textvariable=category,values=categories,state='readonly'); box.pack(fill='x',padx=10,pady=8)
        names=ttk.Combobox(win,textvariable=choice,state='readonly',width=38); names.pack(fill='x',padx=10)
        def refresh(*_):
            c=category.get()
            items=[n for n in self.presets if c=='All' or (c=='Favorites' and n in favorites) or (c=='Custom' and n not in PRESETS) or (c=='Studio' and n in PRESETS and not n.startswith('Affinity ')) or (c.startswith('Affinity ') and n.startswith(c+' '))]
            names.configure(values=items)
            if choice.get() not in items: choice.set(items[0] if items else '')
        def apply():
            if choice.get() in self.presets: self.preset.set(choice.get()); self.apply_preset()
        def favorite():
            n=choice.get()
            if n not in self.presets:return
            if n in favorites:favorites.remove(n)
            else:favorites.add(n)
            try:
                tmp=favorite_path.with_suffix('.tmp'); tmp.write_text(json.dumps(sorted(favorites)),encoding='utf-8'); tmp.replace(favorite_path)
            except OSError as e:messagebox.showerror('Favorites',str(e),parent=win)
            from organic_realism.workspace import update_favorite
            update_favorite(self); refresh()
        def export_preset():
            n=choice.get()
            if n not in self.presets:return
            path=filedialog.asksaveasfilename(parent=win,defaultextension='.json',filetypes=[('Preset JSON','*.json')])
            if path:
                try:Path(path).write_text(json.dumps({n:vars(self.presets[n])},indent=2),encoding='utf-8')
                except OSError as e:messagebox.showerror('Export failed',str(e),parent=win)
        def import_preset():
            if self.preset_error:
                return messagebox.showerror('Preset', self.preset_error)
            path=filedialog.askopenfilename(parent=win,filetypes=[('Preset JSON','*.json')])
            if not path:return
            try:
                from organic_realism.preset_io import parse_presets
                incoming=parse_presets(Path(path).read_text(encoding='utf-8'))
                if any(n in self.presets for n in incoming):raise ValueError('Name already exists; rename in JSON before import')
                combined={**self.presets,**incoming}; tmp=self.preset_file.with_suffix('.tmp')
                tmp.write_text(json.dumps({k:vars(v) for k,v in combined.items() if k not in PRESETS},indent=2),encoding='utf-8'); tmp.replace(self.preset_file)
                self.presets=combined; self.preset_combo.configure(values=list(combined)); category.set('Custom'); choice.set(next(iter(incoming))); refresh()
            except (OSError,ValueError,TypeError,OverflowError,RecursionError) as e:messagebox.showerror('Import failed',str(e),parent=win)
        box.bind('<<ComboboxSelected>>',refresh); refresh()
        for title,fn in [('Apply',apply),('Toggle favorite',favorite),('Export selected',export_preset),('Import JSON',import_preset)]:
            ttk.Button(win,text=title,command=fn).pack(fill='x',padx=10,pady=4)
    def install_update(self):
        if self.busy or self.ai_installing:return
        if not messagebox.askyesno('Update','Close Studio and select a trusted release ZIP? Current image adjustments will be lost.'):return
        self.save_workspace(); subprocess.Popen([sys.executable,str(Path(__file__).resolve().parent/'update.py')]); self.root.destroy()
    def apply_preset(self,event=None):
        name=self.preset.get()
        if name not in self.presets:return
        self.base_preset=name; self.reset_preset()
    def reset_preset(self):
        self.applying=True
        try:
            self.preset.set(self.base_preset); self.strength.set(100)
            for k,v in vars(self.presets[self.base_preset]).items(): self.values[k].set(v)
        finally:self.applying=False
        self.record_controls()
        self.schedule()
    def slider_changed(self):
        if self.applying:return
        if self.preset.get()!='Custom':self.preset.set('Custom')
        self.record_controls()
        self.schedule()
    def zoom_changed(self,event=None):
        from organic_realism.workspace import parse_zoom
        try:
            if self.zoom.get().strip().lower()=='fit':self.zoom.set('Fit')
            else:self.zoom.set(f'{parse_zoom(self.zoom.get()):g}%')
        except ValueError:
            self.zoom.set(self.last_zoom); return
        self.zoom_anchor=None; self.view.xview_moveto(0); self.view.yview_moveto(0); self.schedule()
    def zoom_step(self,direction,event=None):
        if self.original is None:return 'break'
        from organic_realism.workspace import parse_zoom
        old=self.before_display
        try:factor=(old.width/self.original.width*100 if old else 100) if self.zoom.get()=='Fit' else parse_zoom(self.zoom.get())
        except ValueError:factor=100
        self.zoom_at(factor*1.15**direction,event)
        return 'break'
    def zoom_at(self,target,event=None):
        if self.original is None:return
        from organic_realism.workspace import parse_zoom
        old=self.before_display
        if old is not None:
            x=event.x if event else self.view.winfo_width()/2; y=event.y if event else self.view.winfo_height()/2
            ox,oy=self.image_origin
            self.zoom_anchor=((self.view.canvasx(x)-ox)/old.width,(self.view.canvasy(y)-oy)/old.height,x,y)
        else:self.zoom_anchor=None
        self.zoom.set(f'{parse_zoom(target):.1f}%'); self.schedule()
    def brush_cursor(self,event=None):
        self.view.delete('brush_cursor')
        if event is not None:self.cursor_position=(event.x,event.y)
        if self.cursor_position is None or self.before_display is None or self.brush_mode.get()=='Navigate' or self.gesture in ('split','pan'):return
        from types import SimpleNamespace
        x,y=self.cursor_position
        if self.brush_point(SimpleNamespace(x=x,y=y)) is None:return
        x,y=self.view.canvasx(x),self.view.canvasy(y); ox,oy=self.image_origin
        if self.compare.get()=='Split' and abs(x-(ox+self.split*self.before_display.width))<=14 and self.gesture!='brush':return
        r=self.brush_size.get()*self.before_display.width/self.original.width
        for color,width in (('#111111',3),('white',1)):
            self.view.create_oval(x-r,y-r,x+r,y+r,outline=color,width=width,tags='brush_cursor')
        self.view.create_text(x,y,text='+' if self.brush_mode.get()=='Add skin' else '−',fill='white',tags='brush_cursor')
    def hide_brush_cursor(self,event=None):
        self.cursor_position=None; self.view.delete('brush_cursor')
    def drop(self,event):
        try:
            paths=self.root.tk.splitlist(event.data)
            if paths:self.open_path(paths[0])
        except Exception as e:messagebox.showerror('Drop failed',str(e))
        return 'copy' 
    def schedule_resize(self, event=None):
        if self.engine is None or (self.pending and not self.resize_only):
            return
        if self.pending:
            self.root.after_cancel(self.pending)
        self.resize_only = True
        self.pending = self.root.after(150, self.render)

    def schedule(self):
        self.resize_only = False
        if self.pending: self.root.after_cancel(self.pending)
        self.pending=self.root.after(45,self.render)
    def open(self):
        p=filedialog.askopenfilename(filetypes=[('Images','*.png *.jpg *.jpeg *.webp *.tif *.tiff'),('All files','*.*')]);
        if p:self.open_path(p)
    def open_path(self,p):
        try:
            path = Path(p)
            original, alpha = read_image(path)
            preview = original.copy()
            preview.thumbnail((1200,1200))
            engine = Engine(np.asarray(preview,dtype=np.float32)/255, scale=preview.width/original.width)
            if self.overlay_pending is not None:self.root.after_cancel(self.overlay_pending); self.overlay_pending=None
            self.fit_source = None
            self.face_cache = None
            self.gesture=None; self.clean_after=None; self.mask_ticket+=1; self.auto_original=None
            self.original, self.alpha, self.path, self.engine = original, alpha, path, engine
            self.mask=None; self.preview_mask=None; self.full_engine=None; self.before_display=None; self.after_display=None; self.brush_mode.set("Navigate"); self.brush_last=None; self.zoom.set("Fit"); self.last_zoom='Fit'; self.zoom_anchor=None; self.view.xview_moveto(0); self.view.yview_moveto(0)
            self.preset.set('Neutral')
            self.apply_preset()
            self.status.config(text=f'{self.path.name} | {self.original.size[0]} × {self.original.size[1]}'); self.show_mask.set(False); self.set_mask_status('Mask: none (global)')
            self.active_mode = 'Global'
            if self.auto_on_open.get() or self.mask_mode.get()=='Manual': self.auto_mask(show=False)
            else: self.mask_mode.set('Global')
            self.reset_history()
        except Exception as e: messagebox.showerror('Open failed',str(e))
    def load_mask(self):
        if self.original is None:return
        p=filedialog.askopenfilename();
        if not p:return
        try:
            m=Image.open(p).convert('L');
            if m.size!=self.original.size: raise ValueError('Mask must match original image dimensions')
            self.remember_mask(); self.mask_mode.set('Manual'); self.set_mask(m,'External mask'); self.show_mask.set(True); self.schedule()
        except Exception as e: messagebox.showerror('Mask failed',str(e))
    def set_mask_status(self,text):
        self.mask_label.configure(text=text)
        self.mask_status.configure(text=text)
    def set_mask(self,m,label):
        self.active_mode = self.mask_mode.get()
        self.mask_ticket+=1
        self.mask=m
        self.preview_mask=np.asarray(m.resize((self.engine.rgb.shape[1],self.engine.rgb.shape[0]),Image.Resampling.BILINEAR),dtype=np.float32)/255
        self.set_mask_status(label)
        self.schedule()
    def controls_state(self):
        return (self.base_preset,self.preset.get(),self.strength.get(),
                {k:v.get() for k,v in self.values.items()})

    def reset_history(self):
        self.past.clear()
        self.future.clear()
        self.last_controls = self.controls_state()
        self.refresh_history()

    def refresh_history(self):
        for button,stack in ((self.undo_button,self.past),(self.redo_button,self.future)):
            button.state(['!disabled' if stack else 'disabled'])

    def push_edit(self,kind,state):
        self.past.append((kind,state))
        self.future.clear()
        # Limit the total number of steps and expensive full-size mask snapshots.
        while len(self.past)>50 or sum(k=='mask' for k,_ in self.past)>5:
            self.past.pop(0)
        self.refresh_history()

    def begin_drag(self,event):
        self.dragging_control = True
        self.drag_recorded = False

    def end_drag(self,event):
        self.dragging_control = False

    def record_controls(self):
        current = self.controls_state()
        if self.last_controls is not None and current != self.last_controls:
            if not self.dragging_control or not self.drag_recorded:
                self.push_edit('controls',self.last_controls)
                self.drag_recorded = True
        self.last_controls = current

    def mask_state(self):
        return (self.mask.copy() if self.mask is not None else None,
                self.active_mode,self.auto_original,self.show_mask.get(),
                self.mask_ticket in (self.failed_mask,self.pending_mask))

    def remember_mask(self):
        self.push_edit('mask',self.mask_state())

    def history_step(self,redo=False):
        if self.gesture=='brush' or self.dragging_control:
            return 'break'
        source,target = (self.future,self.past) if redo else (self.past,self.future)
        if not source:
            return 'break'
        kind,state = source.pop()
        if kind=='controls':
            target.append((kind,self.controls_state()))
            self.base_preset,name,strength,values = state
            self.applying = True
            try:
                self.preset.set(name)
                self.strength.set(strength)
                for key,value in values.items():
                    self.values[key].set(value)
            finally:
                self.applying = False
            self.last_controls = state
            self.schedule()
        else:
            target.append((kind,self.mask_state()))
            mask,mode,self.auto_original,overlay,blocked = state
            if mask is None:
                self.clear_mask(record=False)
            else:
                self.mask_mode.set(mode)
                self.show_mask.set(overlay)
                self.set_mask(mask,'Mask restored' if not blocked else 'Mask incomplete — run Detect again')
                if blocked:
                    self.failed_mask = self.mask_ticket
            self.smart_result = None
        self.refresh_history()
        return 'break'

    def undo_mask(self):
        return self.history_step()

    def reset_mask(self):
        if self.auto_original is not None:
            self.remember_mask(); self.set_mask(self.auto_original.copy(),'Automatic mask restored')
    def modify_mask(self,action,value=0):
        if self.mask is None:return
        self.remember_mask()
        if action=='invert': m=ImageOps.invert(self.mask)
        elif action=='feather':m=self.mask.filter(ImageFilter.GaussianBlur(value))
        elif action=='expand':m=self.mask.filter(ImageFilter.MaxFilter(2*int(value)+1))
        else:m=self.mask.filter(ImageFilter.MinFilter(2*int(value)+1))
        self.set_mask(m,'Mask: '+action)
    def mask_tools(self):
        if self.focused:
            from organic_realism.workspace import focus
            focus(self)
        self.sections['Mask Tools'][1].set(True)
        self.refresh_sections()
        self.root.update_idletasks(); self.panel_canvas.yview_moveto(1)
    def refresh_sections(self):
        from organic_realism.workspace import refresh_sections
        refresh_sections(self)
    def install_ai(self):
        if self.ai_installing:return
        if not messagebox.askyesno('AI skin model','Download MediaPipe, the skin model and Face Landmarker into a separate local environment? Internet is needed for installation only.'):return
        self.ai_installing=True; self.status.config(text='Installing AI model…'); results=queue.Queue()
        def work():
            try:
                if ai_skin.ready() and not ai_skin.FACE_MODEL.exists():
                    ai_skin.install_face_model()
                else:
                    ai_skin.setup()
                results.put(None)
            except Exception as e:results.put(str(e))
        def poll():
            try:err=results.get_nowait()
            except queue.Empty:self.root.after(150,poll); return
            self.ai_installing=False
            if err:self.status.config(text='AI setup failed'); messagebox.showerror('AI installation',err)
            else:
                self.status.config(text='AI models ready'); self.face_cache = None
                if self.mask_mode.get() in anatomy.MODES or self.mask_mode.get().startswith('Auto'):
                    self.auto_mask()
        threading.Thread(target=work,daemon=True).start(); poll()
    def auto_mask(self,show=True):
        if self.original is None:return
        mode=self.mask_mode.get()
        if mode=='Global':self.clear_mask(); return
        if mode=='Manual':
            if self.mask is None:self.empty_mask()
            else:self.mask_ticket+=1
            return
        if self.mask_ticket != self.pending_mask:
            self.remember_mask()
        mapped = mode in anatomy.MODES
        if mapped and (not ai_skin.ready() or not ai_skin.FACE_MODEL.is_file()):
            self.auto_original = None
            self.set_mask(Image.new('L',self.original.size,0),'Install / repair AI for face mapping')
            self.failed_mask = self.mask_ticket
            return
        if not ai_skin.ready():
            # Keep the existing, explicitly labeled face-only fallback available.
            if mode=='Auto – All Skin':
                self.set_mask(Image.new('L',self.original.size,0),'All Skin needs AI model — Mask tools → Install AI'); self.failed_mask=self.mask_ticket; return
            try:
                preview=self.original.copy(); preview.thumbnail((1000,1000)); mask,count=detect_skin(np.asarray(preview))
                m=Image.fromarray(np.rint(mask*255).astype('uint8')).resize(self.original.size,Image.Resampling.BILINEAR)
                self.set_mask(m,f'Legacy face mask: {count} face(s)' if count and mask.max()>.05 else 'No reliable face mask — local effects blocked'); self.auto_original=m.copy()
                if show:self.show_mask.set(True); self.toggle_overlay()
            except Exception as e:
                self.set_mask(Image.new('L',self.original.size,0),'Auto mask failed — local effects blocked'); self.failed_mask=self.mask_ticket; self.status.config(text=f'Auto mask: {e}')
            return
        self.auto_original = None
        self.set_mask(Image.new('L',self.original.size,0),'AI skin detection in progress…'); ticket=self.mask_ticket
        self.pending_mask = ticket
        image=self.original
        gpu=self.prefer_gpu.get()
        results=queue.Queue()
        cached = self.face_cache
        def work():
            try:
                if mapped:
                    if cached is not None and cached[0] is image and cached[1] == gpu:
                        result = cached[2]
                    else:
                        result = ai_skin.map_faces(image,gpu)
                else:
                    result = ai_skin.detect(image,mode=='Auto – Face Only',gpu)
                results.put((result,None))
            except Exception as e:results.put((None,str(e)))
        def poll():
            if ticket!=self.mask_ticket:return
            try:result,err=results.get_nowait()
            except queue.Empty:self.root.after(75,poll); return
            self.pending_mask = None
            if err:
                self.failed_mask = ticket
                self.set_mask_status('AI mask failed — local effects blocked'); self.status.config(text='AI mask failed. See error dialog.'); messagebox.showerror('AI mask',err); return
            m,backend=result
            if mapped:
                self.face_cache = (image,gpu,result)
                m = anatomy.select(m,mode,image.size)
                if not m.getbbox():
                    self.set_mask(m,'No mapped skin found — local effects blocked')
                    self.failed_mask = self.mask_ticket
                    return
            self.auto_original=m.copy(); self.set_mask(m,f'{mode} · {backend}' if m.getextrema()[1]>0 else 'No skin found — local effects blocked')
            if show:self.show_mask.set(True); self.toggle_overlay()
        threading.Thread(target=work,daemon=True).start(); poll()
    def toggle_overlay(self):
        if self.show_mask.get():
            if self.original is None or self.mask is None:
                self.show_mask.set(False); self.status.config(text='No mask. Select a mask mode or Load mask.')
            else:
                if self.compare.get()=='Original':self.compare.set('Processed'); self.compare_changed()
        self.schedule()
    def clear_mask(self,record=True):
        if record and self.mask is not None:
            self.remember_mask()
        self.active_mode = 'Global'
        self.mask_ticket+=1; self.mask_mode.set("Global"); self.mask=None; self.preview_mask=None; self.show_mask.set(False); self.set_mask_status('Mask: none (global)'); self.schedule()
    def render(self):
        resize = self.resize_only
        self.resize_only = False
        self.pending=None
        if self.engine is None or self.gesture=='brush':return
        try:
            from organic_realism.workspace import parse_zoom
            fit=self.zoom.get().strip().lower()=='fit'; eng=self.engine; mask=self.preview_mask
            full = not fit or self.proof_fit.get()
            if not fit:
                factor = parse_zoom(self.zoom.get()) / 100
                size = tuple(max(1, round(n*factor)) for n in self.original.size)
                if size[0]*size[1] > 64_000_000:
                    raise ValueError('Zoomed image too large. Choose lower zoom.')
            if resize and not fit and self.before_display is not None:
                self.position_preview(self.before_display)
                return
            if full:
                if self.full_engine is None:self.full_engine=Engine(np.asarray(self.original,dtype=np.float32)/255)
                eng=self.full_engine; mask=np.asarray(self.mask,dtype=np.float32)/255 if self.mask is not None else None
            else:
                self.full_engine = None
            before = self.original.copy() if full and fit else (self.original if full else output_image(eng.rgb,None))
            eng.prefer_cuda=self.render_gpu.get()
            if resize and fit and self.fit_source is not None:
                after = self.fit_source.copy()
            else:
                after = output_image(eng.render(self.settings(),mask),None)
                self.fit_source = after if fit else None
                if fit:
                    after = after.copy()
            self.render_backend.config(text=f"Render: {eng.backend}" + (f" (fallback: {eng.cuda_error})" if eng.prefer_cuda and eng.cuda_error else ""))
            w,h=max(1,self.view.winfo_width()),max(1,self.view.winfo_height())
            if fit:
                before.thumbnail((w,h),Image.Resampling.LANCZOS)
                after.thumbnail((w,h),Image.Resampling.LANCZOS)
            else:
                resample=Image.Resampling.NEAREST if factor>=1 else Image.Resampling.LANCZOS
                before=before.resize(size,resample); after=after.resize(size,resample)
            self.clean_after=after
            self.before_display,self.after_display=before,self.with_overlay(after)
            self.position_preview(before)
        except Exception as e:self.zoom_anchor=None; self.zoom.set(self.last_zoom); self.status.config(text=f'Preview: {e}')
    def position_preview(self,before):
        w,h=max(1,self.view.winfo_width()),max(1,self.view.winfo_height())
        self.image_origin=(max(0,(w-before.width)//2),max(0,(h-before.height)//2))
        self.view.configure(scrollregion=(0,0,max(w,before.width),max(h,before.height)))
        if self.zoom_anchor is not None:
            fx,fy,x,y=self.zoom_anchor; self.zoom_anchor=None
            self.view.xview_moveto((self.image_origin[0]+fx*before.width-x)/max(w,before.width)); self.view.yview_moveto((self.image_origin[1]+fy*before.height-y)/max(h,before.height))
        self.last_zoom=self.zoom.get(); self.zoom_scale_var.set(max(5,min(800,before.width/self.original.width*100))); self.paint_comparison()
    def export(self):
        if self.original is None or self.busy:return
        if self.pending_mask == self.mask_ticket:
            self.status.config(text='Wait for AI skin detection before exporting.')
            return
        if self.failed_mask == self.mask_ticket:
            if not messagebox.askyesno('Mask failed', 'Export without local effects?'):
                return
        session = (self.engine, self.mask_ticket)
        p=filedialog.asksaveasfilename(defaultextension='.png',initialfile=self.path.stem+'_realism.png',filetypes=[('PNG','*.png')]);
        if not p:return
        if session != (self.engine, self.mask_ticket) or self.busy:
            self.status.config(text='Image or mask changed. Please export again.')
            return
        source, alpha = self.path, self.alpha
        if Path(p).resolve()==self.path.resolve(): messagebox.showerror('Export','Choose a different file'); return
        original=self.original; mask=self.mask.copy() if self.mask else None; s=self.settings(); prefer_cuda=self.render_gpu.get(); results=queue.Queue()
        self.busy=True
        self.status.config(text="Exporting full resolution…")
        def work():
            try:
                eng=Engine(np.asarray(original,dtype=np.float32)/255,prefer_cuda=prefer_cuda)
                out=eng.render(s,np.asarray(mask,dtype=np.float32)/255 if mask else None); save_png(output_image(out, alpha), p, source); results.put((None,eng.backend,eng.cuda_error))
            except Exception as e: results.put((str(e),None,None))
        def poll():
            try: err,backend,fallback=results.get_nowait()
            except queue.Empty: self.root.after(100,poll); return
            self.busy=False; self.status.config(text='Export failed' if err else f'Saved {p} · {backend}' + (f' (fallback: {fallback})' if fallback else ''));
            if err: messagebox.showerror('Export failed',err)
        threading.Thread(target=work,daemon=False).start(); poll()
if __name__=='__main__':
    if TkinterDnD is not None:
        root=TkinterDnD.Tk()
    else:root=tk.Tk()
    Studio(root); root.mainloop()
