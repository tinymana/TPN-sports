"""Turns Mick Calder into a light, jointed web model: one mesh per joint and material. The Blender arms have no joints, so this gives them shoulders, elbows and wrists.
His corrected V2 eyelids keep all ten of their blink shapes. The page drives them with the same formula as the Blender file, because a GLB doesn't carry Blender's drivers.
   python -I tools/export_mick.py Mick_Calder_v2.blend work_dir"""
import bpy, bmesh, sys, os, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blend_common import select, flatten
from mathutils import Matrix, Vector
src, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(src), use_scripts=False); flatten(); S = bpy.context.scene; D = bpy.data.objects
num = lambda n: int(n.rsplit('.', 1)[1]) if '.' in n else 0
base = lambda n: n.split('.')[0].strip()
ctl = D['Mick | CONTROLS']
for k in ('Talk', 'Turn', 'Nod', 'Blink'): ctl[k] = 0.                     # a neutral face to start from
ctl.update_tag(); bpy.context.view_layer.update()
root, head, jaw, lidl, lidr = ctl, D['Mick | Head'], D['Mick | Jaw'], D['Mick | Eyelid'], D['Mick | Eyelid.001']
for o in list(D):
    if o.animation_data:
        m = o.matrix_world.copy(); o.animation_data_clear(); o.matrix_world = m
head.rotation_euler = (0, 0, 0); jaw.rotation_euler = (.047, 0, 0)         # drivers don't run here, so their resting values are set by hand
jaw.location.y = 0.
bpy.context.view_layer.update(); J = {}
# ---- the eyelids: every blink shape, with the rounded edge already on it
lids = []
for n in ('Lid', 'Lid.001'):
    o = D[n]; K = o.data.shape_keys
    if K.animation_data: K.animation_data_clear()
    shapes = []
    for k in [None, *K.key_blocks[1:]]:
        for x in K.key_blocks[1:]: x.value = 1. if x == k else 0.
        K.update_tag(); o.data.update_tag(); bpy.context.view_layer.update(); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = bpy.data.meshes.new_from_object(e); shapes.append(m)
    count = {len(m.vertices) for m in shapes}; print(n, 'vertices in each shape', count)
    if len(count) > 1: raise SystemExit('the blink shapes no longer match each other')
    new = D.new(n + ' web', shapes[0]); S.collection.objects.link(new); new.parent = o.parent; new.matrix_parent_inverse = o.matrix_parent_inverse.copy(); new.matrix_basis = o.matrix_basis.copy(); new.shape_key_add(name='Open', from_mix=False)
    for i, m in enumerate(shapes[1:], 1):
        kb = new.shape_key_add(name=f'Blink {i:02d}', from_mix=False); co = [0.] * (3 * len(m.vertices)); m.vertices.foreach_get('co', co); kb.data.foreach_set('co', co)
    bpy.data.objects.remove(o); lids.append(new)
def joint(n, parent, at, rot=None):
    e = D.new('J_' + n, None); S.collection.objects.link(e); e.parent = parent; e.matrix_world = Matrix.Translation(at) @ (rot.to_matrix().to_4x4() if rot else Matrix()); J[n] = e; bpy.context.view_layer.update(); return e
body = joint('Body', root, Vector((0, .05, .55)))
for s, k in (('L', -1), ('R', 1)):
    a = joint('Shoulder_' + s, body, Vector((k * .50, .0, 1.40))); b = joint('Elbow_' + s, a, Vector((k * .74, -.40, 1.20))); joint('Wrist_' + s, b, Vector((k * .55, -.80, 1.14)))
for s, n in (('L', 'Eye'), ('R', 'Eye.001')): joint('Pupil_' + s, head, D[n].matrix_world.translation, D[n].matrix_world.to_euler()); joint('Ball_' + s, head, D[n].matrix_world.translation, D[n].matrix_world.to_euler())
C = [o for o in bpy.data.collections['Mick Calder'].all_objects if not o.hide_render]; geo = [o for o in C if o.type in ('MESH', 'CURVE')]
kinds = {o.name: 'nap' if '| nap' in o.name else 'whisker' if 'whiskers' in o.name else 'hair' if o.parent == head and base(o.name) in ('Trim', 'Felt') and o.data.materials[0].name in ('Charcoal', 'Pewter', 'Silver') else 'body' for o in geo}; par = {o.name: o.parent for o in geo}
for o in geo:
    if o.data.users > 1: o.data = o.data.copy()
    if o.type == 'CURVE' and o.parent == head: o.data.bevel_resolution = min(1, o.data.bevel_resolution); o.data.resolution_u = min(6, o.data.resolution_u)
