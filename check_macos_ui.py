"""Open an extracted Mac build in diagnostic mode; inspect both language interfaces."""
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    if sys.platform != 'darwin':
        raise SystemExit('This check requires a Mac with a graphical session.')
    archive = Path(sys.argv[1]).resolve()
    output = Path('macos-ui-check').resolve()
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='video-studio-ui-') as directory:
        root = Path(directory)
        subprocess.run(['ditto', '-x', '-k', str(archive), str(root)], check=True)
        app = root / 'VideoStudio.app'
        subprocess.run(['codesign', '--verify', '--deep', '--strict', str(app)], check=True)
        executable = app / 'Contents/MacOS/VideoStudio'
        reports = []
        env = os.environ.copy(); env['VIDEO_STUDIO_DATA_DIR'] = str(root/'learner-data')
        for language, expected in [('hy', 'Banakum'), ('en', 'The One Where No One'), ('zh', 'Who’s in the picture?')]:
            command = [str(executable), '--screenshot','--quick-check']
            if language == 'en':
                command.append('--english')
            if language == 'zh':command.append('--chinese')
            with (output / f'{language}-launch.log').open('w') as log:
                subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=90, check=True)
            diagnostics = list(app.rglob('ui-diagnostic.json'))
            if not diagnostics:
                raise RuntimeError(f'{language}: the web interface did not return a diagnostic result')
            diagnostic = diagnostics[0]
            report = json.loads(diagnostic.read_text(encoding='utf-8'))
            image = diagnostic.parent / 'preview.png'
            assert image.is_file() and image.stat().st_size > 1000, 'No native window screenshot'
            shutil.copy2(image, output / f'{language}-window.png')
            shutil.copy2(diagnostic, output / f'{language}-interface.json')
            assert report.get('ready') == 'complete', report
            assert report.get('cueCount') == {'hy':666,'en':359,'zh':6}[language], report
            assert report.get('starterCounts') == {'banakum-s1e1':666,'banakum-s1e2':0,'banakum-s1e3':0,'banakum-s1e4':0,'english-friends-unit-4':359,'mandarin-intro':0,'tutu-01':6,'tutu-02':6,'tutu-03':6}, report
            expected_title = 'Video Studio · ' + {'hy':'Armenian','en':'English','zh':'Chinese'}[language]
            assert report.get('title') == expected_title, report
            assert expected in report.get('text', ''), f'{language}: starter lesson did not render'
            assert ('Play scene' if language=='zh' else 'Next step') in report.get('text', ''), f'{language}: preparation guide did not render'
            # The next launch must create a fresh report, never reuse the prior language's result.
            diagnostic.unlink()
            image.unlink()
            reports.append({'language': language, 'rendered': True})
        result = {'ok': True, 'architecture': platform.machine(), 'interfaces': reports,
                  'scope': 'Native launch and local UI rendering; no login or video playback claim.'}
        (output / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
        print(json.dumps(result))


if __name__ == '__main__':
    main()
