"""Adaptive Studio R4 desktop workspace. UI only; rendering remains in Studio."""
import tkinter as tk
from tkinter import ttk
from pathlib import Path
import json, math
from .engine import Settings
from .anatomy import MODES

BG='#17191b'; PANEL='#25282b'; TEXT='#e5e8ed'; MUTED='#a4aab5'; ACCENT='#a9c5b4'
GROUPS=[('Light & Sheen',[('dewax','De-wax'),('highlights','Highlight reduction'),('preserve','Highlight protection'),('sheen','Local sheen reduction')]),('Skin Detail',[('texture','Microtexture'),('radius','Detail radius'),('fine','Fine detail'),('contrast','Skin contrast')]),('Organic Texture',[('organic','Organic skin texture'),('texture_scale','Texture scale'),('variation','Texture variation')]),('Photographic Grain',[('skin_grain','Skin grain'),('grain','Global grain'),('adaptive','Adaptive global grain'),('grain_size','Grain size'),('roughness','Grain roughness')])]
TIPS=dict(texture='Enhance existing skin details within the mask.',radius='Radius of existing detail enhancement in image pixels.',dewax='Reduce broad waxy highlights within the mask.',highlights='Reduce bright skin tones independently of highlight protection.',preserve='Protect highlights from De-wax.',sheen='Reduce local bright reflections on skin.',fine='Enhance fine existing texture.',contrast='Enhance medium-scale skin contrast.',organic='Add synthetic skin-like microstructure, not recovered real pores.',texture_scale='Size of synthetic texture.',variation='Variation in synthetic texture strength.',skin_grain='Grain inside the skin mask only.',grain='Film grain across the entire image.',adaptive='Luminance-dependent global grain character.',grain_size='Size of grain.',roughness='Character of grain.')
GROUPS.insert(1,('Frequency Separation',[
    ('micro_detail','Fine structure'),('mid_detail','Mid detail'),
    ('even_tone','Even tone'),('adaptive_pores','Adaptive pores')]))
TIPS.update(micro_detail='Enhance the finest existing luminance details with edge protection.',
            mid_detail='Enhance medium-sized details while protecting strong edges.',
            even_tone='Reduce broad uneven shading while retaining fine skin texture.',
            adaptive_pores='Add synthetic pores mostly on smooth areas. Texture scale and variation apply.')
GROUPS.insert(0,('Natural Light',[
    ('gloss','Broad shine'),('rolloff','Highlight roll-off'),
    ('fill','Shadow fill'),('glints','Protect glints')]))
TIPS.update(gloss='Reduce broad bright patches relative to nearby skin. Strong edges receive less correction.',
            rolloff='Gently compress bright tones above 55% luminance.',
            fill='Lift dark areas while keeping black and limiting channel clipping.',
            glints='Retain small sharp reflections when reducing broad shine or rolling off highlights.')
GROUPS.insert(0,('Skin Chromatics',[
    ('chroma','Chroma'),('warmth','Cool / warm'),('tint','Green / magenta')]))
TIPS.update(chroma='50 is neutral. Scale color intensity at fixed luma within the mask.',
            warmth='50 is neutral. Move left for cooler skin or right for warmer skin.',
            tint='50 is neutral. Move left for green or right for magenta.')
GROUPS.insert(0,('Photographic & Optical',[
    ('softness','Lens softness'),('shoulder','Film shoulder'),('film_grain','Film grain (local)')]))
TIPS.update(softness='Soften fine detail inside the mask without sampling excluded colors.',
            shoulder='Compress highlights above 65% luma with a smooth curve. Local to the mask.',
            film_grain='Add repeatable monochrome grain mainly in selected midtones. Global grain adds to this.')
ESSENTIAL={'softness','shoulder','film_grain','chroma','warmth','tint','gloss','rolloff','fill','micro_detail','adaptive_pores','dewax','highlights','texture','organic','grain','skin_grain'}

def parse_zoom(value):
    n=float(str(value).strip().rstrip('%').strip())
    if not math.isfinite(n):raise ValueError('Invalid zoom')
    return max(5,min(800,n))

def wheel_value(value,lo,hi,step,direction,shift=False):
    return round(max(lo,min(hi,value+step*direction*(5 if shift else 1))),6)

