import unittest,sys,tempfile,tarfile,io
from pathlib import Path
from unittest.mock import patch
import studio_paths,bundle_macos

class MacSupportTests(unittest.TestCase):
    def test_native_runtime_names_and_data_paths(self):
        with patch.object(sys,'platform','darwin'),patch.object(sys,'frozen',True,create=True):
            self.assertEqual(studio_paths.runtime_binary('codex').name,'codex')
            self.assertEqual(studio_paths.runtime_binary('node').name,'node')
            self.assertEqual(studio_paths.data_directory(),Path.home()/'Library/Application Support/VideoStudio')
            self.assertEqual(studio_paths.default_proxy(),'')
        with patch.object(sys,'platform','win32'):
            self.assertEqual(studio_paths.runtime_binary('codex').name,'codex.exe')
            self.assertEqual(studio_paths.default_proxy(),'http://127.0.0.1:7897')
    def test_extracts_only_expected_regular_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);archive=root/'fixture.tar.gz';target=root/'runtime/codex'
            with tarfile.open(archive,'w:gz') as tar:
                member=tarfile.TarInfo('codex-aarch64-apple-darwin');member.size=3;tar.addfile(member,io.BytesIO(b'bin'))
                link=tarfile.TarInfo('symlink');link.type=tarfile.SYMTYPE;link.linkname='../../unexpected';tar.addfile(link)
            bundle_macos.extract_one(archive,'codex-aarch64-apple-darwin',target,True)
            self.assertEqual(target.read_bytes(),b'bin')
            with self.assertRaises(RuntimeError):bundle_macos.extract_one(archive,'symlink',root/'bad')
            self.assertFalse((root/'bad').exists())
    def test_rejects_bad_runtime_checksum(self):
        class Opener:
            def open(self,*args,**kwargs):return io.BytesIO(b'incorrect download')
        with tempfile.TemporaryDirectory() as directory:
            target=Path(directory)/'runtime.tgz'
            with self.assertRaisesRegex(RuntimeError,'checksum'):bundle_macos.download(Opener(),'https://example.test/runtime',target,'0'*64)
            self.assertFalse(target.exists())
    def test_pinned_mac_architectures(self):
        self.assertEqual(set(bundle_macos.CODEX),{'arm64','x86_64'})
        for _,digest in bundle_macos.CODEX.values():self.assertEqual(len(digest),64)

if __name__=='__main__':unittest.main()
