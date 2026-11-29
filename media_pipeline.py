"""Host video conversion. Re-time frames without duplicating or dropping pictures."""
def preview_command(ffmpeg,input_args):
    return [ffmpeg,'-hide_banner','-loglevel','error']+input_args+[
        '-i','pipe:0','-map','0:v:0','-an','-vf','setpts=N/30/TB','-enc_time_base','1:30',
        '-fps_mode','passthrough','-c:v','mjpeg','-threads','1','-q:v','5',
        '-f','image2pipe','-flush_packets','1','pipe:1']
