#!/usr/bin/env python3
"""Non-secure Sharp HDMI preview using the TV's existing CaptureCmd and ADB.
Requires Python 3, adb, ffmpeg and the adjacent libsharp_loop.so.
No APK, root, or TV setting changes. Tested on Sharp MT5896 Android 14.
"""
from media_pipeline import preview_command,adb_stream_args
from desktop_lifecycle import session_cleanup_command,own_windows_children,CaptureChildren
import argparse, re, collections, http.server, json, os, pathlib, shutil, signal, subprocess, threading, time, uuid
CHILD_FLAGS=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--session',help='Unique session path owned by the desktop host')
p.add_argument('--fps',type=int,choices=[30,60],default=30)
p.add_argument('--source',choices=['tv','hdmi'],default='tv',help='tv captures the TV composition including OSD; hdmi captures one port directly')
p.add_argument('--memory',choices=['cached','uncached'],default='cached',help='cached uses the faster tested DIP GPU capture heap')
p.add_argument('--device',required=True); p.add_argument('--hdmi',type=int,choices=range(1,5),default=3)
p.add_argument('--width',type=int,default=1280); p.add_argument('--height',type=int,default=720)
p.add_argument('--port',type=int,default=8765); p.add_argument('--bind',default='127.0.0.1')
p.add_argument('--mode',choices=['native','snapshot'],default='native')
p.add_argument('--transport',choices=['shell-v2','exec-out'],help='Default: byte-preserving exec-out on Windows, non-PTY shell-v2 elsewhere')
p.add_argument('--duration',type=int,default=600,help='Stop after this many seconds; 0 means unlimited')
a=p.parse_args()
if a.width<176 or a.height<144 or a.width>1920 or a.height>1080 or a.width%2 or a.height%2: p.error('Use even dimensions between 176x144 and 1920x1080')
adb=shutil.which('adb'); ffmpeg=shutil.which('ffmpeg')
if not adb or not ffmpeg: p.error('adb and ffmpeg must already be installed and on PATH')
if a.session and not re.fullmatch(r'/data/local/tmp/sharpcapture-[0-9a-f]{12}',a.session):p.error('Invalid session path')
remote=a.session or '/data/local/tmp/sharpcapture-'+uuid.uuid4().hex[:12]
framebytes=a.width*a.height*3//2
source_args='-p 10' if a.source=='tv' else f'-E 0 -P {a.hdmi} -p 2'
point=10 if a.source=='tv' else 0
children=CaptureChildren()
cv=threading.Condition(); stop=children.stopped; latest=b''; count=0; arrivals=collections.deque(maxlen=60); error=''; started=time.monotonic(); remote_stopped=False
def status():
    with cv:
        fps=(len(arrivals)-1)/(arrivals[-1]-arrivals[0]) if len(arrivals)>1 else 0
        return dict(session=remote,source=a.source,frames=count,fps=round(fps,2),width=a.width,height=a.height,hdmi=a.hdmi,age=round(time.monotonic()-arrivals[-1],2) if arrivals else None,stopped=stop.is_set(),error=error)
def cleanup_remote():
    # Match the unique session path before terminating any remote process.
    global remote_stopped
    cmd=session_cleanup_command(remote)
    try:
        result=subprocess.run([adb,'-s',a.device,'shell',cmd],timeout=5,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=CHILD_FLAGS)
        remote_stopped=result.returncode==0
    except Exception:pass

def stop_capture():
    # Child creation and termination share one lock. No child can be added
    # after this cleanup begins, even if Stop arrives during startup.
    if not children.terminate():return
    cleanup_remote()
    with cv: cv.notify_all()
