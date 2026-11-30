"""Windows-only packaged lifetime regression; run after tools/build.py.
Uses loopback only; no TV required.
"""
import ast,ctypes,json,os,pathlib,re,socket,subprocess,sys,time,urllib.request,urllib.error
from ctypes import wintypes as w
root=pathlib.Path(__file__).resolve().parents[1]
exe=root/'dist/SharpCapture/SharpCapture.exe'
source=ast.parse((root/'app.py').read_text(encoding='utf-8'))
version=next(ast.literal_eval(node.value) for node in source.body if isinstance(node,ast.Assign) and any(isinstance(target,ast.Name) and target.id=='VERSION' for target in node.targets))
env={**os.environ,'LOCALAPPDATA':str(root/'build/windows-runtime-state'),
     'BROWSER':'"'+sys.executable+'" -c pass %s'}
http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
user=ctypes.WinDLL('user32');user.PostMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM]
user.GetWindowTextW.argtypes=[w.HWND,w.LPWSTR,ctypes.c_int]
user.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]
callback=ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
def available(port):
 with socket.socket() as s:s.settimeout(.2);return s.connect_ex(('127.0.0.1',port))==0
def wait(check,timeout=15):
 end=time.monotonic()+timeout
 while time.monotonic()<end:
  value=check()
  if value:return value
  time.sleep(.1)
 raise AssertionError('Timed out')
def window(pid):
 found=[]
 @callback
 def inspect(hwnd,arg):
  owner=w.DWORD();user.GetWindowThreadProcessId(hwnd,ctypes.byref(owner))
  title=ctypes.create_unicode_buffer(100);user.GetWindowTextW(hwnd,title,100)
  if owner.value==pid and title.value=='SharpCapture':found.append(hwnd)
  return True
 user.EnumWindows(inspect,0)
 return found[0] if found else None
def post(path,body=None):
 r=urllib.request.Request('http://127.0.0.1:8766/api/'+path,data=json.dumps(body or {}).encode(),headers={'X-SharpCapture-Token':token,'Content-Type':'application/json'})
 with http.open(r,timeout=35) as response:return json.load(response)
for action in ['X','Exit','Quit','forced exit','last tab']:
 assert not available(8766) and not available(15037),'Another SharpCapture is running'
 p=subprocess.Popen([str(exe)],env=env,creationflags=subprocess.CREATE_NO_WINDOW)
 try:
  wait(lambda:available(8766));hwnd=wait(lambda:window(p.pid))
  with http.open('http://127.0.0.1:8766/') as response:
   token=re.search("const TOKEN='([^']+)'",response.read().decode()).group(1)
  with http.open('http://127.0.0.1:8766/api/status') as response:
   assert json.load(response)['version']==version
  try:post('pair',{'address':'127.0.0.1:1','code':'000000'})
  except urllib.error.HTTPError as e:assert e.code==400
  assert available(15037),'ADB ownership was not exercised'
  user.PostMessageW(hwnd,0x111,2,0)
  time.sleep(.3)
  assert p.poll() is None,'Open web interface unexpectedly closed the app'
  if action=='X':user.PostMessageW(hwnd,0x10,0,0)
  elif action=='Exit':user.PostMessageW(hwnd,0x111,1,0)
  elif action=='Quit':post('quit')
  elif action=='forced exit':p.kill()
  else:
   one='11111111-1111-1111-1111-111111111111';two='22222222-2222-2222-2222-222222222222'
   post('viewer/heartbeat',{'viewer':one});post('viewer/leave',{'viewer':one})
   post('viewer/heartbeat',{'viewer':two});time.sleep(9)
   assert p.poll() is None,'Reload or another tab incorrectly closed host'
   post('viewer/leave',{'viewer':two})
  p.wait(timeout=18)
  wait(lambda:not available(8766) and not available(15037))
  assert not window(p.pid),'Native window survived shutdown'
  print('PASS packaged '+action+': window, host and private ADB closed',flush=True)
 finally:
  if p.poll() is None:p.kill();p.wait()
