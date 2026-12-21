"""Tk batch window: all Tk calls on UI thread, processing in one worker."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from threading import Thread, Event
from queue import Queue, Empty
from pathlib import Path
import json
from dataclasses import asdict
from .anatomy import MODES
from .batch import BatchOptions, discover, run


def open_batch(studio):
    if studio.busy or studio.ai_installing: return
    win=tk.Toplevel(studio.root); win.title('Batch processing'); win.transient(studio.root); win.grab_set()
    panel=ttk.Frame(win,padding=12); panel.pack(fill='both',expand=True); panel.columnconfigure(1,weight=1)
    source=tk.StringVar(); dest=tk.StringVar(); preset=tk.StringVar(value='Current settings'); mode=tk.StringVar(value='Auto – All Skin'); smart=tk.BooleanVar(value=False); intensity=tk.DoubleVar(value=75); cuda=tk.BooleanVar(value=studio.render_gpu.get()); gpu=tk.BooleanVar(value=studio.prefer_gpu.get())
    for row,label,var in [(0,'Input folder',source),(1,'Output folder',dest)]:
        ttk.Label(panel,text=label).grid(row=row,column=0,sticky='w'); ttk.Entry(panel,textvariable=var,width=48).grid(row=row,column=1,sticky='ew',padx=5)
        def browse(v=var):
            p=filedialog.askdirectory(parent=win)
            if p:v.set(p)
        ttk.Button(panel,text='Browse…',command=browse).grid(row=row,column=2)
    ttk.Label(panel,text='Preset').grid(row=2,column=0,sticky='w'); ttk.Combobox(panel,textvariable=preset,values=['Current settings']+list(studio.presets),state='readonly').grid(row=2,column=1,sticky='ew')
    ttk.Label(panel,text='Mask').grid(row=3,column=0,sticky='w'); ttk.Combobox(panel,textvariable=mode,values=['Auto – All Skin','Auto – Face Only',*MODES,'Global'],state='readonly').grid(row=3,column=1,sticky='ew')
    ttk.Checkbutton(panel,text='Smart Adjust per image (replaces preset)',variable=smart).grid(row=4,column=0,columnspan=3,sticky='w')
    ttk.Label(panel,text='Smart intensity (%)').grid(row=5,column=0,sticky='w'); ttk.Scale(panel,from_=0,to=100,variable=intensity).grid(row=5,column=1,sticky='ew')
    ttk.Checkbutton(panel,text='CUDA render',variable=cuda).grid(row=6,column=0,sticky='w'); ttk.Checkbutton(panel,text='Prefer GPU mask',variable=gpu).grid(row=6,column=1,sticky='w')
    ttk.Label(panel,text='Full-resolution PNG · top-level files only · no overwrite\nFresh mask per image; current manual mask is not reused.').grid(row=7,column=0,columnspan=3,sticky='w',pady=6)
    progress=ttk.Progressbar(panel); progress.grid(row=8,column=0,columnspan=3,sticky='ew'); status=tk.StringVar(value='Ready'); ttk.Label(panel,textvariable=status).grid(row=9,column=0,columnspan=3,sticky='w')
    log=tk.Text(panel,width=76,height=12,wrap='word',state='disabled'); log.grid(row=10,column=0,columnspan=3,sticky='nsew'); panel.rowconfigure(10,weight=1)
    cancel=Event(); events=Queue(); active=False; report=[]
    def append(text):
        log.configure(state='normal'); log.insert('end',text+'\n'); log.see('end'); log.configure(state='disabled')
    def stop():
        if active: cancel.set(); status.set('Stopping after current operation…')
        else: win.destroy()
    def save_report():
        p=filedialog.asksaveasfilename(parent=win,defaultextension='.json',filetypes=[('JSON','*.json')],initialfile='batch-report.json')
        if p:
            try:
                with open(p,'x',encoding='utf-8') as f:json.dump(report,f,ensure_ascii=False,indent=2)
            except OSError as exc:messagebox.showerror('Report',str(exc),parent=win)
    def poll():
        nonlocal active, report
        try:
            while True:
                e=events.get_nowait()
                if e[0]=='progress': progress.configure(maximum=e[2],value=e[1]); status.set(f'{e[1]+1}/{e[2]}: {e[3]}')
                elif e[0]=='result':
                    r=e[1]; append(f'{Path(r.source).name}: {r.status} — {r.detail}'+(f' → {Path(r.output).name}' if r.output else '')); progress.step(1)
                elif e[0]=='done':
                    rows,total,stopped=e[1]; report=[asdict(r) for r in rows]; saved=sum(r.status=='saved' for r in rows); status.set(f'{"Cancelled" if stopped else "Finished"}: {saved} saved, {len(rows)-saved} failed, {total-len(rows)} unprocessed'); finish(); return
                elif e[0]=='error': status.set('Batch failed'); append(e[1]); finish(); return
        except Empty: win.after(60,poll)
    def finish():
        nonlocal active
        active=False; studio.busy=False; start.configure(state='normal'); close.configure(text='Close'); report_button.configure(state='normal' if report else 'disabled')
    def begin():
        nonlocal active,report
        try:
            if not source.get() or not dest.get():raise ValueError('Choose both folders')
            src,out=source.get(),dest.get(); files=discover(src,out)
            if not files:raise ValueError('No supported images in folder')
            opts=BatchOptions(studio.settings() if preset.get()=='Current settings' else studio.presets[preset.get()],mode.get(),smart.get(),intensity.get()/100,cuda.get(),gpu.get())
            if opts.smart and opts.mode=='Global':raise ValueError('Smart Adjust needs a skin mask')
            from . import ai_skin
            if opts.mode in MODES and (not ai_skin.ready() or not ai_skin.FACE_MODEL.is_file()):
                raise ValueError('Install both models in Mask Tools first')
            if opts.mode=='Auto – All Skin' and not ai_skin.ready():raise ValueError('Install AI model first in Mask Tools')
        except Exception as exc:messagebox.showerror('Batch',str(exc),parent=win);return
        active=True; studio.busy=True; cancel.clear(); report=[]; start.configure(state='disabled'); report_button.configure(state='disabled'); close.configure(text='Cancel'); append(f'Starting {len(files)} images')
        def worker():
            try:events.put(('done',run(src,out,opts,cancel,events.put)))
            except Exception as exc:events.put(('error',str(exc)))
        Thread(target=worker,daemon=True).start(); poll()
    start=ttk.Button(panel,text='Start batch',command=begin); start.grid(row=11,column=0,sticky='ew',pady=8)
    report_button=ttk.Button(panel,text='Save report…',command=save_report,state='disabled'); report_button.grid(row=11,column=1,sticky='ew',padx=5)
    close=ttk.Button(panel,text='Close',command=stop); close.grid(row=11,column=2,sticky='ew'); win.protocol('WM_DELETE_WINDOW',stop)
    return win
