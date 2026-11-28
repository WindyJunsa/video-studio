"""Interactive subtitle-download websites, isolated from the YouTube login profile."""
import uuid
from pathlib import Path
from PySide6.QtCore import QUrl,Qt
from PySide6.QtWidgets import QMainWindow,QWidget,QVBoxLayout,QHBoxLayout,QLabel,QLineEdit,QPushButton,QComboBox,QApplication
from PySide6.QtWebEngineCore import QWebEngineProfile,QWebEnginePage,QWebEngineDownloadRequest
from PySide6.QtWebEngineWidgets import QWebEngineView
from core import parse_captions

PROVIDERS={'downsub':('DownSub','https://downsub.com/'),'savesubs':('SaveSubs','https://savesubs.com/')}

class SubtitleDownloader(QMainWindow):
    def __init__(self,parent,episode,provider,directory,on_import):
        super().__init__(parent);self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose);self.episode_id=episode['id'];self.on_import=on_import;self.directory=Path(directory);self.directory.mkdir(parents=True,exist_ok=True);self.pending=set()
        title,url=PROVIDERS[provider];self.setWindowTitle(title+' · '+episode['title']);self.resize(1100,820)
        root=QWidget();layout=QVBoxLayout(root);self.setCentralWidget(root)
        note=QLabel('1. Copy the video link and paste it into the website.  2. Select the Armenian or English track and download SRT/VTT.\n3. Confirm its language below, then import. Armenian imports automatically prepare the learning unit. No captions means ASR is still needed.')
        note.setWordWrap(True);layout.addWidget(note)
        row=QHBoxLayout();self.url_field=QLineEdit('https://www.youtube.com/watch?v='+episode['videoId']);self.url_field.setReadOnly(True);row.addWidget(self.url_field)
        copy=QPushButton('Copy video link');copy.clicked.connect(lambda:QApplication.clipboard().setText(self.url_field.text()));row.addWidget(copy);layout.addLayout(row)
        # No WebChannel, no shared YouTube cookies, and no automated CAPTCHA/login interaction.
        self.profile=QWebEngineProfile(QApplication.instance());self.view=QWebEngineView();self.view.setPage(QWebEnginePage(self.profile,self.view));self.view.page().destroyed.connect(self.profile.deleteLater);layout.addWidget(self.view)
        self.profile.downloadRequested.connect(self.download)
        self.view.page().newWindowRequested.connect(lambda request:self.view.load(request.requestedUrl()) if request.isUserInitiated() and request.requestedUrl().scheme()=='https' else None)
        controls=QHBoxLayout();self.file_label=QLabel('No subtitle downloaded yet');controls.addWidget(self.file_label,1)
        self.language=QComboBox();self.language.addItem('Armenian (original / ASR)','hy');self.language.addItem('English','en');controls.addWidget(self.language)
        self.import_button=QPushButton('Import into this episode');self.import_button.setEnabled(False);self.import_button.clicked.connect(self.import_file);controls.addWidget(self.import_button);layout.addLayout(controls)
        self.saved_file=None;self.view.load(QUrl(url))
    def download(self,request):
        suffix=Path(request.downloadFileName()).suffix.lower()
        if suffix not in ('.srt','.vtt','.json'):
            request.cancel();self.file_label.setText('Select SRT or VTT on the website. Plain text and installers are not imported.');return
        self.saved_file=None;self.import_button.setEnabled(False)
        name=uuid.uuid4().hex+suffix;request.setDownloadDirectory(str(self.directory));request.setDownloadFileName(name);self.pending.add(request)
        self.file_label.setText('Downloading subtitle…')
        def complete():
            if not request.isFinished():return
            self.pending.discard(request)
            if request.state()!=QWebEngineDownloadRequest.DownloadState.DownloadCompleted:
                self.file_label.setText('Download did not complete: '+request.interruptReasonString());return
            path=self.directory/name
            try:
                if path.stat().st_size>5*1024*1024:raise ValueError('Subtitle exceeds 5 MB.')
                cues=parse_captions(path.read_text(encoding='utf-8-sig'))
                self.saved_file=path;self.import_button.setEnabled(True);self.file_label.setText(f'{len(cues)} timed lines downloaded. Confirm language, then import.')
            except Exception as error:self.file_label.setText('Cannot import this download: '+str(error))
        request.isFinishedChanged.connect(complete);request.accept()
    def import_file(self):
        if self.saved_file:
            accepted=self.on_import(self.episode_id,self.language.currentData(),self.saved_file)
            self.file_label.setText('Imported. Return to the learning window for preparation progress.' if accepted else 'Not imported. Check the learning window for details.')
    def closeEvent(self,event):
        # Keep the window alive while a download is pending so completion can be handled.
        if self.pending:self.file_label.setText('Wait for the current subtitle download to finish before closing.');event.ignore()
        else:self.view.setUrl(QUrl('about:blank'));event.accept()
