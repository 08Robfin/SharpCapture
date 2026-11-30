#!/usr/bin/env python3
"""SharpCapture desktop host. Standard library only; bundled with PyInstaller."""
import argparse,array,atexit,errno,http.server,ipaddress,json,os,pathlib,re,runpy,secrets,shutil,subprocess,sys,threading,time,urllib.parse,urllib.request,webbrowser
from desktop_lifecycle import ViewerLeases,own_windows_children,session_cleanup_command,audio_cleanup_command
from adb_discovery import discover_at
from media_pipeline import adb_stream_args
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
VERSION='0.1.0-dev.20261130.3'
# Each app uses its own local ADB server, never a remote/shared host.
os.environ['ADB_SERVER_SOCKET']='tcp:15037'
ADB_USED=False
SHUTTING_DOWN=threading.Event()
SESSION_FILE=DATA/'capture-session.json'
LOCAL_HTTP=urllib.request.OpenerDirector()
for local_handler in (urllib.request.ProxyHandler({}),urllib.request.HTTPHandler(),urllib.request.HTTPDefaultErrorHandler(),urllib.request.HTTPErrorProcessor()):
    LOCAL_HTTP.add_handler(local_handler)
VIEWERS=ViewerLeases()

def terminate_worker(proc,windows=None):
    if proc.poll() is not None:return
    is_windows=(os.name=='nt') if windows is None else windows
    if is_windows:
        subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=8,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    else:proc.terminate()
    try:proc.wait(timeout=8)
    except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=3)

def endpoint(v):
    if not isinstance(v,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9.\-]{0,252}:[0-9]{1,5}',v):raise ValueError('Enter the TV address and port, such as 192.168.1.20:40000')
    if not 1<=int(v.rsplit(':',1)[1])<=65535:raise ValueError('Invalid port')
    return v

def discovered_endpoints(devices,mdns):
    found=[]
    for line in devices.splitlines():
        parts=line.split()
        if len(parts)>1 and parts[1]=='device':
            try:found.append(endpoint(parts[0]))
            except ValueError:pass
    for line in mdns.splitlines():
        if '_adb-tls-connect._tcp' not in line:continue
        try:found.append(endpoint(line.split()[-1]))
        except (ValueError,IndexError):pass
    return list(dict.fromkeys(found))
