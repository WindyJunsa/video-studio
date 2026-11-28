"""Build and verify the standalone Windows folder, then create its download ZIP."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def main():
    if sys.platform != 'win32':
        raise SystemExit('Build the Windows package on Windows.')
    root = Path(__file__).resolve().parent
    os.chdir(root)
    for script in ('bundle_codex.py', 'bundle_node.py', 'build_desktop.py'):
        subprocess.run([sys.executable, script], check=True)
    target = root/'dist/VideoStudio'
    report = root/'build-cache/windows-check.json'
    subprocess.run([str(target/'VideoStudio.exe'), '--self-check', str(report)], check=True, timeout=120)
    if not json.loads(report.read_text(encoding='utf-8')).get('ok'):
        raise RuntimeError('Windows package self-check failed')
    forbidden = {'auth.json','library.json','chatgpt-account','browser-profile','request.txt'}
    if any(p.name in forbidden for p in target.rglob('*')):
        raise RuntimeError('Private state found in the distribution')
    archive=shutil.make_archive(str(root/'dist/VideoStudio-Windows-x64'), 'zip', root/'dist', 'VideoStudio')
    # A Windows console may use a legacy encoding even when the project path is Armenian.
    print('Built and verified: '+Path(archive).name)


if __name__ == '__main__':
    main()
