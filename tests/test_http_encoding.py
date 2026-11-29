"""Serve the real interface with Windows' legacy default encoding simulated."""
import pathlib,sys,threading,unittest,urllib.request
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import app
class InterfaceEncodingTests(unittest.TestCase):
    def test_interface_works_with_cp1252_default(self):
        original=pathlib.Path.open
        def windows_open(path,mode='r',buffering=-1,encoding=None,errors=None,newline=None):
            if 'b' not in mode and encoding in (None,'locale'):encoding='cp1252'
            return original(path,mode,buffering,encoding,errors,newline)
        server=app.http.server.ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            with patch.object(pathlib.Path,'open',windows_open):
                with urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}/',timeout=5) as response:
                    self.assertEqual(response.status,200)
                    self.assertEqual(response.headers.get_content_charset(),'utf-8')
                    page=response.read().decode('utf-8')
                    self.assertIn('Whole TV screen',page)
                    self.assertIn('→',page)
                    self.assertNotIn('__TOKEN__',page)
        finally:server.shutdown();server.server_close();thread.join(timeout=5)
