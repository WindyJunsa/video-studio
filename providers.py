"""User-controlled lesson adapters. API credentials live in native memory only."""
import json
import re
import urllib.error
import urllib.request

NAMES = {'gemini':'Gemini', 'grok':'Grok', 'claude':'Claude'}
MODELS = {'gemini':'gemini-3.6-flash', 'grok':'grok-4.7', 'claude':'claude-sonnet-4-6'}
SITES = {'gemini':'https://gemini.google.com/app', 'grok':'https://grok.com/', 'claude':'https://claude.ai/new'}
CHOICES = {'chatgpt', *NAMES, *(k+'-api' for k in NAMES)}


def check_shape(value, schema, path='response'):
    kind = schema['type']
    if type(value) is not {'object':dict, 'array':list, 'string':str, 'integer':int}[kind]:
        raise ValueError(f'{path} must be {kind}.')
    if kind == 'object':
        if value.keys() != schema['properties'].keys():
            raise ValueError(f'Check the fields in {path}. Expected '+', '.join(schema['properties']))
        for key, field in schema['properties'].items():
            check_shape(value[key], field, path+'.'+key)
    elif kind == 'array':
        for i, item in enumerate(value):
            check_shape(item, schema['items'], f'{path}[{i}]')


def parse_reply(raw, schema):
    raw = raw.strip()
    fence = chr(96)*3
    if raw.startswith(fence) and raw.endswith(fence):
        raw = re.sub('^json', '', raw[3:-3].strip(), flags=re.I)
    try:
        value = json.loads(raw)
    except (ValueError, RecursionError):
        raise ValueError('Expected a complete JSON reply. Check for missing lines or extra commentary.') from None
    check_shape(value, schema)
    return value


def request_for(name, model, key, system, task):
    headers = {'Content-Type':'application/json'}
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}', model):
        raise ValueError('Invalid model ID.')
    if name == 'gemini':
        url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
        headers['x-goog-api-key'] = key
        body = {'systemInstruction':{'parts':[{'text':system}]}, 'contents':[{'role':'user','parts':[{'text':task}]}],
                'generationConfig':{'responseMimeType':'application/json','maxOutputTokens':16384}}
    elif name == 'claude':
        url = 'https://api.anthropic.com/v1/messages'
        headers.update({'x-api-key':key, 'anthropic-version':'2023-06-01'})
        body = {'model':model, 'max_tokens':16384, 'system':system, 'messages':[{'role':'user','content':task}]}
    elif name == 'grok':
        url = 'https://api.x.ai/v1/responses'
        headers['Authorization'] = 'Bearer '+key
        body = {'model':model, 'store':False, 'input':[{'role':'system','content':system},{'role':'user','content':task}]}
    else:
        raise ValueError('Unsupported provider.')
    return urllib.request.Request(url, data=json.dumps(body,ensure_ascii=False).encode(), headers=headers)


def response_text(name, data):
    if name == 'gemini':
        return ''.join(p.get('text','') for p in data['candidates'][0]['content']['parts'] if not p.get('thought'))
    if name == 'claude':
        return ''.join(p['text'] for p in data['content'] if p['type']=='text')
    return ''.join(p['text'] for m in data['output'] if m['type']=='message'
                   for p in m['content'] if p['type']=='output_text')


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Provider:
    def __init__(self, choice, manual, proxy='', key='', model=''):
        self.name, _, mode = choice.partition('-')
        self.model = model or MODELS[self.name]
        self.label = NAMES[self.name]
        self.manual = manual if mode != 'api' else None
        self.proxy, self.key = proxy, key
        self.cache_id = choice + ('-'+self.model if mode=='api' else '')

    def __call__(self, system, prompt, schema, cancel):
        if cancel.is_set():
            raise RuntimeError('Preparation cancelled.')
        task = 'Required JSON schema: '+json.dumps(schema, separators=(',',':'))+'\n'+prompt
        if self.manual:
            return self.manual(self.name, system+'\n'+task, schema, cancel)
        if not self.key:
            raise RuntimeError('ACTION_REQUIRED: Enter your '+self.label+' API key in Settings for this session.')
        req = request_for(self.name, self.model, self.key, system, task)
        proxy = urllib.request.ProxyHandler({'https':self.proxy} if self.proxy else {})
        opener = urllib.request.build_opener(proxy, NoRedirect())
        try:
            with opener.open(req, timeout=150) as response:
                raw = response_text(self.name, json.load(response))
        except urllib.error.HTTPError as exc:
            reason = {401:'Check your API key.',403:'Check API permissions.',429:'Check quota or retry later.',
                      404:'Check the model ID in Settings.',400:'Check model support and input length.'}.get(exc.code,'Try again later.')
            raise RuntimeError(f'{self.label} HTTP {exc.code}. {reason}') from None
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise RuntimeError(self.label+' did not return a usable response. Check your network and model settings.') from None
        if cancel.is_set():
            raise RuntimeError('Preparation cancelled.')
        return parse_reply(raw, schema)


def manual_dialog(parent, request):
    from PySide6.QtWidgets import (QDialog, QVBoxLayout, QLabel, QPlainTextEdit,
                                   QPushButton, QHBoxLayout, QApplication)
    from PySide6.QtCore import QTimer, QUrl
    from PySide6.QtGui import QDesktopServices
    name, prompt, schema, cancel, done = request['args']
    try:
        if cancel.is_set():
            return
        dialog = QDialog(parent)
        dialog.setWindowTitle(NAMES[name]+' · Personal account')
        dialog.resize(680, 570)
        layout = QVBoxLayout(dialog)
        label = QLabel('1. Copy this prompt into a fresh '+NAMES[name]+' chat. Use text only and leave tools off. '
                       'Review the included subtitles before sharing them.')
        label.setWordWrap(True)
        layout.addWidget(label)
        preview = QPlainTextEdit()
        preview.setReadOnly(True)
        preview.setPlainText(prompt)
        layout.addWidget(preview)
        controls = QHBoxLayout()
        copy = QPushButton('Copy prompt')
        launch = QPushButton('Open '+NAMES[name])
        copy.clicked.connect(lambda: QApplication.clipboard().setText(prompt))
        launch.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(SITES[name])))
        controls.addWidget(copy)
        controls.addWidget(launch)
        layout.addLayout(controls)
        layout.addWidget(QLabel('2. Paste the entire JSON answer below. Repeat for each batch and the final workbook.'))
        entry = QPlainTextEdit()
        layout.addWidget(entry)
        feedback = QLabel()
        feedback.setWordWrap(True)
        layout.addWidget(feedback)
        buttons = QHBoxLayout()
        stop = QPushButton('Cancel preparation')
        stop.clicked.connect(dialog.reject)
        use = QPushButton('Use response')
        def validate():
            try:
                request['result'] = parse_reply(entry.toPlainText(), schema)
            except ValueError as error:
                feedback.setText(str(error))
                return
            dialog.accept()
        use.clicked.connect(validate)
        buttons.addWidget(stop)
        buttons.addWidget(use)
        layout.addLayout(buttons)
        timer = QTimer(dialog)
        timer.timeout.connect(lambda: dialog.reject() if cancel.is_set() else None)
        timer.start(250)
        if not dialog.exec():
            cancel.set()
        dialog.deleteLater()
    finally:
        done.set()
