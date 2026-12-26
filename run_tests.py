"""Offline unit and regression checks; never use live accounts or generation."""
import unittest

NAMES = ['test_core', 'test_pipeline', 'test_bridge',
         'test_english', 'test_library_updates', 'test_macos_support',
         'test_starter_release', 'test_chatgpt', 'test_session_context',
         'test_login_routing', 'test_preparation_progress', 'test_sources',
         'test_youtube_source','test_providers']
if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=1).run(unittest.defaultTestLoader.loadTestsFromNames(NAMES))
    raise SystemExit(0 if result.wasSuccessful() else 1)
