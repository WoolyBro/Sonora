import bpy, sys, os
import numpy as np
frames = [int(x) for x in os.environ["FRAMES"].split(",")]
d = os.environ["DIR"]
imgs = [bpy.data.images.load(os.path.join(d, f"shot_{f:04d}.png")) for f in frames]
w, h = imgs[0].size
cols = 2
rows = (len(imgs) + 1) // 2
buf = np.zeros((h * rows, w * cols, 4), dtype=np.float32)
for i, im in enumerate(imgs):
    a = np.array(im.pixels[:], dtype=np.float32).reshape(h, w, 4)
    r, c = divmod(i, cols)
    buf[(rows - 1 - r) * h:(rows - r) * h, c * w:(c + 1) * w] = a
out = bpy.data.images.new("sheet", w * cols, h * rows)
out.pixels = buf.ravel()
out.filepath_raw = os.path.join(d, "sheet.png")
out.file_format = "PNG"
out.save()