class Manager:
    def __init__(self):
        self.lock=threading.RLock();self.audio_lock=threading.Lock();self.proc=None;self.audio=None;self.log=None;self.remote=None;self.error='';self.wanted=False;self.recovering=False;self.last_retry=0;self.retries=0;self.settings={'device':'','source':'tv','quality':'720','switch_input':True,'rate':'30'}
        try:self.settings.update(json.loads(CONFIG.read_text(encoding="utf-8")))
        except (OSError,ValueError):pass
        self.settings['rate']='30'
        self.capture_remote=None
        self.cancel_start=threading.Event()
        self.previous_session=None
        self.last_failure=''
        try:self.previous_session=json.loads(SESSION_FILE.read_text(encoding='utf-8'))
        except (OSError,ValueError):pass
    def adb(self,*args,timeout=15):
        global ADB_USED
        ADB_USED=True
        if not ADB:raise RuntimeError('ADB is missing. Download the complete app or see the source setup guide.')
        r=subprocess.run([ADB,*args],stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        if r.returncode:raise RuntimeError((r.stderr or r.stdout or 'ADB failed').strip()[-1200:])
        return r.stdout.strip()
    def discover(self,address=None):
        devices=self.adb('devices')
        try:mdns=self.adb('mdns','services',timeout=5)
        except Exception:mdns=''
        found=discovered_endpoints(devices,mdns)
        target=address or self.settings.get('device','')
        if target:
            for device in discover_at(target):
                if device not in found:found.append(device)
        return found
    def connect(self,address,save=True):
        with self.lock:
            address=endpoint(address)
            if self.proc and self.proc.poll() is None and address!=self.settings['device']:
                raise ValueError('Stop capture before connecting to another TV.')
            try:
                result=self.adb('connect',address)
                if not result.lower().startswith(('connected to ','already connected to ')):
                    raise RuntimeError(result)
            except subprocess.TimeoutExpired:
                raise RuntimeError('This port did not answer as ADB. Use the connection address on the TV’s main Wireless debugging page.') from None
            except RuntimeError as error:
                detail=str(error).lower()
                if 'daemon' not in detail and any(word in detail for word in ('10061','refused','avsl','verweigert')):
                    raise RuntimeError('The TV refused this connection port. It may have changed after restart, or Wireless debugging is off. Try Find TV automatically or use the TV’s current Wireless debugging address. This error does not require pairing again.') from None
                raise
            if self.adb('-s',address,'get-state')!='device':
                raise RuntimeError('The TV has not authorized this computer. Pair it using a fresh code.')
            if save:
                self.settings['device']=address
                CONFIG.write_text(json.dumps(self.settings,indent=2),encoding='utf-8')
            self.error=''
            return address
    def stop(self,reset=True):
        if reset:
            self.wanted=False;self.cancel_start.set()
        with self.lock:
            if reset:self.wanted=False
            if self.audio:
                self.audio.terminate()
                try:self.audio.wait(timeout=3)
                except subprocess.TimeoutExpired:self.audio.kill();self.audio.wait(timeout=3)
                self.audio=None
            if self.remote:
                try:self.adb('-s',self.settings['device'],'shell',audio_cleanup_command(self.remote),timeout=5)
                except Exception:pass
            if self.proc:
                # Ask the worker to clean up before Windows TerminateProcess.
                if self.capture_remote and self.proc.poll() is None:
                    try:
                        request=urllib.request.Request('http://127.0.0.1:18765/stop',data=b'',headers={'X-SharpCapture-Session':self.capture_remote},method='POST')
                        with LOCAL_HTTP.open(request,timeout=8):pass
                    except OSError:pass
                self.cleanup_owned_capture()
                terminate_worker(self.proc)
                self.proc=None
            elif self.capture_remote:self.cleanup_owned_capture()
            if self.log:self.log.close();self.log=None
            if self.remote:
                try:self.adb('-s',self.settings['device'],'shell',f'rm -rf {self.remote}',timeout=5)
                except Exception:pass
                self.remote=None
    def cleanup_owned_capture(self):
        if not self.capture_remote:return
        try:
            self.adb('-s',self.settings['device'],'shell',session_cleanup_command(self.capture_remote),timeout=5)
            if SESSION_FILE.exists():SESSION_FILE.unlink()
            self.capture_remote=None
        except Exception:pass
    def start(self,config,recovery=False):
        with self.lock:
            if SHUTTING_DOWN.is_set():raise RuntimeError('SharpCapture is closing.')
            v={**self.settings,**{k:config[k] for k in self.settings if k in config}};endpoint(v['device'])
            if v['source'] not in ['tv','1','2','3','4']:raise ValueError('Choose Whole TV or HDMI 1–4')
            if v['quality'] not in ['360','720','1080']:raise ValueError('Unsupported quality')
            if v['rate']!='30':raise ValueError('60 fps is not yet verified; use the stable 30 fps mode.')
            if not isinstance(v['switch_input'],bool):raise ValueError('Invalid input preference')
            if not FFMPEG:raise RuntimeError('FFmpeg is missing. Use the complete app download.')
            if not recovery:
                self.cancel_start.clear()
                self.retries=0;self.last_retry=0;self.last_failure=''
            try:
                self._start(v)
            except Exception as error:
                # A rejected manual Start must not schedule background retries.
                # Only recovery of an established stream keeps that intent.
                self.stop(reset=not recovery)
                self.error=str(error);self.last_failure=str(error)
                raise
    def check_start_cancelled(self):
        if self.cancel_start.is_set() or SHUTTING_DOWN.is_set():
            raise RuntimeError('Capture start cancelled.')
    def _start(self,v):
        with self.lock:
            self.stop(reset=False)
            self.check_start_cancelled()
            if self.capture_remote:raise RuntimeError('The previous TV session could not be stopped. Check the TV connection and press Stop again.')
            self.settings=v;self.error='';self.wanted=True
            self.connect(v['device'],save=False)
            self.check_start_cancelled()
            if self.previous_session:
                old=self.previous_session
                if str(old.get('device','')).split(':')[0]==v['device'].split(':')[0]:
                    self.adb('-s',v['device'],'shell',session_cleanup_command(old.get('path','')),timeout=5)
                    self.adb('-s',v['device'],'shell','rm -rf '+old['path'],timeout=5)
                self.previous_session=None
            self.check_start_cancelled()
            # Dedicated private temporary directory; never modify the vendor executable.
            self.remote='/data/local/tmp/sharpcapture-audio-'+secrets.token_hex(6)
            self.adb('-s',v['device'],'shell',f'mkdir -p {self.remote}')
            self.check_start_cancelled()
            self.adb('-s',v['device'],'push',str(ROOT/'assets'/'sharp_audio'),self.remote+'/sharp_audio')
            self.check_start_cancelled()
            self.adb('-s',v['device'],'shell',f'chmod 700 {self.remote}/sharp_audio')
            self.check_start_cancelled()
            if v['source']!='tv' and v['switch_input']:
                hw=int(v['source'])+1
                self.adb('-s',v['device'],'shell','am','start','-a','android.intent.action.VIEW','-d',f'content://android.media.tv/passthrough/com.mediatek.tis%2F.HdmiInputService%2FHW{hw}','-n','com.google.android.tv.inputplayer/.player.PassthroughPlayerActivity')
            self.check_start_cancelled()
            width,height={'360':(640,360),'720':(1280,720),'1080':(1920,1080)}[v['quality']]
            self.capture_remote='/data/local/tmp/sharpcapture-'+secrets.token_hex(6)
            SESSION_FILE.write_text(json.dumps({'device':v['device'],'path':self.capture_remote}),encoding='utf-8')
            args=['--capture-worker','--session',self.capture_remote,'--device',v['device'],'--source','tv' if v['source']=='tv' else 'hdmi','--hdmi',v['source'] if v['source']!='tv' else '3','--width',str(width),'--height',str(height),'--fps',v['rate'],'--port','18765','--duration','0']
            command=[sys.executable]+([] if getattr(sys,'frozen',False) else [str(ROOT/'app.py')])+args
            self.log=(DATA/'capture.log').open('ab',buffering=0)
            self.check_start_cancelled()
            self.proc=subprocess.Popen(command,stdout=self.log,stderr=self.log,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
            for _ in range(40):
                self.check_start_cancelled()
                if self.proc.poll() is not None:raise RuntimeError('Capture could not start. See the capture log in '+str(DATA))
                try:
                    state=self.worker_status(timeout=.3)
                    if state.get('error'):raise RuntimeError(state['error'])
                    if state.get('frames',0)>0:break
                except (OSError,TimeoutError):pass
                time.sleep(.25)
            else:raise RuntimeError('No TV picture arrived. Check that the TV is on and a supported unprotected source is visible.')
            self.check_start_cancelled()
            CONFIG.write_text(json.dumps(v,indent=2),encoding="utf-8")
    def worker_status(self,timeout=1):
        with LOCAL_HTTP.open('http://127.0.0.1:18765/status',timeout=timeout) as response:
            state=json.load(response)
        if not isinstance(state,dict) or not self.capture_remote or state.get('session')!=self.capture_remote:
            raise RuntimeError('A different capture session is using the preview port. Close the other SharpCapture instance and try again.')
        return state
    def status(self):
        s={'app':'SharpCapture','version':VERSION,'frames':0,'fps':0,'stopped':True,'error':self.error,'settings':self.settings,'recovering':self.recovering,'dependencies':{'adb':bool(ADB),'ffmpeg':bool(FFMPEG)}}
        if self.proc and self.proc.poll() is None:
            try:
                s.update(self.worker_status())
            except OSError:pass
            except (RuntimeError,ValueError) as error:s['error']=str(error)
        return s
M=Manager()
def shutdown_host():
    SHUTTING_DOWN.set()
    M.stop()
    if ADB_USED and ADB:
        try:subprocess.run([ADB,'kill-server'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0) if os.name=='nt' else 0)
        except (OSError,subprocess.TimeoutExpired):pass
atexit.register(shutdown_host)
def watch_capture():
    while True:
        time.sleep(2)
        if SHUTTING_DOWN.is_set():return
        if not M.wanted or M.recovering:continue
        s=M.status()
        if not s.get('stopped') and (s.get('age') is None or s['age']<5):
            if s.get('frames',0)>120:M.retries=0
            continue
        if s.get('error'):M.last_failure=s['error']
        if time.monotonic()-M.last_retry<8:continue
        if M.retries>=3:
            M.wanted=False;M.error='Capture stopped after three recovery attempts. '+M.last_failure;continue
        if not M.lock.acquire(blocking=False):continue
        try:
            if not M.wanted:continue
            M.recovering=True;M.last_retry=time.monotonic();M.retries+=1
            M.start({},recovery=True)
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
        if path in ('/viewer.css','/viewer.js','/onboarding.js'):
            mime='text/css' if path.endswith('.css') else 'application/javascript'
            self.respond((ROOT/path[1:]).read_bytes(),mime=mime+'; charset=utf-8');return
        if path=='/api/status':self.respond(M.status());return
        if path=='/video':
            try:
                with LOCAL_HTTP.open('http://127.0.0.1:18765/stream.mjpg',timeout=15) as u:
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
                with M.lock:
                    if not M.wanted or not M.remote:self.send_error(409,'Start capture first');return
                    d=M.remote;cmd=f'echo $$ >{d}/audio.pid; SHARP_AUDIO_STEREO=1 SHARP_AUDIO_BLOCKS=36000 exec {d}/sharp_audio 4 10 1 </dev/null 2>{d}/audio.log'
                    proc=subprocess.Popen([ADB,'-s',M.settings['device'],*adb_stream_args(),cmd],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0);M.audio=proc
                self.send_response(200);self.send_header('Content-Type','application/octet-stream');self.send_header('Cache-Control','no-store');self.end_headers()
                while True:
                    b=proc.stdout.read(19200)
                    if len(b)!=19200:break
                    self.wfile.write(b);self.wfile.flush()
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
            elif self.path=='/api/discover':self.respond({'devices':M.discover(body.get('device'))})
            elif self.path=='/api/connect':self.respond({'device':M.connect(body.get('device'))})
            elif self.path=='/api/stop':M.stop();self.respond(M.status())
            elif self.path=='/api/quit':
                SHUTTING_DOWN.set();M.stop();self.respond({'quitting':True});threading.Thread(target=self.server.shutdown,daemon=True).start()
            elif self.path in ('/api/viewer/heartbeat','/api/viewer/leave'):
                viewer=body.get('viewer','')
                if not isinstance(viewer,str) or not re.fullmatch(r'[a-zA-Z0-9-]{16,64}',viewer):raise ValueError('Invalid viewer')
                if self.path.endswith('/heartbeat'):VIEWERS.heartbeat(viewer)
                else:VIEWERS.leave(viewer)
                self.respond({'ok':True})
            elif self.path=='/api/pair':
                global ADB_USED
                ADB_USED=True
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
        with LOCAL_HTTP.open(f'http://127.0.0.1:{server.server_port}/',timeout=5) as response:
            assert response.status==200
            assert response.headers.get_content_charset()=='utf-8'
            page=response.read().decode('utf-8')
            assert 'SharpCapture' in page and 'Whole TV screen' in page
            assert '__TOKEN__' not in page
        for name,mime in [('viewer.css','text/css'),('viewer.js','application/javascript'),('onboarding.js','application/javascript')]:
            with LOCAL_HTTP.open(f'http://127.0.0.1:{server.server_port}/{name}',timeout=5) as response:
                assert response.headers.get_content_type()==mime
                assert response.read(),name+' is empty'
        with LOCAL_HTTP.open(f'http://127.0.0.1:{server.server_port}/api/status',timeout=5) as response:
            assert 'settings' in json.load(response)
        print('SharpCapture HTTP interface self-test passed')
    finally:server.shutdown();server.server_close();thread.join(timeout=5)

def existing_host_running():
    try:
        with LOCAL_HTTP.open('http://127.0.0.1:8766/api/status',timeout=2) as response:
            state=json.load(response)
        if (state.get('app')=='SharpCapture' or 'dependencies' in state) and state.get('version')!=VERSION:
            raise RuntimeError('Another SharpCapture version is running. Quit it from its browser interface, then open this version again.')
        return state.get('app')=='SharpCapture' or ('settings' in state and 'dependencies' in state)
    except (OSError,ValueError):return False

def main():
    if '--media-self-test' in sys.argv:
        from media_pipeline import preview_command
        generated=subprocess.run([FFMPEG,'-hide_banner','-loglevel','error','-f','lavfi','-i','testsrc2=size=320x180:rate=30','-frames:v','12','-c:v','libx264','-threads','1','-preset','ultrafast','-f','h264','pipe:1'],capture_output=True,timeout=20,check=True)
        converted=subprocess.run(preview_command(FFMPEG,['-flags','low_delay','-probesize','32','-analyzeduration','0','-f','h264']),input=generated.stdout,capture_output=True,timeout=20,check=True)
        assert converted.stdout.count(b'\xff\xd8')==12 and converted.stdout.count(b'\xff\xd9')==12,'Video frame loss in preview conversion'
        print('SharpCapture media pipeline self-test passed');return
    if '--http-self-test' in sys.argv:
        http_self_test();return
    if '--self-test'  in sys.argv:
        assert ADB and FFMPEG,'Bundled dependencies missing'
        assert (ROOT/'assets'/'libsharp_loop.so').exists()
        assert (ROOT/'assets'/'sharp_audio').exists()
        assert (ROOT/'viewer.html').exists()
        assert all((ROOT/name).exists() for name in ('viewer.css','viewer.js','onboarding.js'))
        assert endpoint('192.168.1.2:5555')=='192.168.1.2:5555'
        print('SharpCapture self-test passed');return
    p=argparse.ArgumentParser();p.add_argument('--no-browser',action='store_true');p.add_argument('--device');p.add_argument('--autostart',choices=['tv','1','2','3','4']);a=p.parse_args()
    try:server=http.server.ThreadingHTTPServer(('127.0.0.1',8766),Handler)
    except OSError as error:
        if (error.errno==errno.EADDRINUSE or getattr(error,'winerror',None)==10048) and existing_host_running():
            if not a.no_browser:webbrowser.open('http://127.0.0.1:8766/')
            return
        raise
    if a.device:M.settings['device']=endpoint(a.device)
    # Closing streaming HTTP handlers must never keep the process alive.
    server.daemon_threads=True
    def close_console():
        SHUTTING_DOWN.set();shutdown_host()
        threading.Thread(target=server.shutdown,daemon=True).start()
    windows_ownership=own_windows_children(close_console)
    status_window=None
    if os.name=='nt' and not a.no_browser:
        from windows_status import StatusWindow
        status_window=StatusWindow(close_console,lambda:webbrowser.open('http://127.0.0.1:8766/'))
    if not a.no_browser:
        def watch_viewers():
            while not SHUTTING_DOWN.wait(1):
                if VIEWERS.expired():
                    SHUTTING_DOWN.set();server.shutdown();return
        threading.Thread(target=watch_viewers,daemon=True).start()
    if a.autostart:
        def start():
            try:M.start({'source':a.autostart})
            except Exception as e:M.error=str(e)
        threading.Thread(target=start,daemon=True).start()
    if not a.no_browser:webbrowser.open('http://127.0.0.1:8766/')
    print('SharpCapture: http://127.0.0.1:8766/',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        shutdown_host();server.server_close()
        if status_window:status_window.close()
if __name__=='__main__':main()