class Tooltip:
    def __init__(self,w,text):
        self.w=w; self.text=text; self.timer=None; self.win=None
        w.bind('<Enter>',self.enter,add='+'); w.bind('<Leave>',self.hide,add='+'); w.bind('<Destroy>',self.hide,add='+'); w.bind('<ButtonPress>',self.hide,add='+')
    def enter(self,e):
        self.hide(); self.timer=self.w.after(650,self.show)
    def show(self):
        self.timer=None; self.win=tk.Toplevel(self.w); self.win.overrideredirect(True)
        x,y=self.w.winfo_pointerxy(); self.win.geometry(f'+{max(0,min(x+12,self.w.winfo_screenwidth()-310))}+{max(0,min(y+20,self.w.winfo_screenheight()-90))}')
        tk.Label(self.win,text=self.text,wraplength=280,justify='left',bg='#363b3e',fg=TEXT,padx=8,pady=6).pack()
    def hide(self,e=None):
        if self.timer is not None:self.w.after_cancel(self.timer); self.timer=None
        if self.win is not None:self.win.destroy(); self.win=None

def tip(w,text):
    w.tooltip=Tooltip(w,text); return w

def button(parent,text,command,description=None):
    return tip(ttk.Button(parent,text=text,command=command,width=0),description or text)

def slider(s,parent,label,var,lo,hi,step,changed,reset=None,description=''):
    row=ttk.Frame(parent); row.pack(fill='x',pady=1); row.columnconfigure(1,weight=1)
    lab=ttk.Label(row,text=label,width=21,font=('Segoe UI',9)); lab.grid(row=0,column=0,sticky='w')
    scale=ttk.Scale(row,style='Adaptive.Horizontal.TScale',from_=lo,to=hi,variable=var,command=lambda _:changed()); scale.grid(row=0,column=1,sticky='ew',padx=4)
    scale.bind('<ButtonPress-1>',s.begin_drag,add='+')
    scale.bind('<ButtonRelease-1>',s.end_drag,add='+')
    display=tk.StringVar(value=f'{var.get():.2f}'.rstrip('0').rstrip('.'))
    last_display=[display.get()]
    entry=ttk.Entry(row,width=7,textvariable=display,justify='right'); entry.grid(row=0,column=2)
    def sync(*_):
        last_display[0]=f'{var.get():.2f}'.rstrip('0').rstrip('.'); display.set(last_display[0])
    var.trace_add('write',sync)
    def commit(e=None):
        try:
            if display.get()!=last_display[0]:
                n=float(display.get()); assert math.isfinite(n)
                n=max(lo,min(hi,n))
                if n!=var.get():var.set(n); changed()
                else:sync()
        except (ValueError,AssertionError):sync()
        return 'break' if e is not None and e.keysym=='Return' else None
    entry.bind('<Return>',commit); entry.bind('<FocusOut>',commit)
    def wheel(e):
        d=1 if getattr(e,'num',0)==4 or getattr(e,'delta',0)>0 else -1
        var.set(wheel_value(var.get(),lo,hi,step,d,bool(e.state&1))); changed(); return 'break'
    for w in (lab,scale,entry):
        tip(w,description+' Wheel: one step; Shift+wheel: five. Enter a value directly.'+(' Double-click label/slider to reset.' if reset else ''))
        for ev in ('<MouseWheel>','<Button-4>','<Button-5>'):w.bind(ev,wheel)
    if reset:
        def restore(e):reset(); return 'break'
        for w in (lab,scale):w.bind('<Double-Button-1>',restore)
    row.scale=scale; row.entry=entry; return row

def refresh_sections(s):
    for name,(body,state,header) in s.sections.items():
        if state.get():body.pack(fill='x',after=header)
        else:body.pack_forget()
        header.configure(text=('▾  ' if state.get() else '▸  ')+name)

def update_mode(s):
    essential=s.workspace_mode.get()=='Essential'
    for k,row in s.adjustment_rows.items():
        if essential and k not in ESSENTIAL:row.pack_forget()
        else:row.pack(fill='x',pady=1)
    # restore original order within each section
    for _,specs in GROUPS:
        for k,_ in specs:
            row=s.adjustment_rows[k]
            if not essential or k in ESSENTIAL:row.pack_forget(); row.pack(fill='x',pady=1)

