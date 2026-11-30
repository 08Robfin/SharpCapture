#!/usr/bin/env python3
"""Build a platform-native standalone folder/app. Run on the target OS/architecture."""
import base64,hashlib,json,os,pathlib,platform,shutil,subprocess,sys,urllib.request,zipfile,time
ROOT=pathlib.Path(__file__).resolve().parents[1];os.chdir(ROOT)
import imageio_ffmpeg
BIN=ROOT/'bin';BIN.mkdir(exist_ok=True)
platform_name='windows' if os.name=='nt' else 'darwin'
url=f'https://dl.google.com/android/repository/platform-tools-latest-{platform_name}.zip'
archive=ROOT/'build'/'platform-tools.zip';archive.parent.mkdir(exist_ok=True)
print('Downloading official Android platform-tools',flush=True)
for attempt in range(4):
    try:
        with urllib.request.urlopen(url,timeout=60) as source,archive.open('wb') as dest:shutil.copyfileobj(source,dest)
        break
    except OSError:
        if attempt==3:raise
        time.sleep(2**attempt)
with zipfile.ZipFile(archive) as z:z.extractall(BIN)
for p in (BIN/'platform-tools').iterdir():
    if p.name in ['adb','fastboot']:p.chmod(0o755)
ffmpeg=pathlib.Path(imageio_ffmpeg.get_ffmpeg_exe());shutil.copy2(ffmpeg,BIN/('ffmpeg.exe' if os.name=='nt' else 'ffmpeg'))
if os.name!='nt':(BIN/'ffmpeg').chmod(0o755)
for name in ['libsharp_loop.so','sharp_audio']:
    p=ROOT/'assets'/name
    if not p.exists():p.write_bytes(base64.b64decode(p.with_suffix(p.suffix+'.b64').read_text()))
    p.chmod(0o755)
licenses=ROOT/'THIRD_PARTY';licenses.mkdir(exist_ok=True)
for p in (BIN/'platform-tools').glob('*'):
    if 'NOTICE' in p.name or 'LICENSE' in p.name:shutil.copy2(p,licenses/p.name)
metadata=pathlib.Path(imageio_ffmpeg.__file__).parent.parent
for p in metadata.glob('imageio_ffmpeg-*.dist-info/licenses/*'):
    if p.is_file():shutil.copy2(p,licenses/('imageio-'+p.name))
(licenses/'FFMPEG.txt').write_text('FFmpeg binary supplied by imageio-ffmpeg. Build details: https://github.com/imageio/imageio-ffmpeg\nFFmpeg license/source: https://ffmpeg.org/legal.html and https://github.com/imageio/ffmpeg-binaries\nThis FFmpeg build is redistributed under its own license, not the project MIT license.\n')
(licenses/'build-manifest.json').write_text(json.dumps({'platform':platform.platform(),'python':sys.version,'platform_tools_url':url,'platform_tools_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'ffmpeg_sha256':hashlib.sha256(ffmpeg.read_bytes()).hexdigest()},indent=2))
args=[sys.executable,'-m','PyInstaller','--noconfirm','--clean','--name','SharpCapture','--onedir','--hidden-import','uuid','--hidden-import','signal','--hidden-import','collections','--hidden-import','media_pipeline','--add-data','viewer.html:.','--add-data','onboarding.js:.','--add-data','viewer.js:.','--add-data','viewer.css:.','--add-data','capture_engine.py:.','--add-data','assets:assets','--add-data','THIRD_PARTY:THIRD_PARTY','--add-binary','bin/platform-tools:bin/platform-tools','--add-binary',f'bin/{"ffmpeg.exe" if os.name=="nt" else "ffmpeg"}:bin']
if os.name=='nt':args+=['--windowed']
if sys.platform=='darwin':args+=['--windowed','--osx-bundle-identifier','io.sharpcapture.desktop']
args+=['app.py'];subprocess.run(args,check=True)
exe=ROOT/'dist'/('SharpCapture.app/Contents/MacOS/SharpCapture' if sys.platform=='darwin' else 'SharpCapture/SharpCapture.exe')
subprocess.run([str(exe),'--self-test'],check=True)
subprocess.run([str(exe),'--http-self-test'],check=True,env={**os.environ,'PYTHONUTF8':'0','PYTHONCOERCECLOCALE':'0'})
subprocess.run([str(exe),'--capture-worker','--help'],check=True)
subprocess.run([str(exe),'--media-self-test'],check=True)
adb_env={**os.environ,'ADB_SERVER_SOCKET':'tcp:15037'}
adb=BIN/'platform-tools'/('adb.exe' if os.name=='nt' else 'adb')
try:
    subprocess.run([str(adb),'start-server'],env=adb_env,check=True,timeout=15)
    subprocess.run([str(adb),'devices'],env=adb_env,check=True,timeout=15)
finally:subprocess.run([str(adb),'kill-server'],env=adb_env,timeout=10)
print('Build and bundled-worker smoke tests passed.',flush=True)
