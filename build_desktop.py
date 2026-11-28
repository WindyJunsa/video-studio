"""Build the standalone Windows folder using workspace-local build dependencies."""
import os,sys
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path[:0]=[str(root.parent/'.video-build-tools'),str(root.parent/'.video-desktop-runtime')]
os.chdir(root)
if not (root/'runtime/codex/codex.exe').exists():raise SystemExit('Run bundle_codex.py first.')
if not (root/'runtime/node/node.exe').exists():raise SystemExit('Run bundle_node.py first.')
from PyInstaller.__main__ import run
run(['--noconfirm',*(['--clean'] if '--clean' in sys.argv else []),'VideoStudio.spec'])
