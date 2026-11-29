import base64,pathlib
root=pathlib.Path(__file__).resolve().parents[1]
for name in ['libsharp_loop.so','sharp_audio']:
    p=root/'assets'/name;p.write_bytes(base64.b64decode(p.with_suffix(p.suffix+'.b64').read_text()));p.chmod(0o755)
print('Restored Android capture and audio clients.')
