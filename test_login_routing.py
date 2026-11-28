import unittest
from unittest.mock import Mock,patch
from PySide6.QtCore import QUrl
from app import route_browser_popup
from session import is_youtube_session_url

class LoginRoutingTests(unittest.TestCase):
    def test_account_and_player_hosts(self):
        for url in ['https://www.youtube.com/signin','https://accounts.google.com/ServiceLogin','https://consent.youtube.com/','https://consent.google.com/','https://www.google.com/accounts/SetSID','https://accounts.google.co.uk/accounts/SetSID']:
            self.assertTrue(is_youtube_session_url(url))
        for url in ['https://accounts.google.com.attacker.test/','https://accounts.google.fake/','https://notyoutube.com/','http://accounts.google.com/','file:///tmp/test','javascript:alert(1)']:
            self.assertFalse(is_youtube_session_url(url))
    def test_in_app_signin_never_opens_external_browser(self):
        request=Mock();request.requestedUrl.return_value=QUrl('https://www.youtube.com/signin');request.isUserInitiated.return_value=True
        session=Mock();session.open_request.return_value=True
        with patch('app.QDesktopServices.openUrl') as external:
            route_browser_popup(request,session);external.assert_not_called();session.open_request.assert_called_once_with(request)
    def test_dictionary_links_remain_user_initiated(self):
        request=Mock();request.requestedUrl.return_value=QUrl('https://en.wiktionary.org/wiki/test');request.isUserInitiated.return_value=True
        session=Mock();session.open_request.return_value=False
        with patch('app.QDesktopServices.openUrl') as external:
            route_browser_popup(request,session);external.assert_called_once()
            external.reset_mock();request.isUserInitiated.return_value=False;route_browser_popup(request,session);external.assert_not_called()
if __name__=='__main__':unittest.main()
