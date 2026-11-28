"""Download verified native runtimes. Can stage assets on Windows; builds need macOS."""
import argparse,hashlib,json,os,shutil,tarfile,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CODEX_VERSION='0.172.0'
NODE_VERSION='v26.13.1'
CODEX={
 'arm64':('aarch64','bd121f8abd6b28b3fc476da04a348e25a83e89eda19d39107f68f8e966053092'),
 'x86_64':('x86_64','10a0972a1535206305e7b0ce2b096ddb4253542b4ac1599265b2d0c0898d278a'),
}

def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def download(op,url,path,expected=None):
    path.parent.mkdir(parents=True,exist_ok=True)
    if expected and path.exists() and sha(path)==expected:return
    temporary=path.with_suffix(path.suffix+'.partial')
    with op.open(url,timeout=90) as source,temporary.open('wb') as target:shutil.copyfileobj(source,target,1024*1024)
    if expected and sha(temporary)!=expected:raise RuntimeError('Downloaded runtime checksum mismatch: '+path.name)
    temporary.replace(path)

def extract_one(archive,member_name,destination,executable=False):
    destination.parent.mkdir(parents=True,exist_ok=True)
    with tarfile.open(archive,'r:gz') as tar:
        member=next((m for m in tar.getmembers() if m.name.lstrip('./')==member_name),None)
        if not member or not member.isfile():raise RuntimeError('Expected runtime file missing: '+member_name)
        with tar.extractfile(member) as source,destination.open('wb') as target:shutil.copyfileobj(source,target)
    destination.chmod(0o755 if executable else 0o644)

def bundle(arch,proxy=None):
    target=ROOT/'runtime-macos'/arch;cache=ROOT/'build-cache'/'macos'
    op=urllib.request.build_opener(urllib.request.ProxyHandler({'https':proxy}) if proxy else urllib.request.ProxyHandler())
    machine,checksum=CODEX[arch];stem=f'codex-{machine}-apple-darwin'
    url=f'https://github.com/openai/codex/releases/download/rust-v{CODEX_VERSION}/{stem}.tar.gz'
    archive=cache/(stem+'.tar.gz');download(op,url,archive,checksum)
    executable=target/'codex'/'codex';extract_one(archive,stem,executable,True)
    for name in ('LICENSE','NOTICE'):download(op,f'https://raw.githubusercontent.com/openai/codex/rust-v{CODEX_VERSION}/{name}',target/'codex'/name)
    (target/'codex'/'manifest.json').write_text(json.dumps({'version':CODEX_VERSION,'architecture':arch,'source':url,'archiveSha256':checksum,'binarySha256':sha(executable)},indent=2))
    node_arch='arm64' if arch=='arm64' else 'x64';stem=f'node-{NODE_VERSION}-darwin-{node_arch}';url=f'https://nodejs.org/dist/{NODE_VERSION}/'
    with op.open(url+'SHASUMS256.txt',timeout=60) as response:checksums=response.read().decode()
    checksum=next(line.split()[0] for line in checksums.splitlines() if line.split()[-1]==stem+'.tar.gz')
    archive=cache/(stem+'.tar.gz');download(op,url+stem+'.tar.gz',archive,checksum)
    extract_one(archive,stem+'/bin/node',target/'node'/'node',True)
    extract_one(archive,stem+'/LICENSE',target/'node'/'LICENSE')
    (target/'node'/'manifest.json').write_text(json.dumps({'version':NODE_VERSION,'architecture':arch,'source':url+stem+'.tar.gz','archiveSha256':checksum,'binarySha256':sha(target/'node'/'node')},indent=2))
    print('Verified macOS runtimes: '+arch)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--arch',choices=CODEX,required=True);parser.add_argument('--proxy')
    args=parser.parse_args();bundle(args.arch,args.proxy)
