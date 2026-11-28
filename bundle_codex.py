"""Fetch the pinned official Windows runtime and verify its release checksum."""
import hashlib,json,tarfile,urllib.request,shutil,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
VERSION='0.172.0'
ARCHIVE='codex-x86_64-pc-windows-msvc.exe.tar.gz'
SHA256='95400b6b3f43f32ebdef9f02b444cc3fe7a9a16d10ce7db1dd8df7a7f5d584a4'
URL=f'https://github.com/openai/codex/releases/download/rust-v{VERSION}/{ARCHIVE}'
def main():
    target=ROOT/'runtime'/'codex';target.mkdir(parents=True,exist_ok=True)
    cache=ROOT/'build-cache';cache.mkdir(exist_ok=True);archive=cache/ARCHIVE
    settings=ROOT/'data'/'settings.json';proxy=json.loads(settings.read_text(encoding='utf-8')).get('proxy','') if settings.exists() else ''
    op=urllib.request.build_opener(urllib.request.ProxyHandler({'https':proxy} if proxy else {}))
    if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest()!=SHA256:
        for attempt in range(5):
            offset=archive.stat().st_size if archive.exists() else 0
            try:
                request=urllib.request.Request(URL,headers={'Range':f'bytes={offset}-'} if offset else {})
                with op.open(request,timeout=60) as source,archive.open('ab' if source.status==206 else 'wb') as out:
                    while chunk:=source.read(1024*1024):out.write(chunk)
                break
            except (OSError,TimeoutError):
                if attempt==4:raise
                time.sleep(2)
    if hashlib.sha256(archive.read_bytes()).hexdigest()!=SHA256:raise RuntimeError('Runtime checksum mismatch; not installing.')
    with tarfile.open(archive,'r:gz') as tar:
        entry=next(m for m in tar.getmembers() if Path(m.name).name=='codex-x86_64-pc-windows-msvc.exe')
        with tar.extractfile(entry) as source,(target/'codex.exe').open('wb') as out:shutil.copyfileobj(source,out)
    for name in ('LICENSE','NOTICE'):
        with op.open(f'https://raw.githubusercontent.com/openai/codex/rust-v{VERSION}/{name}',timeout=30) as response:
            (target/name).write_bytes(response.read())
    manifest={'version':VERSION,'source':URL,'archiveSha256':SHA256,'binarySha256':hashlib.sha256((target/'codex.exe').read_bytes()).hexdigest()}
    (target/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(f'Verified and bundled official Codex {VERSION}',flush=True)
if __name__=='__main__':main()