def capture():
    global latest,count,error
    if stop.is_set():return
    # stdin must be /dev/null: otherwise fd 0 is an adbd socket rejected by the vendor HAL.
    # Each command overwrites one raw frame; only a complete, size-checked frame is transmitted.
    cmd=(f'd={remote}; mkdir "$d" || exit 1; trap \'rm -rf "$d"\' EXIT HUP INT TERM; '
         f'while :; do timeout 10 /vendor/bin/CaptureCmd.bin -m 0 {source_args} -f 11 -O {a.width},{a.height} -S 0 -d "$d" </dev/null >"$d/run.log" 2>&1; '
         f'f="$d/P{point:02d}-{a.width}x{a.height}-F0.nv12"; '
         f'if test -f "$f" && test "$(stat -c %s "$f")" = {framebytes}; then cat "$f" || break; rm "$f"; '
         'else cat "$d/run.log" >&2; exit 2; fi; done')
    if a.mode=='native':
        lib=pathlib.Path(__file__).resolve().parent/'assets'/'libsharp_loop.so'
        if not lib.exists():
            error='Missing libsharp_loop.so next to sharp_preview.py';stop_capture();return
        try:
            subprocess.run([adb,'-s',a.device,'shell',f'mkdir -p {remote}'],check=True,timeout=10,creationflags=CHILD_FLAGS)
            if stop.is_set():return
            subprocess.run([adb,'-s',a.device,'push',str(lib),remote+'/libsharp_loop.so'],check=True,timeout=10,stdout=subprocess.DEVNULL,creationflags=CHILD_FLAGS)
            if stop.is_set():return
        except Exception as e:
            error=str(e);stop_capture();return
        cmd=(f'd={remote}; '
             'cat /vendor/bin/CaptureCmd.bin >"$d/CaptureCmd.bin" && chmod 700 "$d/CaptureCmd.bin" || exit 2; '
             f'{"SHARP_CACHED=1 " if a.memory=="cached" else ""}{"SHARP_COLOR_RANGE=full " if a.source=="tv" else ""}SHARP_FPS={a.fps} SHARP_CODEC=h264 SHARP_WIDTH={a.width} SHARP_HEIGHT={a.height} SHARP_FRAMES=1000000 SHARP_STREAM_FD=3 '
             f'LD_LIBRARY_PATH=/vendor/lib:/system/lib LD_PRELOAD="$d/libsharp_loop.so" '
             f'"$d/CaptureCmd.bin" -m 0 {source_args} -f 11 -O {a.width},{a.height} -S 0 -d "$d" '
             '3>&1 </dev/null >/dev/null 2>"$d/native.log" & capture_pid=$!; echo "$capture_pid" >"$d/capture.pid"; wait "$capture_pid"; result=$?; exit $result')
    logpath=pathlib.Path(os.environ.get('SHARPCAPTURE_LOG_DIR',str(pathlib.Path.home()/'.sharpcapture')))/'runtime.log'
    logpath.parent.mkdir(parents=True,exist_ok=True)
    try:
        with logpath.open('ab',buffering=0) as log:
            log.write(('\n--- Session '+remote+' ---\n').encode())
            session_log_offset=log.tell()
            input_args=['-flags','low_delay','-probesize','32','-analyzeduration','0','-f','h264'] if a.mode=='native' else ['-f','rawvideo','-pixel_format','nv12','-video_size',f'{a.width}x{a.height}','-framerate','4']
            enc=children.start(preview_command(ffmpeg,input_args),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=log,creationflags=CHILD_FLAGS)
            if enc is None:return
            transport=adb_stream_args(a.transport)
            cap=children.start([adb,'-s',a.device,*transport,cmd],stdin=subprocess.DEVNULL,stdout=enc.stdin,stderr=log,creationflags=CHILD_FLAGS)
            enc.stdin.close()
            if cap is None:return
            buf=b''
            while not stop.is_set():
                chunk=os.read(enc.stdout.fileno(),65536)
                if not chunk: break
                buf+=chunk
                while True:
                    first=buf.find(b'\xff\xd8'); end=buf.find(b'\xff\xd9',max(first,0)+2)
                    if first<0 or end<0: break
                    jpg=buf[first:end+2];buf=buf[end+2:]
                    with cv:
                        latest=jpg;count+=1;arrivals.append(time.monotonic());cv.notify_all()
                if len(buf)>16_000_000: raise RuntimeError('Invalid JPEG stream')
            if not stop.is_set(): error='Capture ended. See sharp-preview-runtime.log.'
    except Exception as e: error=str(e)
    finally:
        stop_capture()
        children.reap()
        try:
            diagnostic=subprocess.run([adb,'-s',a.device,'shell',f'cat {remote}/native.log'],capture_output=True,timeout=5,creationflags=CHILD_FLAGS)
            with logpath.open('ab') as saved: saved.write(diagnostic.stdout)
        except Exception:pass
        if error:
            try:
                with logpath.open('rb') as diagnostics:
                    diagnostics.seek(session_log_offset);detail=diagnostics.read()[-8000:].decode('utf-8','replace')
                if 'SharpLoop open return=ffffffff' in detail:error='The TV has no free capture handles. Stop other capture apps. If this persists, restart the TV.'
                elif 'start encoder=1100' in detail:error='TV encoder resources are exhausted. Stop other capture sessions and retry.'
                else:
                    lines=[line for line in detail.splitlines() if 'Error' in line or 'failed' in line or 'capture failed' in line]
                    if lines:error='Capture failed: '+ '; '.join(lines[-3:])
            except Exception:pass
        # Delete only this session's randomly named scratch directory.
        try:
            if remote_stopped:subprocess.run([adb,'-s',a.device,'shell',f'rm -rf {remote}'],timeout=5,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=CHILD_FLAGS)
        except Exception: pass
