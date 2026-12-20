# Blender -b --python encode.py -- FRAMESDIR OUT.mp4
import bpy, sys, os
a = sys.argv[sys.argv.index('--') + 1:]
src, out = a[0], a[1]
files = sorted(f for f in os.listdir(src) if f.startswith('f_') and f.endswith('.jpg'))
sc = bpy.context.scene
sc.render.resolution_x = sc.render.resolution_y = 1080
sc.render.fps = 24
se = sc.sequence_editor_create()
coll = se.strips if hasattr(se, 'strips') else se.sequences
st = coll.new_image('frames', os.path.join(src, files[0]), 1, 1)
for f in files[1:]:
    st.elements.append(f)
sc.frame_start, sc.frame_end = 1, len(files)
r = sc.render
r.image_settings.media_type = 'VIDEO'
r.image_settings.file_format = 'FFMPEG'
r.ffmpeg.format = 'MPEG4'
r.ffmpeg.codec = 'H264'
r.ffmpeg.constant_rate_factor = 'HIGH'
r.ffmpeg.ffmpeg_preset = 'GOOD'
r.ffmpeg.gopsize = 24
r.ffmpeg.audio_codec = 'NONE'
r.use_sequencer = True
r.filepath = out
bpy.ops.render.render(animation=True)
print('ENC_OK', out, len(files))