# Explicit grid columns avoid the platform-dependent requested-size negotiation
# of ttk.Panedwindow. The sidebar must never consume the image workspace.
class WorkspaceLayout(ttk.Frame):
    HANDLE=7
    MIN_IMAGE=420
    MIN_SIDE=330
    DEFAULT_SIDE=390
    MAX_SIDE=650

    def __init__(self,parent,width=None):
        super().__init__(parent)
        # Tk's pixels-per-point varies with Windows display scaling. Allow extra
        # space for labels, editable values and slider tracks on high-DPI displays.
        ratio=max(1.0,float(self.tk.call('tk','scaling'))/1.4)
        self.min_side=min(580,round(self.MIN_SIDE*ratio))
        self.default_side=min(self.MAX_SIDE,round(self.DEFAULT_SIDE*ratio))
        self.winfo_toplevel().minsize(max(850,self.MIN_IMAGE+self.HANDLE+self.min_side),560)
        self.columnconfigure(0,weight=1,minsize=self.MIN_IMAGE)
        self.rowconfigure(0,weight=1)
        self.image_pane=None; self.side=None; self.visible=True
        try:
            width=int(width)
            if not self.min_side<=width<=self.MAX_SIDE:width=self.default_side
        except (ValueError,TypeError,OverflowError):width=self.default_side
        self.preferred_width=width
        self.handle=tk.Frame(self,bg='#424947',width=self.HANDLE,cursor='sb_h_double_arrow',takefocus=True)
        self.handle.bind('<Button-1>',self._start_drag)
        self.handle.bind('<B1-Motion>',self._drag)
        self.handle.bind('<Double-Button-1>',lambda e:self.reset_width())
        self.handle.bind('<Left>',lambda e:self.set_width(self.preferred_width+10))
        self.handle.bind('<Right>',lambda e:self.set_width(self.preferred_width-10))
        self.bind('<Configure>',lambda e:self._layout())

    def attach(self,image_pane,side):
        self.image_pane=image_pane; self.side=side
        image_pane.grid(row=0,column=0,sticky='nsew')
        # Child control requests cannot widen the side panel or the whole app.
        side.pack_propagate(False)
        self._layout()

    def _layout(self):
        if self.side is None:return
        if not self.visible:
            self.handle.grid_remove(); self.side.grid_remove()
            self.columnconfigure(1,minsize=0); self.columnconfigure(2,minsize=0)
            return
        available=self.winfo_width()
        if available<=1:available=max(850,self.winfo_toplevel().winfo_width())
        limit=max(1,available-self.MIN_IMAGE-self.HANDLE)
        actual=min(max(self.min_side,self.preferred_width),self.MAX_SIDE,limit)
        if self.side.winfo_manager() and int(self.side.cget('width')) == actual:
            return
        self.side.configure(width=actual)
        self.columnconfigure(1,minsize=self.HANDLE)
        self.columnconfigure(2,minsize=actual)
        self.handle.grid(row=0,column=1,sticky='ns')
        self.side.grid(row=0,column=2,sticky='nsew')

    def set_width(self,width):
        limit=max(self.min_side,self.winfo_width()-self.MIN_IMAGE-self.HANDLE)
        self.preferred_width=max(self.min_side,min(self.MAX_SIDE,limit,int(width)))
        self._layout()

    def reset_width(self):
        self.preferred_width=self.default_side; self._layout()

    def _start_drag(self,event):
        self.handle.focus_set(); self.drag_x=event.x_root; self.drag_width=self.side.winfo_width()

    def _drag(self,event):
        self.set_width(self.drag_width+self.drag_x-event.x_root)

    def set_visible(self,visible):
        self.visible=bool(visible); self._layout()

    def panes(self):
        return (str(self.image_pane),str(self.side)) if self.visible else (str(self.image_pane),)


