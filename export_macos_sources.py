"""Export only reviewable app/build sources; never include private runtime data."""
import json,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def main():
    names=['app.py','core.py','pipeline.py','providers.py','preparation_progress.py','english.py','library_updates.py',
        'studio_paths.py','chatgpt_rpc.py','chatgpt_connection.py','desktop_check.py','session.py',
        'auto_subtitles.py','downloader.py','youtube_source.py','subtitle_sources.py',
        'seed.json','starter-lessons.json','tutu-lessons.json','starter_content.py','english-unit.json','google-domains.json','auto_download.js',
        'bundle_macos.py','build_macos.py','VideoStudio-macOS.spec','requirements-macos.txt',
        'macos-entitlements.plist','MACOS-BUILD.md','.github/workflows/build-macos.yml',
        'check_macos_ui.py','.github/workflows/check-macos-ui.yml',
        'build_desktop.py','build_windows_release.py','bundle_codex.py','bundle_node.py','VideoStudio.spec',
        'requirements-desktop.txt','runtime-constraints.txt','Start.cmd','README.md','RELEASE_NOTES.md',
        'run_tests.py','run_ui_tests.cjs','package.json','check_windows_ui.py','export_macos_sources.py',
        '.github/workflows/release-desktop.yml','.github/workflows/refresh-release-sources.yml']
    files=[ROOT/name for name in names]
    files += list(ROOT.glob('test_*.py')) + list(ROOT.glob('test_*.cjs'))
    files += [p for p in (ROOT/'ui').iterdir() if p.is_file() and p.suffix in ('.html','.js','.css')]
    files += [ROOT/'ui/assets/logo-bold-v7.png',ROOT/'ui/assets/practice-book-unit4.txt']
    for file in files:
        if not file.is_file():raise RuntimeError('Missing export source: '+str(file))
    # Starter content must not carry an actual learner's answers or recordings.
    seed=json.loads((ROOT/'seed.json').read_text(encoding='utf-8'))
    if any(e.get('answers') or e.get('localMedia') for e in seed['episodes']):raise RuntimeError('Starter library contains personal state.')
    output=ROOT/'dist/VideoStudio-source.zip';output.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED) as archive:
        for file in files:archive.write(file,file.relative_to(ROOT).as_posix())
        archive.writestr('.gitignore','data/\nruntime/\nruntime-macos/\nbuild/\nbuild-cache/\ndist/\n__pycache__/\n*.pyc\n.venv/\nnode_modules/\nmacos-ui-check/\nwindows-ui-check/\n')
    print('Exported complete clean desktop sources: '+str(len(files))+' files.')
if __name__=='__main__':main()
