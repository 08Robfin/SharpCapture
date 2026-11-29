#!/usr/bin/env python3
"""SharpCapture desktop host. Standard library only; bundled with PyInstaller."""
import argparse,array,atexit,http.server,ipaddress,json,os,pathlib,re,runpy,secrets,shutil,subprocess,sys,threading,time,urllib.parse,urllib.request,webbrowser
ROOT=pathlib.Path(getattr(sys,'_MEIPASS',pathlib.Path(__file__).resolve().parent))
if '--capture-worker' in sys.argv:
    sys.argv=[str(ROOT/'capture_engine.py')]+sys.argv[sys.argv.index('--capture-worker')+1:]
    runpy.run_path(str(ROOT/'capture_engine.py'),run_name='__main__');sys.exit()
def binary(name):
    for p in (ROOT/'bin'/(name+('.exe' if os.name=='nt' else '')),ROOT/'bin'/'platform-tools'/(name+('.exe' if os.name=='nt' else ''))):
        if p.exists():return str(p)
    return shutil.which(name)
ADB=binary('adb');FFMPEG=binary('ffmpeg')
if ADB and FFMPEG:os.environ['PATH']=os.pathsep.join([str(pathlib.Path(ADB).parent),str(pathlib.Path(FFMPEG).parent),os.environ.get('PATH','')])
DATA=pathlib.Path(os.environ.get('LOCALAPPDATA',pathlib.Path.home()/'Library'/'Application Support' if sys.platform=='darwin' else pathlib.Path.home()/'.local'/'share'))/'SharpCapture'
DATA.mkdir(parents=True,exist_ok=True)
os.environ['SHARPCAPTURE_LOG_DIR']=str(DATA)
CONFIG=DATA/'settings.json';TOKEN=secrets.token_urlsafe(24)
def endpoint(v):
    if not isinstance(v,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.\-]{0,252}:[0-9]{1,5}',v):raise ValueError('Enter the TV address and port, such as 192.168.1.20:40000')
    if not 1<=int(v.rsplit(':',1)[1])<=65535:raise ValueError('Invalid port')
    return v