HTML='''<!doctype html><html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Sharp HDMI preview</title><style>body{margin:0;background:#101114;color:#eee;font:15px system-ui}header{display:flex;align-items:center;gap:16px;padding:14px 24px}h1{font-size:18px;margin:0}button{background:#30343e;color:white;border:0;border-radius:7px;padding:8px 14px;cursor:pointer}#screen{display:block;width:100%;height:calc(100vh - 62px);object-fit:contain}small{color:#aab0bd}#state{margin-left:auto}</style><header><h1>Sharp · HDMI preview</h1><small>Experimental · video only</small><span id="state">Connecting…</span><button onclick="document.querySelector('#screen').requestFullscreen()">Full screen</button><button onclick="fetch('/stop',{method:'POST'})">Stop</button></header><img id="screen" src="/stream.mjpg"><script>setInterval(async()=>{let s=await(await fetch('/status')).json();document.querySelector('#state').textContent=s.error||(s.stopped?'Stopped':`${s.source==='tv'?'TV screen':'HDMI '+s.hdmi} · ${s.width} × ${s.height} · ${s.fps} fps`)+(s.age>2?' · Waiting for a frame':'')},1000)</script></html>'''
class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def do_GET(self):
        path=self.path.split('?')[0]
        if path=='/': data=HTML.encode(); mime='text/html; charset=utf-8'
        elif path=='/status': data=json.dumps(status()).encode();mime='application/json'
        elif path=='/snapshot.jpg':
            with cv: data=latest
            mime='image/jpeg'
            if not data: self.send_error(503,'No frame yet');return
        elif path=='/stream.mjpg':
            self.send_response(200);self.send_header('Content-Type','multipart/x-mixed-replace; boundary=frame');self.send_header('Cache-Control','no-store');self.end_headers();previous=0
            try:
                while True:
                    with cv:
                        cv.wait_for(lambda: count!=previous or stop.is_set(),timeout=10)
                        if count==previous:
                            if stop.is_set(): return
                            continue
                        previous=count;data=latest
                    self.wfile.write(b'--frame\r\nContent-Type: image/jpeg\r\nContent-Length: '+str(len(data)).encode()+b'\r\n\r\n'+data+b'\r\n');self.wfile.flush()
            except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError): pass
            return
        else: self.send_error(404);return
        self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers()
        try: self.wfile.write(data)
        except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError): pass
    def do_POST(self):
        # Local browser stop only; prevent cross-origin pages from triggering it.
        if self.path!='/stop': self.send_error(404);return
        if a.session and self.headers.get('X-SharpCapture-Session')!=a.session:self.send_error(403);return
        origin=self.headers.get('Origin')
        if origin and origin!=f'http://{self.headers.get("Host")}': self.send_error(403);return
        stop_capture();capture_thread.join(timeout=5)
        self.send_response(204);self.end_headers()
def shutdown_signal(signum,frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM,shutdown_signal)
server=http.server.ThreadingHTTPServer((a.bind,a.port),Handler)
server.daemon_threads=True
windows_ownership=own_windows_children(stop_capture)
capture_thread=threading.Thread(target=capture,daemon=True);capture_thread.start()
if a.duration: timer=threading.Timer(a.duration,stop_capture);timer.daemon=True;timer.start()
print(f'Preview: http://{a.bind}:{a.port} | Source {a.source} | {a.width}x{a.height} | Ctrl+C to exit',flush=True)
try: server.serve_forever()
except KeyboardInterrupt: pass
finally: stop_capture();server.server_close()
