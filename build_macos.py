"""Run on a physical or cloud Mac. Produces an architecture-specific developer .app ZIP."""
import json,os,platform,subprocess,sys
from pathlib import Path

def main():
    if sys.platform!='darwin':raise SystemExit('Use a macOS GitHub Actions runner or a Mac. Windows cannot build this .app.')
    root=Path(__file__).resolve().parent;os.chdir(root);arch=platform.machine()
    if arch not in ('arm64','x86_64'):raise SystemExit('Unsupported architecture: '+arch)
    from bundle_macos import bundle
    bundle(arch)
    # PyInstaller's macOS hooks handle Qt frameworks, helper apps and ad-hoc signing.
    subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','VideoStudio-macOS.spec'],check=True)
    app=root/'dist/VideoStudio.app';executable=app/'Contents/MacOS/VideoStudio'
    check=root/'build-cache'/('macos-'+arch+'-check.json');check.parent.mkdir(exist_ok=True)
    subprocess.run([str(executable),'--self-check',str(check)],check=True,timeout=90)
    result=json.loads(check.read_text());
    if not result.get('ok'):raise RuntimeError('Packaged dependency check failed.')
    # Confirm the bundle signature is internally valid. This is not Apple notarization.
    subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True)
    forbidden={'auth.json','library.json','chatgpt-account','browser-profile','request.txt'}
    if any(p.name in forbidden for p in app.rglob('*')):raise RuntimeError('Personal data found in app bundle; refusing to distribute.')
    archive=root/'dist'/f'VideoStudio-macOS-{arch}.zip'
    subprocess.run(['ditto','-c','-k','--sequesterRsrc','--keepParent',str(app),str(archive)],check=True)
    print('Built and checked: '+str(archive))

if __name__=='__main__':main()
