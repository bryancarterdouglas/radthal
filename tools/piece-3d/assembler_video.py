# Assemble les images rendues par Blender en une video "couleur | transparence" pour le site.
# Usage : python assembler_video.py DOSSIER_IMAGES PAS IMAGES_PAR_SECONDE SORTIE.mp4
#   DOSSIER_IMAGES contient f_000.png ... f_479.png (560 px, fond transparent) ; PAS = 1 (toutes) ou 2 (une sur deux).
import sys, subprocess
import numpy as np
from PIL import Image

src, pas, ips, sortie = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1024x512", "-r", ips, "-i", "-",
                       "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "veryslow",
                       "-crf", "23", "-profile:v", "high", "-g", "12", "-colorspace", "bt709", "-color_primaries", "bt709",
                       "-color_trc", "bt709", "-movflags", "+faststart", "-an", sortie], stdin=subprocess.PIPE)
for k in range(0, 480, pas):
    im = np.array(Image.open("%s/f_%03d.png" % (src, k)).convert("RGBA").crop((24, 24, 536, 536)))
    couleur = ((im[..., :3].astype(np.uint16) * im[..., 3:] + 127) // 255).astype(np.uint8)   # couleur sur noir
    alpha = np.repeat(im[..., 3:], 3, axis=2)                                                  # transparence en gris
    ff.stdin.write(np.hstack([couleur, alpha]).tobytes())
ff.stdin.close()
if ff.wait():
    sys.exit("ffmpeg a echoue")