def build(s):
    root=s.root; root.configure(bg=BG); style=ttk.Style(root); style.theme_use('clam')
    style.configure('.',background=PANEL,foreground=TEXT,font=('Segoe UI',10),fieldbackground=BG,bordercolor='#44494d',lightcolor=PANEL,darkcolor=PANEL,troughcolor='#3c4145',arrowcolor=TEXT)
    states = [('pressed','#40564e'),('active','#35443f'),('selected','#30463e')]
    for kind in ('TCheckbutton','TRadiobutton','TMenubutton','TEntry','TCombobox'):
        style.map(kind, background=states, foreground=[('disabled',MUTED),('!disabled',TEXT)])
    for kind in ('TCheckbutton','TRadiobutton'):
        style.configure(kind, indicatorbackground=BG, indicatorforeground=TEXT)
        style.map(kind, indicatorbackground=[('selected','#39785d'),('!selected',BG)])
    style.map('TEntry',fieldbackground=[('!disabled',BG)],selectbackground=[('focus','#40564e')],selectforeground=[('focus',TEXT)])
    root.option_add('*Menu.background',PANEL)
    root.option_add('*Menu.foreground',TEXT)
    root.option_add('*Menu.activeBackground','#40564e')
    root.option_add('*Menu.activeForeground',TEXT)
    style.configure('TButton',padding=(6,3)); style.map('TButton',background=states); style.map('TCombobox',fieldbackground=[('readonly',BG)],foreground=[('readonly',TEXT)],selectbackground=[('readonly',BG)],selectforeground=[('readonly',TEXT)])
    # Slim slider graphics use Tk images, no external assets or dependencies.
    from PIL import Image, ImageDraw, ImageTk
    track=Image.new('RGBA',(7,16)); ImageDraw.Draw(track).rounded_rectangle((0,6,6,9),radius=1,fill='#525a59')
    thumb=Image.new('RGBA',(13,16)); ImageDraw.Draw(thumb).rounded_rectangle((2,2,10,13),radius=2,fill=ACCENT)
    s.style_images=[ImageTk.PhotoImage(track,master=root),ImageTk.PhotoImage(thumb,master=root)]
    # Each new Tk interpreter has its own style elements.
    style.element_create('Adaptive.Horizontal.Scale.trough','image',s.style_images[0],border=(2,0,2,0),sticky='ew')
    style.element_create('Adaptive.Horizontal.Scale.slider','image',s.style_images[1],sticky='')
    style.layout('Adaptive.Horizontal.TScale',[('Adaptive.Horizontal.Scale.trough',{'sticky':'ew','children':[('Adaptive.Horizontal.Scale.slider',{'side':'left','sticky':''})]})])
    style.configure('TScrollbar',background='#44494d',troughcolor=BG,bordercolor=BG,lightcolor='#44494d',darkcolor='#44494d',arrowcolor=MUTED,width=10); style.map('TScrollbar',background=[('active','#65706c')])
    style.configure('TScale',background=PANEL); style.configure('Heading.TLabel',foreground=ACCENT,font=('Segoe UI',10,'bold')); style.configure('Section.TButton',anchor='w',padding=(4,3)); style.configure('Muted.TLabel',foreground=MUTED)
    root.option_add('*TCombobox*Listbox.background',BG); root.option_add('*TCombobox*Listbox.foreground',TEXT)
    s.workspace_path=Path(__file__).resolve().parents[1]/'workspace.json'
    try:cfg=json.loads(s.workspace_path.read_text(encoding='utf-8')); cfg=cfg if isinstance(cfg,dict) else {}
    except (OSError,ValueError):cfg={}
    try:root.geometry(cfg.get('geometry','1250x800'))
    except (tk.TclError,TypeError):pass
    root.columnconfigure(0,weight=1); root.rowconfigure(2,weight=1)
    title=ttk.Frame(root,padding=(10,5)); title.grid(row=0,column=0,sticky='ew'); ttk.Label(title,text='AiSpheria',font=('Segoe UI',15,'bold')).pack(side='left'); ttk.Label(title,text='  Organic Realism Studio  ·  V0.19.0',style='Muted.TLabel').pack(side='left'); ttk.Label(title,text='ADAPTIVE STUDIO',style='Heading.TLabel').pack(side='right')
    bar=ttk.Frame(root,padding=(5,4)); bar.grid(row=1,column=0,sticky='ew')
    for name,fn,desc in [('Open image',s.open,'Open a portrait or drag it onto the image.'),('Batch…',s.batch_tools,'Process a folder of images.'),('Install update',s.install_update,'Install a trusted release ZIP.')]:button(bar,name,fn,desc).pack(side='left',padx=2)
    s.original_view=tk.BooleanVar(); s.compare=tk.StringVar(value='Split')
    for mode in ('Original','Split','Processed'):
        tip(ttk.Radiobutton(bar,text=mode,variable=s.compare,value=mode,command=s.compare_changed),'Choose '+mode+' preview.').pack(side='left',padx=4)
    button(bar,'Export PNG',s.export,'Export full resolution without the overlay.').pack(side='right',padx=2)
    button(bar,'Help',lambda:help_window(s),'Open help (F1).').pack(side='right',padx=2)
    button(bar,'Focus',lambda:focus(s),'Hide or restore adjustments. Tab when image has focus.').pack(side='right',padx=2)
    button(bar,'Reset layout',lambda:reset_layout(s),'Restore image and default sidebar width.').pack(side='right',padx=2)
    # Keep primary actions visible and move secondary controls to a menu.
    controls = list(bar.winfo_children())
    more = ttk.Menubutton(bar, text='More')
    menu = tk.Menu(more, tearoff=False)
    more.configure(menu=menu)
    s.toolbar, s.more_menu = bar, menu
    s.undo_button = button(bar,'Undo',s.history_step,'Undo the last edit (Ctrl+Z)')
    s.redo_button = button(bar,'Redo',lambda:s.history_step(True),'Redo the last edit (Ctrl+Y or Ctrl+Shift+Z)')
    for action in (s.undo_button,s.redo_button):
        action.pack(side='left',before=controls[1],padx=2)
    root.bind('<Control-z>',lambda e:s.history_step())
    root.bind('<Control-y>',lambda e:s.history_step(True))
    root.bind('<Control-Shift-Z>',lambda e:s.history_step(True))
    secondary = [*controls[1:6], *controls[7:]]
    for widget in secondary:
        menu.add_command(label=widget.cget('text'), command=widget.invoke)
    def reflow(event):
        required = sum(w.winfo_reqwidth()+8 for w in controls+[s.undo_button,s.redo_button]) + 10
        compact = event.width < required
        if compact == bool(more.winfo_manager()):
            return
        if compact:
            for widget in secondary:
                widget.pack_forget()
            more.pack(side='left', padx=4)
        else:
            more.pack_forget()
            for widget in secondary:
                widget.pack(side='left' if widget in controls[:6] else 'right', padx=2)
    bar.bind('<Configure>', reflow)
    split=WorkspaceLayout(root,cfg.get('width')); split.grid(row=2,column=0,sticky='nsew'); s.workspace_split=split
    pane=ttk.Frame(split); pane.columnconfigure(0,weight=1); pane.rowconfigure(0,weight=1)
    s.view=tk.Canvas(pane,background=BG,highlightthickness=0,takefocus=True); s.view.grid(row=0,column=0,sticky='nsew')
    xs=ttk.Scrollbar(pane,orient='horizontal',command=s.view.xview); xs.grid(row=1,column=0,sticky='ew'); ys=ttk.Scrollbar(pane,orient='vertical',command=s.view.yview); ys.grid(row=0,column=1,sticky='ns'); s.view.configure(xscrollcommand=xs.set,yscrollcommand=ys.set)
    s.view.create_text(20,20,anchor='nw',text='Open or drop an AI portrait here',fill=TEXT)
    s.cursor_position=None; s.last_zoom='Fit'; s.zoom_anchor=None
    def press(e):s.view.focus_set(); s.press_image(e)
    for ev,fn in [('<ButtonPress-1>',press),('<B1-Motion>',s.drag_image),('<ButtonRelease-1>',s.release_image),('<Motion>',s.brush_cursor),('<Leave>',s.hide_brush_cursor),('<MouseWheel>',lambda e:s.zoom_step(1 if e.delta>0 else -1,e)),('<Button-4>',lambda e:s.zoom_step(1,e)),('<Button-5>',lambda e:s.zoom_step(-1,e))]:s.view.bind(ev,fn)
    foot=ttk.Frame(pane,padding=4); foot.grid(row=2,column=0,columnspan=2,sticky='ew'); foot.columnconfigure(4,weight=1)
    s.zoom_toolbar=foot
    for col,(name,fn,desc) in enumerate([('−',lambda:s.zoom_step(-1),'Zoom out around the image center.'),('Fit',lambda:(s.zoom.set('Fit'),s.zoom_changed()),'Fit the entire image into the workspace.'),('+',lambda:s.zoom_step(1),'Zoom in around the image center.')]):button(foot,name,fn,desc).grid(row=0,column=col,padx=2)
    zoom=tip(ttk.Entry(foot,width=9,textvariable=s.zoom),'Enter any zoom from 5 to 800%, or Fit. Press Enter.'); zoom.grid(row=0,column=3,padx=4); zoom.bind('<Return>',s.zoom_changed)
    s.zoom_scale_var=tk.DoubleVar(value=100)
    zoom_range=tip(ttk.Scale(foot,style='Adaptive.Horizontal.TScale',from_=5,to=800,variable=s.zoom_scale_var,command=lambda v:s.zoom_at(float(v)),length=105),'Continuous zoom from 5 to 800%. Scroll on image to zoom at pointer.'); zoom_range.grid(row=0,column=4,sticky='ew',padx=5)
    button(foot,'Mask Tools',s.mask_tools,'Jump to integrated mask controls.').grid(row=0,column=5)
    side=ttk.Frame(split,width=390); s.side=side; s.focused=False; split.attach(pane,side)
    top=ttk.Frame(side,padding=(10,6)); top.pack(fill='x'); tip(ttk.Label(top,text='PRESETS',style='Heading.TLabel'),'Choose or save a treatment. Default restores the base preset.').pack(anchor='w')
    pr=ttk.Frame(top); pr.pack(fill='x',pady=3); pr.columnconfigure(0,weight=1); s.preset=tk.StringVar(value='Realism Master'); s.preset_combo=tip(ttk.Combobox(pr,textvariable=s.preset,values=list(s.presets),state='readonly',width=1),'Choose preset. Changes become Custom.'); s.preset_combo.grid(row=0,column=0,sticky='ew'); s.preset_combo.bind('<<ComboboxSelected>>',s.apply_preset)
    button(pr,'Default',s.reset_preset,'Restore selected base preset.').grid(row=0,column=1,padx=3)
    s.favorite_button=button(pr,'☆',lambda:favorite(s),'Toggle favorite for the selected base preset.'); s.favorite_button.grid(row=0,column=2)
    s.preset.trace_add('write',lambda *_:update_favorite(s)); update_favorite(s)
    row=ttk.Frame(top); row.pack(fill='x'); button(row,'Library…',s.preset_tools,'Categories, favorites and JSON import/export.').pack(side='left'); button(row,'Save preset',s.save_preset,'Save current values under a new name.').pack(side='right')
    slider(s,top,'Overall strength',s.strength,0,100,1,s.slider_changed,lambda:(s.strength.set(100),s.slider_changed()),'Scale effect strengths; preserves size and character parameters.')
    s.proof_fit = tk.BooleanVar(value=False)
    proof = ttk.Checkbutton(top,text='Full resolution in Fit',variable=s.proof_fit,command=s.schedule)
    tip(proof,'Render the export pixels before shrinking to Fit. Slower on large images.').pack(anchor='w')
    scroll=ttk.Frame(side); scroll.pack(fill='both',expand=True); canvas=tk.Canvas(scroll,bg=PANEL,highlightthickness=0,width=365); s.panel_canvas=canvas; canvas.pack(side='left',fill='both',expand=True); sb=ttk.Scrollbar(scroll,orient='vertical',command=canvas.yview); sb.pack(side='right',fill='y'); canvas.configure(yscrollcommand=sb.set)
    content=ttk.Frame(canvas,padding=(9,3)); cid=canvas.create_window(0,0,anchor='nw',window=content); canvas.bind('<Configure>',lambda e:canvas.itemconfigure(cid,width=e.width)); content.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
    s.sections={}; saved=cfg.get('sections',{}); saved=saved if isinstance(saved,dict) else {}
    def section(name,default=True):
        frame=ttk.Frame(content); frame.pack(fill='x',pady=(2,0)); state=tk.BooleanVar(value=bool(saved.get(name,default))); header=tip(ttk.Button(frame,style='Section.TButton',command=lambda:(state.set(not state.get()),s.refresh_sections())),'Expand or collapse '+name); header.pack(fill='x'); body=ttk.Frame(frame,padding=(2,3)); s.sections[name]=(body,state,header); return body
    smart=section('Smart Adjust'); s.smart_result=None; s.smart_intensity=tk.DoubleVar(value=75); s.smart_summary=tk.StringVar(value='Analyze masked skin for a suggested treatment.')
    slider(s,smart,'Suggestion intensity',s.smart_intensity,0,100,1,s.smart_refresh,None,'Scale recommended adjustments.')
    rr=ttk.Frame(smart); rr.pack(fill='x'); button(rr,'Analyze',s.smart_adjust,'Analyze original preview and mask; does not change settings.').pack(side='left'); s.smart_apply_button=button(rr,'Apply as Custom',s.smart_apply,'Apply recommendations without changing saved presets.'); s.smart_apply_button.pack(side='right'); s.smart_apply_button.state(['disabled']); ttk.Label(smart,textvariable=s.smart_summary,wraplength=330,style='Muted.TLabel').pack(anchor='w',pady=3)
    tip(ttk.Label(content,text='ADJUSTMENTS',style='Heading.TLabel'),'Fine-tune local skin and photographic grain.').pack(anchor='w',pady=(7,2)); s.values={}; s.labels={}; s.adjustment_rows={}; s.advanced_window=None
    for name,specs in GROUPS:
        body=section(name)
        for key,label in specs:
            lo,hi,step=(.5,12,.1) if key=='radius' else ((.5,4,.1) if key in ('grain_size','texture_scale') else (0,100,1)); v=tk.DoubleVar(value=getattr(Settings(),key)); s.values[key]=v; s.adjustment_rows[key]=slider(s,body,label,v,lo,hi,step,s.slider_changed,lambda k=key:s.reset_one(k),TIPS[key])
    mask=section('Mask Tools',True)
    modes=tip(ttk.Combobox(mask,textvariable=s.mask_mode,values=['Auto – All Skin','Auto – Face Only',*MODES,'Manual','Global'],state='readonly'),'Protected face and regional modes exclude eyes, brows, lips and non-skin. Inspect the overlay before export.'); modes.pack(fill='x'); modes.bind('<<ComboboxSelected>>',lambda _:s.auto_mask())
    for text,var,fn,desc in [('Auto mask on open',s.auto_on_open,None,'Detect skin when loading an image.'),('Show mask overlay',s.show_mask,s.toggle_overlay,'Show the red mask; display only.'),('Prefer GPU mask',s.prefer_gpu,None,'Experimental AI delegate; separate from CUDA render.')]:tip(ttk.Checkbutton(mask,text=text,variable=var,command=fn),desc).pack(anchor='w')
    s.mask_label=ttk.Label(mask,text='Mask: none (global)',wraplength=330,style='Muted.TLabel'); s.mask_label.pack(anchor='w')
    brush=tip(ttk.Combobox(mask,textvariable=s.brush_mode,values=['Navigate','Add skin','Remove skin'],state='readonly'),'Paint or navigate. Split handle always takes priority.'); brush.pack(fill='x'); brush.bind('<<ComboboxSelected>>',lambda _:s.brush_cursor())
    slider(s,mask,'Brush radius (px)',s.brush_size,5,150,1,s.brush_cursor,None,'Radius in original image pixels.'); slider(s,mask,'Overlay opacity',s.overlay_opacity,0,100,1,s.schedule,None,'Opacity of red display overlay.')
    for items in [[('Detect / apply',s.auto_mask,'Recalculate the mask using the selected mask mode.'),('Load mask',s.load_mask,'Load a grayscale mask matching original image dimensions.'),('Clear',s.clear_mask,'Remove the mask and switch to Global treatment.')],[('Empty',s.empty_mask,'Start a manual mask with all local effects blocked.'),('Restore',s.reset_mask,'Restore the last automatically detected mask.')],[('Invert',lambda:s.modify_mask('invert'),'Swap treated and protected mask areas.'),('Install / repair AI',s.install_ai,'Install or repair the local AI model. Internet needed only for setup.')]]:
        rr=ttk.Frame(mask); rr.pack(fill='x',pady=2)
        for label,fn,desc in items:button(rr,label,fn,desc).pack(side='left',fill='x',expand=True,padx=1)
    amount=tk.DoubleVar(value=3); slider(s,mask,'Mask radius (px)',amount,1,15,1,lambda:None,None,'Radius used by Feather, Expand and Shrink.')
    rr=ttk.Frame(mask); rr.pack(fill='x')
    for name,desc in [('feather','Soften mask edges using the radius above.'),('expand','Grow the treated area using the radius above.'),('shrink','Contract the treated area using the radius above.')]:button(rr,name.title(),lambda n=name:s.modify_mask(n,round(amount.get())),desc).pack(side='left',fill='x',expand=True)
    mode=ttk.Frame(side,padding=5); mode.pack(fill='x'); s.workspace_mode=tk.StringVar(value=cfg.get('mode','Professional') if cfg.get('mode') in ('Essential','Professional') else 'Professional')
    for name in ('Essential','Professional'):tip(ttk.Radiobutton(mode,text=name,variable=s.workspace_mode,value=name,command=s.update_workspace_mode),'Show '+name.lower()+' controls.').pack(side='left',padx=5)
    s.refresh_sections(); s.update_workspace_mode()
    status=ttk.Frame(root,padding=(8,4)); status.grid(row=3,column=0,sticky='ew')
    s.render_backend=ttk.Label(status,text='Render: CPU'); s.render_backend.pack(side='right')
    tip(ttk.Checkbutton(status,text='CUDA render',variable=s.render_gpu,command=s.change_backend),'Use CUDA for rendering when available; falls back to CPU.').pack(side='right',padx=8)
    s.mask_status=tip(ttk.Label(status,text='Mask: none (global)',style='Muted.TLabel',width=31),'Current mask status. See Mask Tools for complete information.'); s.mask_status.pack(side='right',padx=8)
    s.status=ttk.Label(status,text='Ready'); s.status.pack(side='left',fill='x',expand=True)
    def panel_wheel(e):
        canvas.yview_scroll(-1 if getattr(e,'num',0)==4 or getattr(e,'delta',0)>0 else 1,'units'); return 'break'
    def attach(w):
        if not isinstance(w,(ttk.Scale,ttk.Entry,ttk.Combobox,ttk.Label)) or not w.bind('<MouseWheel>'):
            for ev in ('<MouseWheel>','<Button-4>','<Button-5>'):
                if not w.bind(ev):w.bind(ev,panel_wheel)
        for child in w.winfo_children():attach(child)
    attach(content); attach(canvas)
    root.bind('<F1>',lambda e:help_window(s)); s.view.bind('<Tab>',lambda e:(focus(s),'break')[1])
    try: from tkinterdnd2 import TkinterDnD,DND_FILES
    except ImportError: TkinterDnD=None
    if TkinterDnD is not None and hasattr(root,'TkdndVersion'):
        for w in (root,s.view,bar,pane):w.drop_target_register(DND_FILES); w.dnd_bind('<<Drop>>',s.drop)
    root.update_idletasks(); split._layout()
    def save_workspace():
        try:
            data={'geometry':root.geometry(),'width':split.preferred_width,'sections':{n:v.get() for n,(_,v,_) in s.sections.items()},'mode':s.workspace_mode.get()}; tmp=s.workspace_path.with_suffix('.tmp'); tmp.write_text(json.dumps(data),encoding='utf-8'); tmp.replace(s.workspace_path)
        except OSError:pass
    s.save_workspace=save_workspace
    def close():
        if s.busy or s.ai_installing:
            s.status.config(text='Waiting for the current job before closing…')
            if not getattr(s, 'closing', False):
                s.closing = True
                def wait_for_job():
                    if s.busy or s.ai_installing:
                        root.after(100, wait_for_job)
                    else:
                        s.closing = False
                        close()
                root.after(100, wait_for_job)
            return
        save_workspace(); root.destroy()
    root.protocol('WM_DELETE_WINDOW',close)

