#!/usr/bin/env python3
"""Build both armv7 Android clients with the project's official NDK r29."""
import base64,os,pathlib,subprocess,sys
root=pathlib.Path(__file__).resolve().parents[1]
ndk=os.environ.get('SHARP_NDK')
if not ndk:raise SystemExit('Set SHARP_NDK to the official Android NDK r29 directory.')
host='windows-x86_64' if os.name=='nt' else 'darwin-x86_64' if sys.platform=='darwin' else 'linux-x86_64'
compiler=pathlib.Path(ndk)/'toolchains'/'llvm'/'prebuilt'/host/'bin'/('clang++.exe' if os.name=='nt' else 'clang++')
temp=root/'build'/'native-temp';temp.mkdir(parents=True,exist_ok=True)
env={**os.environ,'TEMP':str(temp),'TMP':str(temp),'TMPDIR':str(temp)}
common=[str(compiler),'--target=armv7a-linux-androideabi29','-O2','-fno-exceptions','-fno-rtti','-nostdlib++']
for name,source,flags in [('libsharp_loop.so','native_loop.cpp',['-shared','-fPIC','-mfpu=neon','-Wno-return-type-c-linkage','-ldl','-lmediandk']),('sharp_audio','audio_record.cpp',['-laaudio'])]:
    target=root/'assets'/name
    subprocess.run(common+[str(root/'native'/source),*flags,'-o',str(target)],check=True,env=env)
    target.with_suffix(target.suffix+'.b64').write_text(base64.b64encode(target.read_bytes()).decode()+'\n',encoding='ascii')
print('Built Android video and audio clients and refreshed base64 assets.')
