"""Local, trusted release ZIP updater. Never extracts arbitrary paths."""
from pathlib import Path, PurePosixPath
import zipfile, shutil, tempfile, sys
ROOT=Path(__file__).resolve().parent
ALLOWED={'app.py','START.bat','LAUNCH.bat','INSTALL.bat','UPDATE.bat','update.py','requirements.txt','README.md','AGENTS.md','CLAUDE.md','ARCHITECTURE.md','ROADMAP.md','TESTING.md','HANDOVER.md','PROJEKT.md','BILDBEHANDLING.md','HUDMASKERING.md','PRESETS.md','UTVECKLING.md'}
REQUIRED = {'app.py','update.py','requirements.txt','START.bat','LAUNCH.bat','INSTALL.bat','UPDATE.bat'}
REQUIRED.update('organic_realism/'+name+'.py' for name in
                '__init__ accelerated ai_skin analysis batch batch_ui diagnostics engine image_io preset_io skin workspace'.split())

def install(archive,root=ROOT):
    root=Path(root)
    with zipfile.ZipFile(archive) as z, tempfile.TemporaryDirectory() as tmp:
        stage=Path(tmp); files={}
        if sum(item.file_size for item in z.infolist()) > 50_000_000:
            raise ValueError('Unexpected release size')
        for item in z.infolist():
            if item.is_dir(): continue
            parts=PurePosixPath(item.filename).parts
            if parts and parts[0]=='OrganicRealismStudio': parts=parts[1:]
            if not parts or any(p in ('..','.','/') or ':' in p or '\\' in p for p in parts): raise ValueError('Unsafe ZIP path')
            rel=Path(*parts)
            if not (str(rel) in ALLOWED or len(parts)==2 and parts[0] in ('organic_realism','tests') and rel.suffix=='.py'): continue
            if rel in files: raise ValueError('Duplicate file')
            if item.file_size>10_000_000: raise ValueError('Unexpected file size')
            dest=stage/rel; dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(z.read(item)); files[rel]=dest
        if not {Path(name) for name in REQUIRED}<=files.keys(): raise ValueError('Not a complete Studio release')
        backup=Path(tempfile.mkdtemp(prefix='backup-',dir=root)); changed=[]
        try:
            for rel,src in files.items():
                dst=root/rel; dst.parent.mkdir(parents=True,exist_ok=True)
                if dst.exists(): (backup/rel).parent.mkdir(parents=True,exist_ok=True); shutil.copy2(dst,backup/rel)
                changed.append(rel); shutil.copy2(src,dst)
        except Exception:
            for rel in reversed(changed):
                if (backup/rel).exists(): shutil.copy2(backup/rel,root/rel)
                else: (root/rel).unlink(missing_ok=True)
            raise
        return backup
if __name__=='__main__':
    import tkinter as tk
    from tkinter import filedialog,messagebox,simpledialog
    import hashlib
    r=tk.Tk(); r.withdraw()
    p=filedialog.askopenfilename(title='Select trusted Studio release ZIP',filetypes=[('ZIP','*.zip')])
    if p:
        try:
            expected=simpledialog.askstring('Verify update','Enter the SHA-256 from the trusted release page:')
            if not expected: sys.exit(0)
            with open(p,'rb') as archive:
                if hashlib.file_digest(archive,'sha256').hexdigest()!=expected.strip().lower():
                    raise ValueError('Release checksum mismatch')
                archive.seek(0)
                b=install(archive)
            messagebox.showinfo('Updated',f'Backup: {b}\nStart LAUNCH.bat. If dependencies changed, run INSTALL.bat first.')
        except Exception as e: messagebox.showerror('Update failed',str(e)); sys.exit(1)
    r.destroy()