def focus(s):
    s.focused=not s.focused
    s.workspace_split.set_visible(not s.focused)

def reset_layout(s):
    s.focused=False
    s.workspace_split.set_visible(True)
    s.workspace_split.reset_width()


def update_favorite(s):
    p=s.preset_file.with_name('favorite_presets.json')
    try:names=set(json.loads(p.read_text(encoding='utf-8')))
    except (OSError,ValueError,TypeError):names=set()
    s.favorite_button.configure(text='★' if (s.base_preset if s.preset.get()=='Custom' else s.preset.get()) in names else '☆')

def favorite(s):
    p=s.preset_file.with_name('favorite_presets.json')
    try:names=set(json.loads(p.read_text(encoding='utf-8')))
    except (OSError,ValueError,TypeError):names=set()
    n=s.base_preset
    if n in names:names.remove(n); msg='Removed favorite: '
    else:names.add(n); msg='Added favorite: '
    try:p.write_text(json.dumps(sorted(names)),encoding='utf-8'); s.status.config(text=msg+n); update_favorite(s)
    except OSError as e:s.status.config(text=str(e))

def help_window(s):
    w=tk.Toplevel(s.root); w.title('Adaptive Studio · Help'); w.geometry('650x650'); w.configure(bg=PANEL)
    text=tk.Text(w,wrap='word',bg=PANEL,fg=TEXT,padx=14,pady=12,font=('Segoe UI',11)); scroll=ttk.Scrollbar(w,command=text.yview); scroll.pack(side='right',fill='y'); text.pack(fill='both',expand=True); text.configure(yscrollcommand=scroll.set)
    text.insert('end','ADAPTIVE STUDIO — QUICK GUIDE\n\nOpen or drop an image. Choose a preset, inspect skin mask, compare using Split. Default restores base preset. Smart Adjust analyzes masked skin; Apply as Custom commits suggestions.\n\nWheel over slider: adjust. Shift+wheel: five steps. Type numerical values; Enter commits. Double-click labels or sliders to reset to preset. Wheel over image: zoom around pointer; Fit or type 5–800%. Full resolution in Fit renders at export resolution before resizing. Turn it off for faster edits. Navigate to pan. Add/Remove skin paints the mask; ring shows radius and split line has priority. Tab when image has focus toggles panels. Drag the divider to resize; double-click it or use Reset layout to restore the default width. F1 opens help.\n\nGlobal Grain affects the entire image. All local skin controls respect the mask. CUDA render is independent from GPU mask detection.\n\nMASK TOOLS\n\nProtected face combines skin and facial landmarks. Forehead, Cheeks, Nose and Chin isolate regions across up to five faces. Eyes, brows and lips are excluded. Check the overlay and use Add/Remove skin to correct it. Changing region replaces edits. Install / repair AI downloads the two required models. Global grain still affects protected areas.\n\nAuto – All Skin selects face and body skin; Face Only selects face skin. Manual lets you paint your own mask, and Global treats the entire image. Load mask accepts a grayscale image matching the original dimensions. Empty blocks all local effects until you paint. Clear switches to Global. Undo (Ctrl+Z) and Redo (Ctrl+Y) cover adjustments and masks. History resets on image change. Restore returns to the last automatic mask. Invert swaps treatment and protection. Feather softens edges, Expand grows and Shrink contracts the mask. The mask radius controls all three. Overlay opacity changes only the display. Install / repair AI sets up the local model; no image upload occurs.\n\nADJUSTMENT REFERENCE\n\n'+'\n\n'.join(f'{label}: {TIPS[key]}' for _,items in GROUPS for key,label in items)); text.configure(state='disabled'); return w