select(geo); bpy.ops.object.convert(target='MESH'); geo = list(bpy.context.selected_objects)
def mid(o): v = [o.matrix_world @ x.co for x in o.data.vertices]; return sum(v, Vector()) / len(v)
M = {o.name: mid(o) for o in geo}
for s, n in (('L', 'Felt.023'), ('R', 'Felt.065')): joint('Brow_' + s, head, M[n])
def home(o):
    b, n, p = base(o.name), num(o.name), par[o.name]
    if '| nap' in o.name: return home(p)
    side = 'L' if M[o.name].x < 0 else 'R'
    if p == jaw: return jaw
    if p == head:
        m = o.data.materials[0].name
        if m in ('Pupil', 'Coffee', 'Catchlight'): return J['Pupil_' + side]
        if b == 'Eye': return J['Ball_' + side]
        if b == 'Felt' and (23 <= n <= 36 or 65 <= n <= 78): return J['Brow_' + side]
        return head
    if b == 'Palm' or (b == 'Felt' and (5 <= n <= 8 or 12 <= n <= 15)): return J['Wrist_' + side]
    if b == 'Felt' and n in (2, 9): return J['Shoulder_' + side]
    if b == 'Felt' and n in (3, 4, 10, 11): return J['Elbow_' + side]
    return body
to = {o.name: home(o) for o in geo}; groups = {}
KEEP = {'Face': .36, 'Beard': .5, 'Hair': .36, 'Temple': .36, 'Palm': .4, 'Felt': .4}                # share of the loose fuzz the web model keeps
for o in geo:
    if kinds[o.name] != 'nap': continue
    k = KEEP.get(base(o.name).split(' |')[0], .6); me = o.data; bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    per = 4 if len(bm.verts) % 4 == 0 else 3; drop = [v for i, v in enumerate(bm.verts) if random.Random(i // per).random() > k]; bmesh.ops.delete(bm, geom=drop, context='VERTS'); bm.to_mesh(me); bm.free()
for o in geo:
    p = to[o.name]; mw = o.matrix_world.copy(); o.data.transform(p.matrix_world.inverted() @ mw); o.parent = p; o.matrix_parent_inverse = Matrix(); o.matrix_basis = Matrix()
    if kinds[o.name] in ('nap', 'hair', 'whisker'): o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons))
    groups.setdefault((p.name, o.data.materials[0].name, kinds[o.name]), []).append(o)
final, NM = [], {root.name: 'Root', head.name: 'Head', jaw.name: 'Jaw', lidl.name: 'Lid_L', lidr.name: 'Lid_R'}
for (p, m, kind), obs in groups.items():
    for o in obs:
        for u in list(o.data.uv_layers): o.data.uv_layers.remove(u)
    select(obs)
    if len(obs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = o.data.name = f"{kind}~{m.replace(' ', '_')}~{NM.get(p, p[2:])}"; final.append(o)
for o, s in zip(lids, 'LR'): o.name = o.data.name = f'lid~Honey_fleece~Lid_{s}'; final.append(o); o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons))
for o, n in NM.items(): D[o].name = 'J_' + n
hm = head.matrix_world.copy(); head.parent = body; head.matrix_parent_inverse = Matrix(); head.matrix_world = hm; bpy.context.view_layer.update()
select([root, head, jaw, lidl, lidr, *J.values(), *final])
bpy.ops.export_scene.gltf(filepath=os.path.join(out, 'mick_raw.glb'), export_format='GLB', use_selection=True, export_animations=False, export_yup=True, export_texcoords=False, export_materials='EXPORT', export_image_format='NONE', export_morph=True, export_morph_normal=True, export_apply=False)
print('parts', len(final), 'faces', sum(len(o.data.polygons) for o in final), flush=True)
for o in sorted(final, key=lambda o: -len(o.data.polygons))[:60]: print('  ', o.name, len(o.data.polygons))
