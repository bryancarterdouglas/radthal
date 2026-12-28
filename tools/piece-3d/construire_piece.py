# Pièce Radthal : modèle 3D complet (corps, rebord et face gravés au laser, perles, six cibles, R).
# La gravure du R demande le module shapely (Blender ne le contient pas : python -m pip install shapely).
# Fonctionne dans Blender 5.3 (connecteur) et dans le module bpy du bac à sable. Travaille dans une scène à part.
import bpy, bmesh, math, re, random
import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient
from mathutils import Vector, geometry

U = 0.01                                  # 1 unité du dessin SVG (256 x 256) = 0,01 unité Blender : rayon de la pièce 1,28
R_OUT, R_FACE, R_PEARL = 1.24, 1.06, 0.94      # 1,24 = rayon du logo officiel (496 px sur 512)
Z_TOP, Z_FACE = 0.100, 0.072              # demi-épaisseur ; hauteur du fond de face


# ---------------------------------------------------------------- outils
def lin(h):
    h = h.lstrip('#')
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c) + (1.0,)


def sock(node, name, value):
    s = node.inputs.get(name)
    if s is not None:
        s.default_value = value
    return s


def new_mat(name, base="#808080", metal=0.0, rough=0.5, **kw):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    sock(bsdf, "Base Color", lin(base))
    sock(bsdf, "Metallic", metal)
    sock(bsdf, "Roughness", rough)
    for k, v in kw.items():
        sock(bsdf, k.replace("_", " "), v)
    m["bsdf"] = bsdf.name
    return m


def bsdf_of(m):
    return m.node_tree.nodes[m["bsdf"]]


def tex_noise(nt, scale, detail=6, rough=0.55):
    n = nt.nodes.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    return n


def ramp(nt, lo, hi, a=0.0, b=1.0):
    r = nt.nodes.new("ShaderNodeMapRange")
    r.inputs["From Min"].default_value = a
    r.inputs["From Max"].default_value = b
    r.inputs["To Min"].default_value = lo
    r.inputs["To Max"].default_value = hi
    return r


