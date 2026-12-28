# Pièce Radthal : modèle 3D complet (corps, rebord strié, face, fils de titane, perles, six cibles, R).
# Fonctionne dans Blender 5.3 (connecteur) et dans le module bpy du bac à sable. Travaille dans une scène à part.
import bpy, bmesh, math, re, random
from mathutils import Vector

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
    M["fond"] = m
    # fils : titane brossé
    m = new_mat("RD_Titane", "#aab2bd", metal=1.0, rough=0.30, Anisotropic=0.5)
    nt, b = m.node_tree, bsdf_of(m)
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 500.0; n.inputs["Detail"].default_value = 3.0
    r = ramp(nt, 0.22, 0.42); nt.links.new(n.outputs["Fac"], r.inputs["Value"]); nt.links.new(r.outputs["Result"], b.inputs["Roughness"])
    M["titane"] = m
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


# ---------------------------------------------------------------- formes
def lathe(bm, profile, N, grooves=None, groove_period=24, groove_mat=2):
    """Révolution d'un profil (r, z, lisse, matière) autour de l'axe Z. grooves = (début, fin, profondeur) en indices de profil."""
    rings = []
    for idx, (r, z, *_rest) in enumerate(profile):
        zoff = lambda j: 0.0
        ring = []
        if r < 1e-9:
            ring = [bm.verts.new((0, 0, z))] * 1
        else:
            for j in range(N):
                a = 2 * math.pi * j / N
                zz = z
                if grooves and idx in grooves["pts"]:
                    k = grooves["pts"][idx]                       # facteur de profondeur de ce point (0 = plat)
                    zz = z - math.copysign(1.0, z) * grooves["depth"] * k * (1.0 if j % groove_period == 0 else 0.0)
                ring.append(bm.verts.new((r * math.cos(a), r * math.sin(a), zz)))
        rings.append(ring)
    faces = []
    for i in range(len(profile) - 1):
        smooth, mat = profile[i][2], profile[i][3]
        A, B = rings[i], rings[i + 1]
        for j in range(N):
            jn = (j + 1) % N
            try:
                if len(A) == 1:
                    f = bm.faces.new((A[0], B[j], B[jn]))
                elif len(B) == 1:
                    f = bm.faces.new((A[j], B[0], A[jn]))
                else:
                    f = bm.faces.new((A[j], B[j], B[jn], A[jn]))
            except ValueError:
                continue
            f.smooth = smooth
            f.material_index = mat
            if grooves and i in grooves["segs"] and (j % groove_period == 0 or jn % groove_period == 0):
                f.material_index = groove_mat
            faces.append(f)
    return faces


def make_body(M, N=2880):
    # demi-profil du haut, de l'axe vers l'extérieur ; (r, z, lisse, matière) ; matière 0 = bleu, 1 = fond sombre
    top = [(0.0, Z_FACE), (1.04, Z_FACE),
           (1.048, 0.082), (1.055, 0.095), (1.060, 0.0985),
           (1.075, Z_TOP), (1.085, Z_TOP), (1.215, Z_TOP), (1.225, Z_TOP),
           (1.232, Z_TOP), (1.238, 0.094), (1.240, 0.086), (1.240, 0.0)]
    mats = [1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    smooth = [False, True, True, True, True, False, False, False, False, True, True, True]
    attr = [(smooth[i], mats[i]) for i in range(len(top) - 1)]
    prof_top = [(r, z, *(attr[i] if i < len(attr) else (True, 0))) for i, (r, z) in enumerate(top)]
    # strates : indices 5..8 = bande striée
    grooves_top = {"pts": {5: 0.0, 6: 1.0, 7: 1.0, 8: 0.0}, "depth": 0.010, "segs": {5, 6, 7}}
    # bas : profil miroir, parcouru dans l'autre sens (la matière et le lissage suivent le segment, pas le point)
    nseg = len(top) - 1
    rev = list(reversed(top))
    prof_bot = [(r, -z, *(attr[nseg - 1 - p] if p < nseg else (True, 0))) for p, (r, z) in enumerate(rev)]
    grooves_bot = {"pts": {nseg - k: v for k, v in grooves_top["pts"].items()}, "depth": 0.010, "segs": {nseg - 1 - k for k in grooves_top["segs"]}}
    mesh = bpy.data.meshes.new("RD_Corps")
    bm = bmesh.new()
    lathe(bm, prof_top, N, grooves_top)
    lathe(bm, prof_bot, N, grooves_bot)
    bm.normal_update()
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh); bm.free()
    mesh.materials.append(M["bleu"]); mesh.materials.append(M["fond"]); mesh.materials.append(M["titane"])
    return mesh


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
    """Tout ce qui orne une face : 60 fils longs, 60 fils courts, 42 perles, 6 cibles (cible = disque sombre + anneau rouge + point rouge)."""
    nt = gn_group("RD_Face")
    out = nt.nodes.new("NodeGroupOutput")
    zf = Z_FACE
    # --- fil de titane (prisme à 8 faces, axe X, longueur 1)
    cyl = G(nt, "GeometryNodeMeshCylinder", {"Vertices": 8, "Radius": 0.0019, "Depth": 1.0})
    wire = setmat(nt, smooth(nt, transform(nt, cyl.outputs["Mesh"], rot=(0, math_pi / 2, 0))), M["titane"])
    longs = ring_instances(nt, 60, 0.605, zf + 0.0010, 0.0, wire, scale=(0.91, 1, 1))
    shorts = ring_instances(nt, 60, 0.720, zf + 0.0010, 3.0, wire, scale=(0.68, 1, 1))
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
    res = join(nt, [longs, shorts, pearls, targets])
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


