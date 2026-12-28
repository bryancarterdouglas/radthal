# Rend le demi-tour de la pièce (480 images, fond transparent) pour la vidéo du site. Module bpy requis.
# Usage : python rendre_tour.py DOSSIER        (reprend là où il s'est arrêté ; les images paires d'abord)
# Puis  : python assembler_video.py DOSSIER 1 120 ../../docs/piece/tour.mp4
import sys, os, math, bpy

ici = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(ici, "construire_piece.py"), encoding="utf-8").read())
out = os.path.abspath(sys.argv[1]); os.makedirs(out, exist_ok=True)
sc = build_scene("Radthal_Film", mode="sprite", res=560, samples=12)
compose(sc, "sprite")
sc.render.use_persistent_data = True
sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.02
sc.cycles.seed = 0; sc.cycles.use_animated_seed = False
piv = sc.objects["RD_Pivot"]; depart = math.radians(-38.0)
for k in list(range(0, 480, 2)) + list(range(1, 480, 2)):
    f = os.path.join(out, "f_%03d.png" % k)
    if not os.path.exists(f):
        piv.rotation_euler[2] = depart + math.pi * k / 480          # la pièce est identique après un demi-tour
        sc.render.filepath = f
        bpy.ops.render.render(write_still=True, scene=sc.name)
        print("image", k, flush=True)