class Manager:
    def __init__(self):
        self.lock=threading.RLock();self.audio_lock=threading.Lock();self.proc=None;self.audio=None;self.log=None;self.remote=None;self.error='';self.wanted=False;self.recovering=False;self.last_retry=0;self.retries=0;self.settings={'device':'','source':'tv','quality':'720','switch_input':True,'rate':'30'}
        try:self.settings.update(json.loads(CONFIG.read_text(encoding="utf-8")))
        except (OSError,ValueError):pass
        self.settings['rate']='30'
    def adb(self,*args,timeout=15):
        if not ADB:raise RuntimeError('ADB is missing. Download the complete app or see the source setup guide.')
        r=subprocess.run([ADB,*args],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        if r.returncode:raise RuntimeError((r.stderr or r.stdout or 'ADB failed').strip()[-1200:])
        return r.stdout.strip()
    def stop(self,reset=True):
        with self.lock:
            if reset:self.wanted=False
            if self.audio:
                self.audio.terminate();self.audio=None
            if self.proc:
                self.proc.terminate()
                try:self.proc.wait(timeout=8)
                except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait()
                self.proc=None
            if self.log:self.log.close();self.log=None
            if self.remote:
                try:self.adb('-s',self.settings['device'],'shell',f'rm -rf {self.remote}',timeout=5)
                except Exception:pass
                self.remote=None
    def start(self,config):
        with self.lock:
            v={**self.settings,**{k:config[k] for k in self.settings if k in config}};endpoint(v['device'])
            if v['source'] not in ['tv','1','2','3','4']:raise ValueError('Choose Whole TV or HDMI 1–4')
            if v['quality'] not in ['360','720','1080']:raise ValueError('Unsupported quality')
            if v['rate']!='30':raise ValueError('60 fps is not yet verified; use the stable 30 fps mode.')
            if not isinstance(v['switch_input'],bool):raise ValueError('Invalid input preference')
            if not FFMPEG:raise RuntimeError('FFmpeg is missing. Use the complete app download.')
            self.stop(reset=False);self.settings=v;self.error='';self.wanted=True
            result=self.adb('connect',v['device'])
            if 'connected' not in result.lower():raise RuntimeError(result)
            self.adb('-s',v['device'],'get-state')
            # Dedicated private temporary directory; never modify the vendor executable.
            self.remote='/data/local/tmp/sharpcapture-audio-'+secrets.token_hex(6)
            try:
                self.adb('-s',v['device'],'shell',f'mkdir -p {self.remote}')
                self.adb('-s',v['device'],'push',str(ROOT/'assets'/'sharp_audio'),self.remote+'/sharp_audio')
                self.adb('-s',v['device'],'shell',f'chmod 700 {self.remote}/sharp_audio')
                if v['source']!='tv' and v['switch_input']:
                    hw=int(v['source'])+1
                    self.adb('-s',v['device'],'shell','am','start','-a','android.intent.action.VIEW','-d',f'content://android.media.tv/passthrough/com.mediatek.tis%2F.HdmiInputService%2FHW{hw}','-n','com.google.android.tv.inputplayer/.player.PassthroughPlayerActivity')
                width,height={'360':(640,360),'720':(1280,720),'1080':(1920,1080)}[v['quality']]
                args=['--capture-worker','--device',v['device'],'--source','tv' if v['source']=='tv' else 'hdmi','--hdmi',v['source'] if v['source']!='tv' else '3','--width',str(width),'--height',str(height),'--fps',v['rate'],'--port','18765','--duration','0']
                command=[sys.executable]+([] if getattr(sys,'frozen',False) else [str(ROOT/'app.py')])+args
                self.log=(DATA/'capture.log').open('ab',buffering=0)
                self.proc=subprocess.Popen(command,stdout=self.log,stderr=self.log,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                for _ in range(40):
                    if self.proc.poll() is not None:raise RuntimeError('Capture could not start. See the capture log in '+str(DATA))
                    try:
                        with urllib.request.urlopen('http://127.0.0.1:18765/status',timeout=.3) as r:
                            state=json.load(r)
                        if state.get('error'):raise RuntimeError(state['error'])
                        if state.get('frames',0)>0:break
                    except (OSError,TimeoutError):pass
                    time.sleep(.25)
                else:raise RuntimeError('No TV picture arrived. Check that the TV is on and a supported unprotected source is visible.')
                CONFIG.write_text(json.dumps(v,indent=2),encoding="utf-8")
            except Exception:self.stop(reset=False);raise
    def status(self):
        s={'frames':0,'fps':0,'stopped':True,'error':self.error,'settings':self.settings,'recovering':self.recovering,'dependencies':{'adb':bool(ADB),'ffmpeg':bool(FFMPEG)}}
        if self.proc and self.proc.poll() is None:
            try:
                with urllib.request.urlopen('http://127.0.0.1:18765/status',timeout=1) as r:s.update(json.load(r))
            except OSError:pass
        return s
M=Manager();atexit.register(M.stop)
def watch_capture():
    while True:
        time.sleep(2)
        if not M.wanted or M.recovering:continue
        s=M.status()
        if not s.get('stopped') and (s.get('age') is None or s['age']<5):
            if s.get('frames',0)>120:M.retries=0
            continue
        if time.monotonic()-M.last_retry<8:continue
        if M.retries>=3:
            M.wanted=False;M.error='Capture stopped after three recovery attempts. Check the TV address, then Start capture again.';continue
        if not M.lock.acquire(blocking=False):continue
        try:
            M.recovering=True;M.last_retry=time.monotonic();M.retries+=1
            M.start({})
        except Exception as e:M.error=str(e)
        finally:M.recovering=False;M.lock.release()
threading.Thread(target=watch_capture,daemon=True).start()
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def respond(self,data,status=200,mime='application/json'):
        b=json.dumps(data).encode() if mime=='application/json' else data
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.end_headers()
        try:self.wfile.write(b)
        except (BrokenPipeError,ConnectionResetError):pass
    def allowed(self):
        return self.headers.get('Host') in [f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}']
    def do_GET(self):
        if not self.allowed():self.send_error(403);return
        path=self.path.split('?')[0]
        if path=='/':self.respond((ROOT/'viewer.html').read_text(encoding='utf-8').replace('__TOKEN__',TOKEN).encode(),mime='text/html; charset=utf-8');return
        if path=='/api/status':self.respond(M.status());return
        if path=='/video':
            try:
                with urllib.request.urlopen('http://127.0.0.1:18765/stream.mjpg',timeout=15) as u:
                    self.send_response(200);self.send_header('Content-Type',u.headers['Content-Type']);self.send_header('Cache-Control','no-store');self.end_headers()
                    while True:
                        b=u.read1(65536)
                        if not b:break
                        self.wfile.write(b);self.wfile.flush()
            except OSError:pass
            return
        if path=='/audio':
            if urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get('token')!=[TOKEN]:self.send_error(403);return
            if not M.remote or not M.audio_lock.acquire(blocking=False):self.send_error(409,'Start capture; only one audio listener is supported');return
            proc=None
            try:
                d=M.remote;cmd=f'SHARP_AUDIO_BLOCKS=36000 {d}/sharp_audio 4 10 1 </dev/null 2>{d}/audio.log'
                proc=subprocess.Popen([ADB,'-s',M.settings['device'],'exec-out',cmd],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0);M.audio=proc
                self.send_response(200);self.send_header('Content-Type','application/octet-stream');self.send_header('Cache-Control','no-store');self.end_headers()
                while True:
                    b=proc.stdout.read(96000)
                    if len(b)!=96000:break
                    samples=array.array('h');samples.frombytes(b);stereo=array.array('h')
                    for i in range(0,len(samples),10):stereo.extend(samples[i:i+2])
                    self.wfile.write(stereo.tobytes());self.wfile.flush()
            except OSError:pass
            finally:
                if proc:
                    proc.terminate()
                    try:proc.wait(timeout=3)
                    except subprocess.TimeoutExpired:proc.kill()
                if M.audio is proc:M.audio=None
                M.audio_lock.release()
            return
        self.send_error(404)
    def do_POST(self):
        if not self.allowed() or self.headers.get('X-SharpCapture-Token')!=TOKEN:self.send_error(403);return
        try:
            size=int(self.headers.get('Content-Length','0'))
            if size>4096:raise ValueError('Request too large')
            body=json.loads(self.rfile.read(size) or b'{}')
            if self.path=='/api/start':M.start(body);self.respond(M.status())
            elif self.path=='/api/stop':M.stop();self.respond(M.status())
            elif self.path=='/api/pair':
                address=endpoint(body.get('address'));code=body.get('code','')
                if not re.fullmatch(r'\d{6}',code):raise ValueError('Enter the six-digit pairing code shown on the TV')
                # Pass the code via stdin so it never appears in a process command line or log.
                r=subprocess.run([ADB,'pair',address],input=code+'\n',text=True,encoding='utf-8',errors='replace',capture_output=True,timeout=30,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
                if r.returncode or 'Successfully paired' not in r.stdout:raise RuntimeError('Pairing failed. Open the TV pairing-code dialog again and check its address and code.')
                self.respond({'message':'Paired. Use the separate wireless-debugging connection port to start capture.'})
            else:self.send_error(404)
        except (Exception) as e:
            M.error=str(e);self.respond({'error':str(e)},400)
def http_self_test():
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}/',timeout=5) as response:
            assert response.status==200
            assert response.headers.get_content_charset()=='utf-8'
            page=response.read().decode('utf-8')
            assert 'SharpCapture' in page and 'Whole TV screen' in page
            assert '__TOKEN__' not in page
        with urllib.request.urlopen(f'http://127.0.0.1:{server.server_port}/api/status',timeout=5) as response:
            assert 'settings' in json.load(response)
        print('SharpCapture HTTP interface self-test passed')
    finally:server.shutdown();server.server_close();thread.join(timeout=5)

def main():
    if '--http-self-test' in sys.argv:
        http_self_test();return
    if '--self-test'  in sys.argv:
        assert ADB and FFMPEG,'Bundled dependencies missing'
        assert (ROOT/'assets'/'libsharp_loop.so').exists()
        assert (ROOT/'assets'/'sharp_audio').exists()
        assert (ROOT/'viewer.html').exists()
        assert endpoint('192.168.1.2:5555')=='192.168.1.2:5555'
        print('SharpCapture self-test passed');return
    p=argparse.ArgumentParser();p.add_argument('--no-browser',action='store_true');p.add_argument('--device');p.add_argument('--autostart',choices=['tv','1','2','3','4']);a=p.parse_args()
    server=http.server.ThreadingHTTPServer(('127.0.0.1',8766),Handler)
    if a.device:M.settings['device']=endpoint(a.device)
    if a.autostart:
        def start():
            try:M.start({'source':a.autostart})
            except Exception as e:M.error=str(e)
        threading.Thread(target=start,daemon=True).start()
    if not a.no_browser:webbrowser.open('http://127.0.0.1:8766/')
    print('SharpCapture: http://127.0.0.1:8766/',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:M.stop();server.server_close()
if __name__=='__main__':main()
