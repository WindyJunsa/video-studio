"""Bundle the official Node runtime used by the YouTube subtitle downloader."""
import hashlib,json,urllib.request,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
VERSION='v26.13.1'
def main():
    settings=ROOT/'data/settings.json'
    proxy=json.loads(settings.read_text(encoding='utf-8')).get('proxy','') if settings.exists() else ''
    op=urllib.request.build_opener(urllib.request.ProxyHandler({'https':proxy} if proxy else {}))
    name=f'node-{VERSION}-win-x64.zip';base=f'https://nodejs.org/dist/{VERSION}/'
    with op.open(base+'SHASUMS256.txt',timeout=60) as r:checksums=r.read().decode()
    expected=next(line.split()[0] for line in checksums.splitlines() if line.split()[-1]==name)
    archive=ROOT/'build-cache'/name
    archive.parent.mkdir(parents=True,exist_ok=True)
    if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:
        with op.open(base+name,timeout=60) as source,archive.open('wb') as out:
            while chunk:=source.read(1024*1024):out.write(chunk)
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=expected:raise RuntimeError('Node checksum mismatch')
    target=ROOT/'runtime/node';target.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for filename in ('node.exe','LICENSE'):
            (target/filename).write_bytes(z.read(f'node-{VERSION}-win-x64/{filename}'))
    (target/'manifest.json').write_text(json.dumps({'version':VERSION,'source':base+name,'sha256':expected},indent=2))
    print('Verified and bundled Node '+VERSION)
if __name__=='__main__':main()
