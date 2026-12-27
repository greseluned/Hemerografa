"""Abre una red en Gephi (programa) o en Gephi Lite (web). El archivo se sirve solo dentro de este ordenador."""
import glob
import os
import secrets
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

LITE = 'https://lite.gephi.org'
_files, _state, _lock = {}, {}, threading.Lock()


class _Handler(BaseHTTPRequestHandler):
    def _head(self, status, size=0):
        self.send_response(status)
        self.send_header('Access-Control-Allow-Origin', _state.get('origin', LITE))
        self.send_header('Access-Control-Allow-Private-Network', 'true')
        self.send_header('Access-Control-Allow-Local-Network', 'true')
        self.send_header('Content-Type', 'application/xml; charset=utf-8')
        self.send_header('Content-Length', str(size))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()

    def do_OPTIONS(self):
        self._head(204)

    def do_GET(self):
        data = _files.get(self.path)
        self._head(200 if data else 404, len(data or b''))
        if data:
            self.wfile.write(data)

    def log_message(self, *args):
        pass


def publish(text, name):
    """Deja el archivo en una dirección local difícil de adivinar y devuelve el enlace que lo abre en Gephi Lite."""
    data = text.encode()
    with _lock:
        if 'server' not in _state:
            _state['server'] = ThreadingHTTPServer(('127.0.0.1', 0), _Handler)
            threading.Thread(target=_state['server'].serve_forever, daemon=True).start()
        path = next((p for p, d in _files.items() if d == data and p.endswith('/' + name)), None)
        if path is None:
            path = f'/{secrets.token_urlsafe(16)}/{name}'
            _files[path] = data
            for old in list(_files)[:-20]:
                del _files[old]
    return f"{LITE}/?file={quote(f'http://127.0.0.1:{_state['server'].server_port}{path}', safe='')}"


def program():
    """Ruta de Gephi en Windows, si está instalado."""
    if os.name != 'nt':
        return None
    folders = [os.environ.get(v) for v in ('ProgramFiles', 'ProgramFiles(x86)', 'LOCALAPPDATA')]
    folders += [str(Path(f) / 'Programs') for f in folders[-1:] if f]
    found = [p for f in folders if f for name in ('gephi64.exe', 'gephi.exe') for p in glob.glob(str(Path(f) / 'Gephi*' / 'bin' / name))]
    return max(found, key=lambda p: (Path(p).parts[-3], p.endswith('64.exe'))) if found else None


def launch(exe, text, name):
    folder = Path(tempfile.gettempdir()) / 'hemeroteca-gephi'
    folder.mkdir(exist_ok=True)
    file = folder / name
    file.write_text(text, encoding='utf-8')
    subprocess.Popen([exe, str(file)])
    return file