# ---------------------------------------------------------------- le R en relief (mesh construit à la main, précis)
def r_mesh(M, height=0.024, bevel=0.0022):
    from mathutils import geometry
    cu = svg_curve(R_PATH)
    contours = []
    for spl in cu.splines:
        pts = spl.bezier_points
        out = []
        n = len(pts)
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            straight = ((a.handle_right - a.co).length < 1e-9 and (b.handle_left - b.co).length < 1e-9)
            if straight:
                out.append(a.co.copy())
            else:
                seg = geometry.interpolate_bezier(a.co, a.handle_right, b.handle_left, b.co, 18)
                out.extend(p.copy() for p in seg[:-1])
        contours.append(out)
    # le plus grand contour (aire) est l'extérieur
    def area(c):
        return 0.5 * sum(c[i].x * c[(i + 1) % len(c)].y - c[(i + 1) % len(c)].x * c[i].y for i in range(len(c)))
    contours.sort(key=lambda c: -abs(area(c)))
    outer = contours[0] if area(contours[0]) > 0 else list(reversed(contours[0]))
    holes = [c if area(c) < 0 else list(reversed(c)) for c in contours[1:]]
    polys = [outer] + holes
    tris = geometry.tessellate_polygon([[tuple(p) for p in poly] for poly in polys])
    flat = [p for poly in polys for p in poly]
    bm = bmesh.new()
    top = [bm.verts.new((p.x, p.y, height)) for p in flat]
    bot = [bm.verts.new((p.x, p.y, 0.0)) for p in flat]
    for (i, j, k) in tris:
        bm.faces.new((top[i], top[j], top[k]))
        bm.faces.new((bot[k], bot[j], bot[i]))
    off = 0
    for poly in polys:
        n = len(poly)
        for i in range(n):
            a, b = off + i, off + (i + 1) % n
            bm.faces.new((bot[a], bot[b], top[b], top[a]))
        off += n
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # biseau sur le contour supérieur
    edges = [e for e in bm.edges if len(e.link_faces) == 2 and all(abs(v.co.z - height) < 1e-7 for v in e.verts) and
             abs(e.link_faces[0].normal.z) != abs(e.link_faces[1].normal.z)]
    if edges and bevel > 0:
        bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=2, profile=0.6, affect='EDGES')
    for f in bm.faces:
        f.smooth = True
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0.0) > math.radians(38):
            e.smooth = False
    me = bpy.data.meshes.new("RD_R")
    bm.to_mesh(me); bm.free()
    me.materials.append(M["R"])
    bpy.data.curves.remove(cu)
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

    wd = bpy.data.worlds.new("RD_Monde"); wd.use_nodes = True
    bgn = [n for n in wd.node_tree.nodes if n.type == 'BACKGROUND'][0]
    bgn.inputs["Color"].default_value = lin("#070c18"); bgn.inputs["Strength"].default_value = 0.35
    sc.world = wd

    if mode == "hero":
        # sol laqué
        fl = bpy.data.meshes.new("RD_Sol")
        bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=40); bm.to_mesh(fl); bm.free()
        fo = bpy.data.objects.new("RD_Sol", fl); col.objects.link(fo); fl.materials.append(M["sol"])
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
