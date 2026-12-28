"""Local, trusted release ZIP updater. Never extracts arbitrary paths."""
from pathlib import Path, PurePosixPath
import zipfile, shutil, tempfile, sys
import hashlib, json, os, re, subprocess, urllib.request
ROOT=Path(__file__).resolve().parent
ALLOWED={'RELEASE_NOTES.md','PERFORMANCE.md','app.py','START.bat','LAUNCH.bat','INSTALL.bat','UPDATE.bat','update.py','requirements.txt','README.md','AGENTS.md','CLAUDE.md','ARCHITECTURE.md','ROADMAP.md','TESTING.md','HANDOVER.md','PROJEKT.md','BILDBEHANDLING.md','HUDMASKERING.md','PRESETS.md','UTVECKLING.md'}
REQUIRED = {'app.py','update.py','requirements.txt','START.bat','LAUNCH.bat','INSTALL.bat','UPDATE.bat'}
REQUIRED.update('organic_realism/'+name+'.py' for name in
                '__init__ accelerated ai_requirements ai_skin anatomy analysis batch batch_ui benchmark calibrate diagnostics engine image_io preset_io skin workspace'.split())

# Public half of the release signing key, for example 'ssh-ed25519 AAAA...'. While empty, only the checksum is verified.
# See "Signed releases" in README.md.
SIGNING_KEY = ''
SIGNING_NAMESPACE = 'organic-realism-studio'


def verify_signature(path):
    """With a configured key, require NAME.zip.sig made by that key. Protects even if the GitHub account is taken over."""
    if not SIGNING_KEY:
        return
    signature = Path(str(path)+'.sig')
    if not signature.is_file():
        raise ValueError(f'Download {signature.name} from the release page to the same folder.')
    tool = Path(os.environ.get('SystemRoot',r'C:\Windows'))/'System32'/'OpenSSH'/'ssh-keygen.exe' if os.name=='nt' else 'ssh-keygen'
    with tempfile.TemporaryDirectory() as tmp, open(path,'rb') as archive:
        signers = Path(tmp)/'signers'
        signers.write_text(f'release {SIGNING_KEY}\n',encoding='utf-8')
        try:
            result = subprocess.run([str(tool),'-Y','verify','-f',str(signers),'-I','release','-n',SIGNING_NAMESPACE,
                                     '-s',str(signature)],stdin=archive,capture_output=True,timeout=60)
        except FileNotFoundError:
            raise ValueError('Install the Windows feature "OpenSSH Client" to verify the release signature.')
    if result.returncode:
        raise ValueError('The release signature is not valid. Do not install this file.')


def parse_version(notes):
    match = re.match(r'# AiSpheria Organic Realism Studio (\d+)\.(\d+)\.(\d+)\s',notes)
    return tuple(map(int,match.groups())) if match else None


def installed_version(root=ROOT):
    try:
        return parse_version((Path(root)/'RELEASE_NOTES.md').read_text(encoding='utf-8'))
    except OSError:
        return None


def archive_version(path):
    with zipfile.ZipFile(path) as z:
        for name in ('OrganicRealismStudio/RELEASE_NOTES.md','RELEASE_NOTES.md'):
            if name in z.namelist():
                with z.open(name) as notes:
                    return parse_version(notes.read(2000).decode('utf-8','replace'))
    return None


def is_downgrade(path,root=ROOT):
    """True for an older release, and for one whose version cannot be read."""
    new,current = archive_version(path),installed_version(root)
    return new is None or current is not None and new < current


def official_digest(filename):
    """Read only public metadata for an exact release asset, never upload contents."""
    match = re.fullmatch(r'AiSpheria-Organic-Realism-Studio-(v[0-9]+\.[0-9]+\.[0-9]+)\.zip', filename)
    if not match:
        raise ValueError('Select the original Studio ZIP filename.')
    url = 'https://api.github.com/repos/Astraltrance/AiSpheria-Organic-Realism-Studio/releases/tags/' + match[1]
    with urllib.request.urlopen(url,timeout=12) as response:
        release = json.loads(response.read(2_000_000))
    if release['tag_name'] != match[1] or release['draft'] or release['prerelease']:
        raise ValueError('Expected a published stable release.')
    for asset in release['assets']:
        digest = asset.get('digest') or ''
        if asset['name'] == filename and re.fullmatch('sha256:[0-9a-f]{64}',digest):
            return digest[7:]
    raise ValueError('No matching official asset checksum.')


def verified_install(path, expected, root=ROOT):
    with open(path,'rb') as archive:
        if hashlib.file_digest(archive,'sha256').hexdigest() != expected.strip().lower():
            raise ValueError('Release checksum mismatch')
        archive.seek(0)
        return install(archive,root)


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
    r=tk.Tk(); r.withdraw()
    p=filedialog.askopenfilename(title='Select trusted Studio release ZIP',filetypes=[('ZIP','*.zip')])
    if p:
        try:
            if messagebox.askyesno('Verify update','Check the official release checksum online at GitHub? Choose No to enter it manually.'):
                expected=official_digest(Path(p).name)
            else:
                expected=simpledialog.askstring('Verify update','Enter the SHA-256 from the trusted release page:')
                if not expected: sys.exit(0)
            verify_signature(p)
            if is_downgrade(p) and not messagebox.askyesno('Older version',
                    'This release is older than the installed version, or its version is unknown. Older versions can have known security problems. Install anyway?',
                    icon='warning',default='no'):
                sys.exit(0)
            b=verified_install(p,expected)
            messagebox.showinfo('Updated',f'Backup: {b}\nStart LAUNCH.bat. If dependencies changed, run INSTALL.bat first.')
        except Exception as e: messagebox.showerror('Update failed',str(e)); sys.exit(1)
    r.destroy()
