# Exporte le R de la pièce (positions + normales) pour le site : docs/piece/r.js
# Usage, avec le module bpy : python exporter_r.py
import base64, os, array
ici = os.path.dirname(os.path.abspath(__file__))
exec(open(os.path.join(ici, "construire_piece.py"), encoding="utf-8").read())
me = r_mesh({"R": bpy.data.materials.new("R")})
me.calc_loop_triangles()
cn = me.corner_normals
d = array.array("h")
for t in me.loop_triangles:
    for li, vi in zip(t.loops, t.vertices):
        co = me.vertices[vi].co
        n = t.normal if abs(t.normal.z) > 0.99 else cn[li].vector   # dessus bien plat : pas de stries
        d.extend(int(round(v * 20000)) for v in co)
        d.extend(int(round(v * 32000)) for v in n)
with open(os.path.join(ici, "..", "..", "docs", "piece", "r.js"), "w") as f:
    f.write("/* le R : triangles (x, y, z, nx, ny, nz) en entiers 16 bits ; produit par tools/piece-3d/exporter_r.py */\n")
    f.write('window.RD_R="%s";\n' % base64.b64encode(d.tobytes()).decode())
print(len(d) // 6, "sommets")