# ---------------------------------------------------------------- matières (textures PBR procédurales)
def build_materials():
    M = {}
    # émail bleu : peu métallique, vernis brillant, grain fin, bords usés qui laissent voir le métal
    def wear_mask(nt, radius, lo, hi):
        bv = nt.nodes.new("ShaderNodeBevel"); bv.inputs["Radius"].default_value = radius; bv.samples = 4
        ge = nt.nodes.new("ShaderNodeNewGeometry")
        dp = nt.nodes.new("ShaderNodeVectorMath"); dp.operation = 'DOT_PRODUCT'
        L(nt, bv.outputs["Normal"], dp.inputs[0]); L(nt, ge.outputs["Normal"], dp.inputs[1])
        mp = ramp(nt, 1.0, 0.0, lo, hi); mp.clamp = True       # 1 = bord (normales différentes), 0 = plat
        L(nt, dp.outputs["Value"], mp.inputs["Value"])
        return mp.outputs["Result"], bv
    for key, nm, hexa, metal, rough, coat in (("bleu", "RD_Bleu", "#0055A4", 0.12, 0.30, 0.75), ("R", "RD_R", "#0055A4", 0.10, 0.26, 0.9)):
        m = new_mat(nm, hexa, metal=metal, rough=rough, Coat_Weight=coat, Coat_Roughness=0.05)
        nt, b = m.node_tree, bsdf_of(m)
        n1 = tex_noise(nt, 38.0, 4, 0.6)
        r1 = ramp(nt, rough - 0.07, rough + 0.12)
        L(nt, n1.outputs["Fac"], r1.inputs["Value"]); L(nt, r1.outputs["Result"], b.inputs["Roughness"])
        n2 = nt.nodes.new("ShaderNodeTexNoise"); n2.noise_dimensions = '3D'
        n2.inputs["Scale"].default_value = 900.0; n2.inputs["Detail"].default_value = 1.0
        bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.07; bump.inputs["Distance"].default_value = 0.002
        L(nt, n2.outputs["Fac"], bump.inputs["Height"]); L(nt, bump.outputs["Normal"], b.inputs["Normal"])
        wm, _bv = wear_mask(nt, 0.012, 0.93, 0.995)
        mixc = nt.nodes.new("ShaderNodeMix"); mixc.data_type = 'RGBA'
        mixc.inputs["A"].default_value = lin(hexa); mixc.inputs["B"].default_value = lin("#b9c6dc")
        L(nt, wm, mixc.inputs["Factor"]); L(nt, mixc.outputs["Result"], b.inputs["Base Color"])
        mm = nt.nodes.new("ShaderNodeMath"); mm.operation = 'MAXIMUM'; mm.inputs[1].default_value = metal
        L(nt, wm, mm.inputs[0]); L(nt, mm.outputs[0], b.inputs["Metallic"])
        M[key] = m
    # fond de face : émail noir bleuté, laqué, peau d'orange très légère
    m = new_mat("RD_Fond", "#050b17", metal=0.0, rough=0.16, Coat_Weight=1.0, Coat_Roughness=0.025, Specular_IOR_Level=0.6)
    nt, b = m.node_tree, bsdf_of(m)
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 260.0; n.inputs["Detail"].default_value = 2.0
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.03; bump.inputs["Distance"].default_value = 0.002
    nt.links.new(n.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Coat Normal"] if "Coat Normal" in b.inputs else b.inputs["Normal"])
    # poli, sans vernis : un miroir parfait renvoyait les lampes en grands rectangles blancs qui effaçaient la gravure
    sock(b, "Base Color", lin("#16396e")); sock(b, "Metallic", 1.0); sock(b, "Roughness", 0.16); sock(b, "Coat Weight", 0.0)
    M["fond"] = m
    # sillons de la gravure : parois dans l'ombre, fond en métal mis à nu par le laser
    M["sillon"] = new_mat("RD_Grav", "#8796b4", metal=1.0, rough=0.26)
    M["sillon_fond"] = new_mat("RD_GravFond", "#eef3fa", metal=0.55, rough=0.42,
                               Emission_Color=(0.55, 0.62, 0.75, 1.0), Emission_Strength=0.16)
    # perles : métal poli
    M["perle"] = new_mat("RD_Perle", "#b4b8bf", metal=0.55, rough=0.30, Coat_Weight=0.4, Coat_Roughness=0.08)
    # cibles : émail rouge + fond sombre
    M["rouge"] = new_mat("RD_Rouge", "#EF4135", metal=0.15, rough=0.20, Coat_Weight=1.0, Coat_Roughness=0.03)
    M["cible_fond"] = new_mat("RD_CibleFond", "#02122a", metal=0.0, rough=0.12, Coat_Weight=1.0, Coat_Roughness=0.03)
    # sol laqué noir bleuté (reflet de la pièce)
    M["sol"] = new_mat("RD_Sol", "#03060c", metal=0.0, rough=0.11, Coat_Weight=0.0, Specular_IOR_Level=0.7)
    # éclats de poussière lumineuse
    m = bpy.data.materials.new("RD_Eclat"); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = lin("#7ef0e0"); e.inputs["Strength"].default_value = 12.0
    nt.links.new(e.outputs["Emission"], o.inputs["Surface"])
    M["eclat"] = m
    return M


# ---------------------------------------------------------------- gravure laser : sillons creusés dans la géométrie
# Parois inclinées et fond plat. Cotes en unités Blender (rayon de la pièce : 1,24).
P_FACE = {"haut": 0.0135, "fond": 0.0055, "prof": 0.0140}          # 120 rayons sur chaque face
P_TOUR = {"haut": 0.0145, "fond": 0.0060, "prof": 0.0130}          # rebord et tranche
AUTOUR = {"d": 0.033}                                              # trait autour du R : du bord du R au milieu du trait
LETTRE = {"d": 0.0165, "haut": 0.0110, "fond": 0.0045, "prof": 0.0100}     # trait sur la lettre
H_R, BISEAU = 0.024, 0.0022                                        # relief du R et chanfrein
SILLON_MUR, SILLON_FOND = 2, 3                                     # cases de matière du corps


def _boucles_r():
    """Contour du R échantillonné finement : liste de boucles (la première est l'extérieur)."""
    boucles = []
    for spl in svg_curve(R_PATH, "RD_R_contour").splines:
        pts, out = spl.bezier_points, []
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            if (a.handle_right - a.co).length < 1e-9 and (b.handle_left - b.co).length < 1e-9:
                out.append((a.co.x, a.co.y))
            else:
                seg = geometry.interpolate_bezier(a.co, a.handle_right, b.handle_left, b.co, 24)
                out.extend((p.x, p.y) for p in seg[:-1])
        boucles.append(out)
    boucles.sort(key=lambda c: -abs(Polygon(c).area))
    return boucles


def _poly_r():
    b = _boucles_r()
    return orient(Polygon(b[0], b[1:]).buffer(0), 1.0)


def _anneaux(forme, pas=0.008):
    """Toutes les boucles d'une forme shapely (éventuellement en plusieurs morceaux)."""
    morceaux = getattr(forme, "geoms", [forme])
    for p in morceaux:
        if p.is_empty:
            continue
        for ring in [p.exterior, *p.interiors]:
            pts = list(shapely.segmentize(ring, pas).coords)[:-1]
            if len(pts) > 2:
                yield pts


class _Plan:
    def __init__(self):
        self.pts, self.aretes = [], []

    def ligne(self, pts, fermee=False):
        i0 = len(self.pts)
        self.pts += [Vector(p) for p in pts]
        self.aretes += [(i0 + k, i0 + k + 1) for k in range(len(pts) - 1)]
        if fermee:
            self.aretes.append((i0 + len(pts) - 1, i0))

    def trianguler(self):
        v, _e, f, *_ = geometry.delaunay_2d_cdt(self.pts, self.aretes, [], 0, 1e-7)
        return np.array([(p.x, p.y) for p in v]), f


def _trapeze(x, demi_haut, demi_fond):
    return np.clip((demi_haut - np.abs(x)) / (demi_haut - demi_fond), 0.0, 1.0)


def _face_r():
    """Disque d'une face : 120 rayons creusés (un long, un court, tous les 3°) qui partent du trait autour du R."""
    R = _poly_r(); bord = R.boundary
    hw, bw, prof = P_FACE["haut"] / 2, P_FACE["fond"] / 2, P_FACE["prof"]
    d0 = AUTOUR["d"]
    rayons = [0.04, 0.10, 0.149, 0.19, 0.23, 0.28, 0.33, 0.379, 0.42, 0.47, 0.53, 0.59, 0.65, 0.71,
              0.77, 0.83, 0.89, 0.95, 1.00, 1.020, 1.038, 1.042]
    ouvert = math.radians(1.40)
    plan = _Plan()
    anneaux = []
    for r in rayons:
        a = min(hw / r, ouvert); b = a * bw / hw
        anneaux.append([(r * math.cos(th), r * math.sin(th))
                        for i in range(120) for th in (math.radians(3 * i) + k for k in (-a, -b, b, a))])
    for ring in anneaux:
        plan.ligne(ring, fermee=True)
    for j in range(480):
        debut = 0.149 if (j // 4) % 2 == 0 else 0.379
        plan.ligne([anneaux[k][j] for k, r in enumerate(rayons) if r >= debut - 1e-9])
    for s in (d0 - hw, d0 - bw, d0 + bw, d0 + hw):
        for ring in _anneaux(R.buffer(s, quad_segs=12)):
            plan.ligne(ring, fermee=True)
    plan.ligne([(0.0, 0.0)])

    def creux(xy):
        x, y = xy[:, 0], xy[:, 1]
        r = np.hypot(x, y); th = np.arctan2(y, x)
        pas = math.radians(3.0)
        i = np.round(th / pas).astype(int)
        delta = th - i * pas
        a = np.minimum(hw / np.maximum(r, 1e-6), ouvert); b = a * bw / hw
        r0 = np.where(i % 2 == 0, 0.15, 0.38)
        rayon = _trapeze(delta, a, b) * np.clip((r - r0) / 0.04, 0, 1) * np.clip((1.038 - r) / 0.018, 0, 1)
        dist = shapely.distance(bord, shapely.points(xy))
        dedans = shapely.contains_xy(R, x, y)
        contour = _trapeze(dist - d0, hw, bw) * (r < 1.0)
        c = np.where(dist >= d0, np.maximum(rayon, contour), contour)      # les rayons partent du trait
        return np.where(dedans, 0.0, c)

    xy, faces = plan.trianguler()
    r = np.hypot(xy[:, 0], xy[:, 1])
    z = np.where(r > 1.0405, Z_FACE - 0.0002, Z_FACE) - prof * creux(xy)
    tris = np.array(faces)
    centres = xy[tris].mean(axis=1)
    garde = np.hypot(centres[:, 0], centres[:, 1]) < 1.0425
    pc = creux(centres)
    mats = np.where(pc < 0.04, 1, np.where(pc > 0.97, SILLON_FOND, SILLON_MUR))
    return xy, z, tris[garde], mats[garde]


def _angles_tour():
    """Angles du rebord : 120 sillons (tous les 3°) et des points intermédiaires pour un cercle parfait."""
    a = P_TOUR["haut"] / 2 / 1.17; b = P_TOUR["fond"] / 2 / 1.17
    out = []
    for i in range(120):
        c = math.radians(3.0 * i)
        out += [(c - a, 0, "mur"), (c - b, 1, "fond"), (c + b, 1, "mur"), (c + a, 0, "plat")]
        debut, fin = c + a, c + math.radians(3.0) - a
        n = max(1, int(round((fin - debut) / math.radians(0.2))))
        out += [(debut + (fin - debut) * k / n, 0, "plat") for k in range(1, n)]
    return out


def _tour(bm):
    s = math.sqrt(0.5)
    haut = [  # (r, z, creusé, normale_r, normale_z, matière)
        (1.040, Z_FACE, 0, 0, 1, 0), (1.048, 0.082, 0, 0, 1, 0), (1.055, 0.095, 0, 0, 1, 0), (1.060, 0.0985, 0, 0, 1, 0),
        (1.070, Z_TOP, 0, 0, 1, 0), (1.077, Z_TOP, 0, 0, 1, 0), (1.090, Z_TOP, 1, 0, 1, 0), (1.150, Z_TOP, 1, 0, 1, 0),
        (1.215, Z_TOP, 1, 0, 1, 0), (1.228, Z_TOP, 1, 0, 1, 0), (1.2345, 0.0985, 1, 0.38, 0.92, 0),
        (1.2380, 0.095, 1, s, s, 0), (1.2395, 0.090, 1, 0.92, 0.38, 0), (1.240, 0.084, 1, 1, 0, 0), (1.240, 0.0, 1, 1, 0, 0)]
    profil = haut + [(r, -z, k, nr, -nz, m) for r, z, k, nr, nz, m in reversed(haut[:-1])]
    angles = _angles_tour()
    prof = P_TOUR["prof"]
    anneaux = []
    for r, z, k, nr, nz, _m in profil:
        anneaux.append([bm.verts.new(((r - prof * k * d * nr) * math.cos(th), (r - prof * k * d * nr) * math.sin(th),
                                      z - prof * k * d * nz)) for th, d, _t in angles])
    n = len(angles)
    for p in range(len(profil) - 1):
        A, B = anneaux[p], anneaux[p + 1]
        creux = profil[p][2] or profil[p + 1][2]
        for j in range(n):
            jn = (j + 1) % n
            typ = angles[j][2]
            f = bm.faces.new((A[j], B[j], B[jn], A[jn]))
            f.smooth = True
            f.material_index = profil[p][5] if (not creux or typ == "plat") else (SILLON_FOND if typ == "fond" else SILLON_MUR)


def make_body(M, N=None):
    mesh = bpy.data.meshes.new("RD_Corps")
    bm = bmesh.new()
    xy, z, tris, mats = _face_r()
    for retourne in (False, True):                           # face arrière : la face avant retournée de 180°
        sx, sz = (-1.0, -1.0) if retourne else (1.0, 1.0)
        vs = [bm.verts.new((sx * p[0], p[1], sz * h)) for p, h in zip(xy, z)]
        for t, m in zip(tris, mats):
            try:
                f = bm.faces.new((vs[t[0]], vs[t[1]], vs[t[2]]))
            except ValueError:
                continue
            f.material_index = int(m); f.smooth = True
    for v in [v for v in bm.verts if not v.link_faces]:
        bm.verts.remove(v)
    _tour(bm)
    bm.normal_update()
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(24):
            e.smooth = False
    bm.to_mesh(mesh); bm.free()
    for m in (M["bleu"], M["fond"], M["sillon"], M["sillon_fond"]):
        mesh.materials.append(m)
    return mesh


# ---------------------------------------------------------------- tracé du R
def svg_curve(d, name="RD_R"):
    """Convertit un tracé SVG (M L H V C Z en absolu) en courbe de Bézier Blender."""
    toks = re.findall(r"[MLHVCZ]|-?\d*\.?\d+(?:e-?\d+)?", d)
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '2D'
    pos = lambda x, y: Vector(((x - 128) * U, -(y - 128) * U, 0))
    st = {"i": 0, "cur": (0, 0), "spl": None, "start": None, "first": False}

    def num():
        v = float(toks[st["i"]]); st["i"] += 1; return v

    def add_pt(p, hl=None):
        spl = st["spl"]
        if st["first"]:
            bp = spl.bezier_points[0]; st["first"] = False
        else:
            spl.bezier_points.add(1); bp = spl.bezier_points[-1]
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = 'FREE'
        bp.handle_left = hl if hl is not None else p
        bp.handle_right = p

    def closes(x, y):
        return st["start"] is not None and abs(x - st["start"][0]) < 1e-6 and abs(y - st["start"][1]) < 1e-6
    cmd = None
    while st["i"] < len(toks):
        if toks[st["i"]] in "MLHVCZ":
            cmd = toks[st["i"]]; st["i"] += 1
            if cmd == "Z":
                st["spl"].use_cyclic_u = True; st["cur"] = st["start"]; continue
        if cmd == "M":
            x, y = num(), num()
            st["spl"] = cu.splines.new('BEZIER'); st["first"] = True; st["start"] = st["cur"] = (x, y)
            add_pt(pos(x, y)); cmd = "L"; continue
        if cmd in ("L", "H", "V"):
            if cmd == "L": x, y = num(), num()
            elif cmd == "H": x = num(); y = st["cur"][1]
            else: y = num(); x = st["cur"][0]
            if not closes(x, y):
                add_pt(pos(x, y))
            st["cur"] = (x, y)
        elif cmd == "C":
            x1, y1, x2, y2, x, y = [num() for _ in range(6)]
            st["spl"].bezier_points[len(st["spl"].bezier_points) - 1].handle_right = pos(x1, y1)
            if closes(x, y):
                st["spl"].bezier_points[0].handle_left = pos(x2, y2)
            else:
                add_pt(pos(x, y), hl=pos(x2, y2))
            st["cur"] = (x, y)
    return cu


R_PATH = ("M75 77.13 88.2 78.3C88.49 93.4 88.49 108.5 88.49 123.75V130.2C88.49 145.45 88.49 160.55 88.2 175.36L75 176.67V181.66H126.9V176.67"
          "L113.41 175.36C112.97 160.4 112.97 145.3 112.97 129.91H120.01C131.3 129.91 134.82 135.77 136.87 147.79L141.12 168.02C142.59 179.9 150.07 183.86 163.55 183.86"
          "C170.88 183.86 174.99 183.13 181 181.66V176.67L167.95 175.8L163.41 151.75C160.91 137.24 155.64 129.03 136.43 126.53C159.59 123.02 167.66 111.73 167.66 99.7"
          "C167.66 82.26 153.58 72.14 127.93 72.14H75ZM113.41 77.71H121.62C136.43 77.71 144.2 85.63 144.2 100.14C144.2 113.49 137.9 124.48 121.48 124.48H112.97"
          "C112.97 107.62 112.97 92.52 113.41 77.71Z")


# ---------------------------------------------------------------- nœuds de géométrie (instanciation)
def gn_group(name):
    nt = bpy.data.node_groups.new(name, "GeometryNodeTree")
    nt.interface.new_socket("Geometry", in_out='OUTPUT', socket_type='NodeSocketGeometry')
    return nt


def G(nt, typ, inputs=None, **props):
    n = nt.nodes.new(typ)
    for k, v in props.items():
        setattr(n, k, v)
    for k, v in (inputs or {}).items():
        n.inputs[k].default_value = v
    return n


def L(nt, a, b):
    nt.links.new(a, b)


def mth(nt, op, a=None, b=None, c=None):
    n = nt.nodes.new("ShaderNodeMath"); n.operation = op
    for i, v in enumerate((a, b, c)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            L(nt, v, n.inputs[i])
    return n.outputs[0]


def xyz(nt, x, y, z):
    n = nt.nodes.new("ShaderNodeCombineXYZ")
    for i, v in enumerate((x, y, z)):
        if isinstance(v, (int, float)):
            n.inputs[i].default_value = v
        else:
            L(nt, v, n.inputs[i])
    return n.outputs[0]


def euler_rot(nt, vec):
    n = nt.nodes.new("FunctionNodeEulerToRotation")
    L(nt, vec, n.inputs[0])
    return n.outputs[0]


def transform(nt, geo, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    n = nt.nodes.new("GeometryNodeTransform")
    L(nt, geo, n.inputs["Geometry"])
    n.inputs["Translation"].default_value = loc
    n.inputs["Rotation"].default_value = rot
    n.inputs["Scale"].default_value = scale
    return n.outputs["Geometry"]


def setmat(nt, geo, mat):
    n = nt.nodes.new("GeometryNodeSetMaterial")
    L(nt, geo, n.inputs["Geometry"]); n.inputs["Material"].default_value = mat
    return n.outputs["Geometry"]


def smooth(nt, geo, on=True):
    n = nt.nodes.new("GeometryNodeSetShadeSmooth")
    L(nt, geo, n.inputs["Mesh"]); n.inputs["Shade Smooth"].default_value = on
    return n.outputs[0]


def join(nt, geos):
    n = nt.nodes.new("GeometryNodeJoinGeometry")
    for g in geos:
        L(nt, g, n.inputs["Geometry"])
    return n.outputs["Geometry"]


def ring_instances(nt, count, radius, z, off_deg, proto, sel=None, scale=(1, 1, 1), yaw_extra=0.0):
    """Place `proto` sur un cercle : `count` points, rayon `radius`, hauteur `z`, décalage d'angle `off_deg`. Chaque instance est tournée vers l'extérieur."""
    line = G(nt, "GeometryNodeMeshLine", {"Count": count})
    idx = nt.nodes.new("GeometryNodeInputIndex").outputs[0]
    ang = mth(nt, 'ADD', mth(nt, 'MULTIPLY', idx, 2 * math_pi / count), off_deg * math_pi / 180.0)
    pos = xyz(nt, mth(nt, 'MULTIPLY', mth(nt, 'COSINE', ang), radius), mth(nt, 'MULTIPLY', mth(nt, 'SINE', ang), radius), z)
    sp = G(nt, "GeometryNodeSetPosition")
    L(nt, line.outputs["Mesh"], sp.inputs["Geometry"]); L(nt, pos, sp.inputs["Position"])
    iop = G(nt, "GeometryNodeInstanceOnPoints")
    L(nt, sp.outputs["Geometry"], iop.inputs["Points"])
    L(nt, proto, iop.inputs["Instance"])
    L(nt, euler_rot(nt, xyz(nt, 0.0, 0.0, mth(nt, 'ADD', ang, yaw_extra))), iop.inputs["Rotation"])
    iop.inputs["Scale"].default_value = scale
    if sel is not None:
        L(nt, sel(idx), iop.inputs["Selection"])
    return iop.outputs["Instances"]


math_pi = 3.141592653589793


def en(sockets, name):
    """Premier socket actif portant ce nom (le nœud Random Value en a un par type de donnée)."""
    return [s for s in sockets if s.name == name and s.enabled][0]


def cmp_mod(nt, modulo, equal):
    def f(idx):
        m = mth(nt, 'MODULO', idx, float(modulo))
        c = nt.nodes.new("FunctionNodeCompare"); c.data_type = 'FLOAT'
        c.operation = 'LESS_THAN' if equal else 'GREATER_THAN'
        L(nt, m, c.inputs["A"]); c.inputs["B"].default_value = 0.5
        return c.outputs[0]
    return f


def build_face_group(M):
    """Tout ce qui est posé sur une face : 42 perles et 6 cibles (cible = disque sombre + anneau rouge + point rouge)."""
    nt = gn_group("RD_Face")
    out = nt.nodes.new("NodeGroupOutput")
    zf = Z_FACE
    # --- perle (sphère aplatie)
    sph = G(nt, "GeometryNodeMeshUVSphere", {"Segments": 32, "Rings": 16, "Radius": 0.037})
    perle = setmat(nt, smooth(nt, transform(nt, sph.outputs["Mesh"], loc=(0, 0, 0.004), scale=(1, 1, 0.55))), M["perle"])
    pearls = ring_instances(nt, 48, R_PEARL, zf, 0.0, perle, sel=cmp_mod(nt, 8, False))
    # --- cible
    disc = G(nt, "GeometryNodeMeshCylinder", {"Vertices": 64, "Radius": 0.076, "Depth": 0.010})
    disc_g = setmat(nt, transform(nt, disc.outputs["Mesh"], loc=(0, 0, 0.004)), M["cible_fond"])
    c1 = G(nt, "GeometryNodeCurvePrimitiveCircle", {"Resolution": 64, "Radius": 0.074})
    c2 = G(nt, "GeometryNodeCurvePrimitiveCircle", {"Resolution": 16, "Radius": 0.016})
    c2m = nt.nodes.new("GeometryNodeCurveToMesh")
    L(nt, c1.outputs["Curve"], c2m.inputs["Curve"]); L(nt, c2.outputs["Curve"], c2m.inputs["Profile Curve"])
    ring_g = setmat(nt, smooth(nt, transform(nt, c2m.outputs["Mesh"], loc=(0, 0, 0.010), scale=(1, 1, 0.55))), M["rouge"])
    dot = G(nt, "GeometryNodeMeshUVSphere", {"Segments": 32, "Rings": 16, "Radius": 0.024})
    dot_g = setmat(nt, smooth(nt, transform(nt, dot.outputs["Mesh"], loc=(0, 0, 0.009), scale=(1, 1, 0.6))), M["rouge"])
    cible = join(nt, [disc_g, ring_g, dot_g])
    targets = ring_instances(nt, 48, R_PEARL, zf, 0.0, cible, sel=cmp_mod(nt, 8, True))
    res = join(nt, [pearls, targets])
    L(nt, res, out.inputs[0])
    return nt


def build_dust_group(M, count=260, seed=7, box=((-2.9, -1.2, 0.15), (2.9, 4.2, 3.7)), size=(0.003, 0.010), strength=12.0, name="RD_Poussiere"):
    nt = gn_group(name)
    out = nt.nodes.new("NodeGroupOutput")
    pts = G(nt, "GeometryNodePoints", {"Count": count})
    rv = G(nt, "FunctionNodeRandomValue", {}, data_type='FLOAT_VECTOR')
    en(rv.inputs, "Min").default_value = box[0]
    en(rv.inputs, "Max").default_value = box[1]
    en(rv.inputs, "Seed").default_value = seed
    L(nt, [o for o in rv.outputs if o.enabled][0], pts.inputs["Position"])
    rs = G(nt, "FunctionNodeRandomValue", {}, data_type='FLOAT')
    en(rs.inputs, "Min").default_value = size[0]
    en(rs.inputs, "Max").default_value = size[1]
    en(rs.inputs, "Seed").default_value = seed + 1
    r_out = [o for o in rs.outputs if o.enabled][0]
    sph = G(nt, "GeometryNodeMeshUVSphere", {"Segments": 12, "Rings": 6, "Radius": 1.0})
    mm = M["eclat"].copy(); mm.name = name + "_mat"
    [n for n in mm.node_tree.nodes if n.type == "EMISSION"][0].inputs["Strength"].default_value = strength
    sg = setmat(nt, smooth(nt, sph.outputs["Mesh"]), mm)
    iop = G(nt, "GeometryNodeInstanceOnPoints")
    L(nt, pts.outputs[0], iop.inputs["Points"]); L(nt, sg, iop.inputs["Instance"])
    L(nt, xyz(nt, r_out, r_out, r_out), iop.inputs["Scale"])
    L(nt, iop.outputs["Instances"], out.inputs[0])
    return nt


# ---------------------------------------------------------------- le R en relief et son trait gravé
def r_mesh(M, height=H_R, bevel=BISEAU):
    R = _poly_r(); bord = R.boundary
    d, hw, bw, prof = LETTRE["d"], LETTRE["haut"] / 2, LETTRE["fond"] / 2, LETTRE["prof"]
    plan = _Plan()
    contours = [list(ring.coords)[:-1] for ring in [R.exterior, *R.interiors]]
    for c in contours:
        plan.ligne(c, fermee=True)
    for s in (bevel, d - hw, d - bw, d + bw, d + hw):
        for ring in _anneaux(R.buffer(-s, quad_segs=12)):
            plan.ligne(ring, fermee=True)
    xy, faces = plan.trianguler()
    dist = shapely.distance(bord, shapely.points(xy))
    z = np.where(dist < bevel, height - bevel + dist, height - prof * _trapeze(dist - d, hw, bw))
    tris = np.array(faces)
    centres = xy[tris].mean(axis=1)
    garde = shapely.contains_xy(R, centres[:, 0], centres[:, 1])
    ec = np.abs(shapely.distance(bord, shapely.points(centres)) - d)
    mats = np.where(ec < bw, 2, np.where(ec < hw, 1, 0))

    bm = bmesh.new()
    vs = [bm.verts.new((p[0], p[1], h)) for p, h in zip(xy, z)]
    for t, g, m in zip(tris, garde, mats):
        if g:
            f = bm.faces.new((vs[t[0]], vs[t[1]], vs[t[2]]))
            f.material_index = int(m); f.smooth = True
    for c in contours:                                        # les flancs de la lettre
        bas = [bm.verts.new((x, y, 0.0)) for x, y in c]
        haut = [bm.verts.new((x, y, height - bevel)) for x, y in c]
        for i in range(len(c)):
            j = (i + 1) % len(c)
            f = bm.faces.new((bas[i], bas[j], haut[j], haut[i]))
            f.smooth = True
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-6)
    for v in [v for v in bm.verts if not v.link_faces]:
        bm.verts.remove(v)
    bm.normal_update()
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(24):
            e.smooth = False
    me = bpy.data.meshes.new("RD_R")
    bm.to_mesh(me); bm.free()
    for m in (M["R"], M["sillon"], M["sillon_fond"]):
        me.materials.append(m)
    return me


# ---------------------------------------------------------------- scène complète
def look_at(obj, target):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def add_light(col, name, kind, loc, target, energy, color, size=1.0, size_y=None, **kw):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy; ld.color = color
    if kind == 'AREA':
        ld.shape = 'RECTANGLE' if size_y else 'SQUARE'
        ld.size = size
        if size_y:
            ld.size_y = size_y
    if kind == 'SPOT':
        ld.spot_size = kw.get("spot", math.radians(30)); ld.spot_blend = kw.get("blend", 0.6); ld.shadow_soft_size = size
    for k, v in kw.items():
        if hasattr(ld, k) and k not in ("spot", "blend"):
            setattr(ld, k, v)
    ob = bpy.data.objects.new(name, ld); ob.location = loc
    col.objects.link(ob); look_at(ob, target)
    return ob


def emissive_card(col, name, loc, target, size, color, strength, camera_visible=False):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(name, me); ob.location = loc; ob.scale = (size[0], size[1], 1)
    col.objects.link(ob); look_at(ob, target)
    m = bpy.data.materials.new(name + "_mat"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = lin(color); e.inputs["Strength"].default_value = strength
    L(nt, e.outputs[0], o.inputs[0]); me.materials.append(m)
    ob.visible_camera = camera_visible; ob.visible_shadow = False
    return ob


def build_scene(name="Radthal_Piece", mode="hero", res=1080, samples=96, yaw=-38.0, tilt=0.0, cycles_device='CPU', seed=7):
    """mode : 'hero' (sol réfléchissant, brume, étincelles) ou 'sprite' (fond transparent, pièce seule)."""
    M = build_materials()
    sc = bpy.data.scenes.new(name)
    col = bpy.data.collections.new("RD_Scene"); sc.collection.children.link(col)
    face_col = bpy.data.collections.new("RD_Face")                       # non liée à la scène : sert de modèle
    # corps
    body = bpy.data.objects.new("RD_Corps", make_body(M)); col.objects.link(body)
    # face : R + décor instancié
    rob = bpy.data.objects.new("RD_R", r_mesh(M)); rob.location = (0, 0, Z_FACE); face_col.objects.link(rob)
    det = bpy.data.objects.new("RD_Decor", bpy.data.meshes.new("RD_Decor"))
    mod = det.modifiers.new("Decor", 'NODES'); mod.node_group = build_face_group(M); face_col.objects.link(det)
    pivot = bpy.data.objects.new("RD_Pivot", None); pivot.empty_display_type = 'PLAIN_AXES'; col.objects.link(pivot)
    pivot.location = (0, 0, R_OUT + 0.06); pivot.rotation_euler = (math.pi / 2 + math.radians(tilt), 0, math.radians(yaw))
    body.parent = pivot
    for nm, ry in (("RD_Face_Avant", 0.0), ("RD_Face_Arriere", math.pi)):
        inst = bpy.data.objects.new(nm, None); inst.instance_type = 'COLLECTION'; inst.instance_collection = face_col
        inst.rotation_euler = (0, ry, 0); inst.parent = pivot; col.objects.link(inst)
    centre = Vector((0, 0, R_OUT + 0.06))

    # caméra
    cam_d = bpy.data.cameras.new("RD_Camera"); cam_d.lens = 70 if mode == "hero" else 100
    cam_d.sensor_width = 36
    cam = bpy.data.objects.new("RD_Camera", cam_d); col.objects.link(cam); sc.camera = cam
    if mode == "hero":
        cam.location = (-0.9, -8.6, 1.8); look_at(cam, (0.0, 0, 1.2))
        cam_d.dof.use_dof = True; cam_d.dof.focus_object = pivot; cam_d.dof.aperture_fstop = 3.2
    else:
        cam.location = (0.0, -7.7, R_OUT + 0.06 + 0.8); look_at(cam, tuple(centre))
    # lumières
    tgt = tuple(centre)
    add_light(col, "RD_Key", 'AREA', (-3.8, -6.2, 4.4), tgt, 1500 if mode == "hero" else 900, (1.0, 0.96, 0.90), size=4.0, size_y=3.0)
    add_light(col, "RD_Remplissage_Face", 'AREA', (0.6, -7.6, 2.2), tgt, 260, (0.82, 0.90, 1.0), size=3.0, size_y=3.0)
    add_light(col, "RD_Rim_Turquoise", 'AREA', (4.2, 2.8, 2.6), tgt, 1600, lin("#2dd4bf")[:3], size=0.9, size_y=3.6)
    add_light(col, "RD_Kicker_Bleu", 'AREA', (4.8, -3.6, 0.9), tgt, 520, lin("#3d6dff")[:3], size=2.0, size_y=2.0)
    add_light(col, "RD_Contre_Haut", 'AREA', (0.0, 3.0, 5.2), tgt, 450, (0.85, 0.92, 1.0), size=2.5, size_y=2.5)
    # cartes à reflets (invisibles pour la caméra, visibles dans le métal)
    emissive_card(col, "RD_Carte_Droite", (5.6, -3.2, 2.2), tgt, (0.30, 3.2), "#ffffff", 4.0)
    emissive_card(col, "RD_Carte_Haut", (-1.4, -3.2, 6.0), tgt, (3.2, 0.5), "#fff4e5", 4.0)
    emissive_card(col, "RD_Carte_Gauche", (-5.6, -1.0, 1.6), tgt, (0.25, 3.0), "#cfe4ff", 4.0)

    if mode == "sprite":
        # pièce qui tourne : les grandes lampes de face éclairent sans se refléter, et la turquoise est adoucie
        for o in col.objects:
            if o.name.startswith(("RD_Remplissage_Face", "RD_Key", "RD_Kicker_Bleu")):
                o.visible_glossy = False
            elif o.name.startswith("RD_Rim_Turquoise"):
                o.data.energy *= 0.3

    wd = bpy.data.worlds.new("RD_Monde"); wd.use_nodes = True
    bgn = [n for n in wd.node_tree.nodes if n.type == 'BACKGROUND'][0]
    bgn.inputs["Color"].default_value = lin("#070c18"); bgn.inputs["Strength"].default_value = 0.35
    sc.world = wd

    if mode == "hero":
        # sol laqué
        fl = bpy.data.meshes.new("RD_Sol")
        bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=40); bm.to_mesh(fl); bm.free()
        fo = bpy.data.objects.new("RD_Sol", fl); col.objects.link(fo); fl.materials.append(M["sol"])
        # la lampe turquoise n'éclaire pas le sol : son reflet y faisait une tache blanche en image large
        sans_sol = bpy.data.collections.new("RD_SansSol"); sans_sol.objects.link(fo)
        rim = [x for x in col.objects if x.name.startswith("RD_Rim_Turquoise")][0]
        rim.light_linking.receiver_collection = sans_sol
        sans_sol.collection_objects[0].light_linking.link_state = 'EXCLUDE'
        # halo turquoise derrière la pièce : disque à dégradé radial (maximum au centre, nul au bord)
        cc = bpy.data.meshes.new("RD_Halo")
        bm = bmesh.new(); bmesh.ops.create_circle(bm, cap_ends=True, cap_tris=False, segments=96, radius=3.3); bm.to_mesh(cc); bm.free()
        ho = bpy.data.objects.new("RD_Halo", cc); ho.location = (0.4, 2.6, centre.z + 0.2); ho.rotation_euler = (math.pi / 2, 0, 0)
        col.objects.link(ho); ho.visible_shadow = False
        hm = bpy.data.materials.new("RD_Halo_mat"); hm.use_nodes = True; hn = hm.node_tree; hn.nodes.clear()
        o = hn.nodes.new("ShaderNodeOutputMaterial"); e = hn.nodes.new("ShaderNodeEmission")
        tcn = hn.nodes.new("ShaderNodeTexCoord"); gq = hn.nodes.new("ShaderNodeTexGradient"); gq.gradient_type = 'QUADRATIC_SPHERE'
        mp = hn.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.6, 0.6, 0.6)
        pw = hn.nodes.new("ShaderNodeMath"); pw.operation = 'POWER'; pw.inputs[1].default_value = 2.2
        mq = hn.nodes.new("ShaderNodeMath"); mq.operation = 'MULTIPLY'; mq.inputs[1].default_value = 3.2
        cr = hn.nodes.new("ShaderNodeMix"); cr.data_type = 'RGBA'
        cr.inputs["A"].default_value = lin("#1d4ed8"); cr.inputs["B"].default_value = lin("#2dd4bf")
        L(hn, tcn.outputs["Object"], mp.inputs["Vector"]); L(hn, mp.outputs[0], gq.inputs["Vector"])
        L(hn, gq.outputs["Fac"], pw.inputs[0]); L(hn, pw.outputs[0], mq.inputs[0]); L(hn, mq.outputs[0], e.inputs["Strength"])
        L(hn, gq.outputs["Fac"], cr.inputs["Factor"]); L(hn, cr.outputs["Result"], e.inputs["Color"])
        L(hn, e.outputs[0], o.inputs[0]); cc.materials.append(hm)
        # brume + faisceau
        hz = bpy.data.meshes.new("RD_Brume")
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2.0); bm.to_mesh(hz); bm.free()
        hzo = bpy.data.objects.new("RD_Brume", hz); hzo.location = (0.4, 2.0, 3.2); hzo.scale = (7.0, 8.5, 4.6)
        col.objects.link(hzo); hzo.visible_shadow = False
        vm = bpy.data.materials.new("RD_Brume_mat"); vm.use_nodes = True; vn = vm.node_tree; vn.nodes.clear()
        o = vn.nodes.new("ShaderNodeOutputMaterial"); pv = vn.nodes.new("ShaderNodeVolumeScatter")
        tc = vn.nodes.new("ShaderNodeTexCoord"); gr = vn.nodes.new("ShaderNodeTexGradient"); gr.gradient_type = 'SPHERICAL'
        mu = vn.nodes.new("ShaderNodeMath"); mu.operation = 'POWER'; mu.inputs[1].default_value = 1.6
        mu2 = vn.nodes.new("ShaderNodeMath"); mu2.operation = 'MULTIPLY'; mu2.inputs[1].default_value = 0.045
        L(vn, tc.outputs["Object"], gr.inputs["Vector"]); L(vn, gr.outputs["Fac"], mu.inputs[0]); L(vn, mu.outputs[0], mu2.inputs[0])
        L(vn, mu2.outputs[0], pv.inputs["Density"])
        pv.inputs["Color"].default_value = lin("#9fc0ff"); pv.inputs["Anisotropy"].default_value = 0.55
        L(vn, pv.outputs[0], o.inputs["Volume"]); hz.materials.append(vm)
        add_light(col, "RD_Faisceau", 'SPOT', (2.6, 4.6, 8.0), (-0.2, -0.2, 1.1), 16000, (0.80, 0.92, 1.0), size=0.2, spot=math.radians(20), blend=0.55)
        # poussière lumineuse (instanciation)
        du = bpy.data.objects.new("RD_Poussiere", bpy.data.meshes.new("RD_Poussiere"))
        dm = du.modifiers.new("Poussiere", 'NODES'); dm.node_group = build_dust_group(M, 120, seed); col.objects.link(du)
        du.visible_shadow = False
        du2 = bpy.data.objects.new("RD_Bokeh", bpy.data.meshes.new("RD_Bokeh"))
        dm2 = du2.modifiers.new("Bokeh", 'NODES'); dm2.node_group = build_dust_group(M, 9, seed + 40, box=((1.7, -6.0, 0.5), (3.4, -3.4, 3.4)), size=(0.02, 0.05), strength=1.1, name="RD_Bokeh")
        col.objects.link(du2); du2.visible_shadow = False

    # rendu
    r = sc.render
    r.engine = 'CYCLES'; r.resolution_x = r.resolution_y = res; r.resolution_percentage = 100
    c = sc.cycles
    c.samples = samples; c.use_denoising = True; c.device = cycles_device
    c.max_bounces = 10; c.glossy_bounces = 8; c.transmission_bounces = 4; c.volume_bounces = 2; c.caustics_reflective = False
    c.sample_clamp_indirect = 6.0
    c.volume_step_rate = 1.5
    c.use_adaptive_sampling = True
    r.film_transparent = (mode == "sprite")
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Punchy' if mode == "hero" else 'None'
    sc.view_settings.exposure = 0.0
    r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA' if mode == "sprite" else 'RGB'
    r.image_settings.color_depth = '8'
    return sc


def compose(sc, mode="hero"):
    """Bloom + étalonnage + dispersion + vignette. Bloc protégé : si l'API du compositeur change, le rendu reste possible."""
    nt = bpy.data.node_groups.new("RD_Compo_" + sc.name, "CompositorNodeTree")
    nt.interface.new_socket("Image", in_out='OUTPUT', socket_type='NodeSocketColor')
    N_ = lambda t: nt.nodes.new(t)
    rl = N_("CompositorNodeRLayers"); rl.scene = sc
    out = N_("NodeGroupOutput")
    cur = rl.outputs["Image"]
    if mode == "hero":
        gl = N_("CompositorNodeGlare")
        gl.inputs["Type"].default_value = 'Bloom'; gl.inputs["Quality"].default_value = 'High'
        gl.inputs["Threshold"].default_value = 1.1; gl.inputs["Strength"].default_value = 0.55; gl.inputs["Size"].default_value = 0.55
        L(nt, cur, gl.inputs["Image"]); cur = gl.outputs["Image"]
        st = N_("CompositorNodeGlare")
        st.inputs["Type"].default_value = 'Streaks'; st.inputs["Quality"].default_value = 'Medium'
        st.inputs["Threshold"].default_value = 3.0; st.inputs["Strength"].default_value = 0.25
        st.inputs["Streaks"].default_value = 4; st.inputs["Fade"].default_value = 0.9
        L(nt, cur, st.inputs["Image"]); cur = st.outputs["Image"]
    cb = N_("CompositorNodeColorBalance"); cb.inputs["Type"].default_value = 'Lift/Gamma/Gain'
    cbl = [s for s in cb.inputs if s.name == "Lift" and s.type == 'RGBA'][0]
    cbg = [s for s in cb.inputs if s.name == "Gamma" and s.type == 'RGBA'][0]
    cbn = [s for s in cb.inputs if s.name == "Gain" and s.type == 'RGBA'][0]
    cbl.default_value = (0.97, 1.0, 1.04, 1.0)       # ombres froides, légèrement turquoise/bleues
    cbg.default_value = (1.0, 1.0, 1.0, 1.0)
    cbn.default_value = (1.04, 1.01, 0.97, 1.0)      # hautes lumières un peu chaudes
    L(nt, cur, cb.inputs["Image"]); cur = cb.outputs["Image"]
    if mode == "hero":
        ld = N_("CompositorNodeLensdist"); ld.inputs["Dispersion"].default_value = 0.018; ld.inputs["Distortion"].default_value = 0.0
        L(nt, cur, ld.inputs["Image"]); cur = ld.outputs["Image"]
        # vignette douce
        el = N_("CompositorNodeEllipseMask"); el.inputs["Size"].default_value = (0.78, 0.84); el.inputs["Position"].default_value = (0.5, 0.52)
        bl = N_("CompositorNodeBlur"); bl.inputs["Size"].default_value = (0.0, 0.0)
        L(nt, el.outputs["Mask"], bl.inputs["Image"]) if "Image" in bl.inputs else None
        bl.inputs["Size"].default_value = (140.0, 140.0)
        mx = N_("ShaderNodeMix"); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
        mx.inputs["Factor"].default_value = 1.0
        dark = N_("ShaderNodeMix"); dark.data_type = 'RGBA'; dark.blend_type = 'MIX'
        dark.inputs["A"].default_value = (0.35, 0.40, 0.50, 1.0); dark.inputs["B"].default_value = (1, 1, 1, 1)
        L(nt, bl.outputs["Image"], dark.inputs["Factor"])
        L(nt, cur, mx.inputs["A"]); L(nt, dark.outputs["Result"], mx.inputs["B"]); cur = mx.outputs["Result"]
    L(nt, cur, out.inputs[0])
    sc.compositing_node_group = nt
    return nt


# ---------------------------------------------------------------- contrôle : vue de face à plat, couleurs unies, à comparer au logo
def flat_variant(sc, res=1024, zoom=1.0):
    pivot = sc.objects["RD_Pivot"]; pivot.rotation_euler = (0, 0, 0); pivot.location = (0, 0, 0)
    cam = sc.camera
    cam.data.type = 'ORTHO'; cam.data.ortho_scale = 2.56 * zoom; cam.data.dof.use_dof = False
    cam.location = (0, 0, 6); cam.rotation_euler = (0, 0, 0)
    for o in list(sc.objects):
        if o.type == 'LIGHT':
            bpy.data.objects.remove(o)
    done = set()
    for o in sc.objects:
        pass
    mats = set()
    for ob in list(sc.collection.all_objects) + list(bpy.data.collections["RD_Face"].objects):
        for sl in ob.material_slots:
            if sl.material:
                mats.add(sl.material)
    for g in bpy.data.node_groups:
        for n in g.nodes:
            if n.type == 'SET_MATERIAL':
                m = n.inputs["Material"].default_value
                if m:
                    mats.add(m)
    for m in mats:
        b = [n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED']
        if not b:
            continue
        col = tuple(b[0].inputs["Base Color"].default_value)
        # la couleur de base est parfois pilotée par un mélange : on prend la valeur A du mélange s'il existe
        for n in m.node_tree.nodes:
            if n.type == 'MIX' and n.data_type == 'RGBA':
                col = tuple(n.inputs["A"].default_value); break
        nt = m.node_tree; nt.nodes.clear()
        o = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = col; e.inputs["Strength"].default_value = 1.0
        L(nt, e.outputs[0], o.inputs[0])
    sc.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.0
    sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = res
    sc.cycles.samples = 12; sc.cycles.use_denoising = False
    sc.render.filter_size = 0.8
