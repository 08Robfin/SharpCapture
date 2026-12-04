"""Host video conversion. Re-time frames without duplicating or dropping pictures."""
import os


def adb_stream_args(transport=None, windows=None):
    """Preserve media bytes: Windows shell stdout translates LF into CRLF."""
    if windows is None:windows=os.name=='nt'
    if transport is None:transport='exec-out' if windows else 'shell-v2'
    if transport=='exec-out':return ['exec-out']
    if transport=='shell-v2':return ['shell','-T']
    raise ValueError('Unknown ADB stream transport')

def preview_command(ffmpeg,input_args):
    return [ffmpeg,'-hide_banner','-loglevel','error']+input_args+[
        '-i','pipe:0','-map','0:v:0','-an','-vf','setpts=N/30/TB','-enc_time_base','1:30',
        '-fps_mode','passthrough','-c:v','mjpeg','-threads','1','-q:v','5',
        '-f','image2pipe','-flush_packets','1','pipe:1']
