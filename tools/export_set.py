"""Turns the TPN Sports studio into a web set with its Cycles light baked in. Both wall screens become live displays, the trophy globe and the match ball come along as props, and the page draws everything that changes.
   pip install bpy    then:   python -I tools/export_set.py TPN_Global_Sports_v2.blend TPN_Match_Analysis_v2.blend work_dir [texture size] [samples]"""
import bpy, sys, os, time, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blend_common import select
src, ball, out = sys.argv[1:4]; SIZE = int(sys.argv[4]) if len(sys.argv) > 4 else 3072; SPP = int(sys.argv[5]) if len(sys.argv) > 5 else 48
os.makedirs(out, exist_ok=True); bpy.ops.wm.open_mainfile(filepath=os.path.abspath(src), use_scripts=False); S = bpy.context.scene; D = bpy.data; GLOW = {'Ice', 'Crimson'}
S.render.engine = 'CYCLES'; S.cycles.device = 'CPU'; S.cycles.use_denoising = True
mick = set(D.collections['Mick Calder'].all_objects); mat = lambda o: o.data.materials[0].name if o.data and getattr(o.data, 'materials', None) else ''
cam = D.objects.new('ENV', D.cameras.new('ENV')); S.collection.objects.link(cam); cam.location = (0, -2.6, 2.2); cam.rotation_euler = (math.pi / 2, 0, 0); cam.data.type = 'PANO'; cam.data.panorama_type = 'EQUIRECTANGULAR'
for o in mick: o.hide_render = True
S.camera = cam; S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = 512, 256, 100; S.cycles.samples = 128; S.render.image_settings.file_format = 'HDR'; S.render.filepath = os.path.join(out, 'env.hdr'); bpy.ops.render.render(write_still=True)
for o in mick: o.hide_render = '| nap' in o.name                            # he stays for the bake, so his soft shadow is on the desk
def merge(obs, name):
    for o in obs:
        if o.data.users > 1: o.data = o.data.copy()
    select(obs); bpy.ops.object.convert(target='MESH'); obs = list(bpy.context.selected_objects); select(obs); bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM'); select(obs); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True); select(obs)
    if len(obs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = o.data.name = name; return o
trophy = D.objects['Armillary trophy']; globe = set(trophy.children_recursive); live = set()   # what used to be printed on the wall screens is drawn live now
for w in ('Video wall', 'Video wall.001'):
    for o in D.objects[w].children_recursive:
        if o.name.startswith(('World', 'GLOBAL', 'FOOTBALL', 'TPN Sports', 'Felt')) or o.name == 'Panel.260' or (w == 'Video wall' and o.name.split('.')[-1] in [str(n) for n in range(242, 249)]): live.add(o)
for o in live: o.hide_render = True
parts = {}
for o in S.objects:
    if o.type not in ('MESH', 'CURVE', 'FONT') or o in mick or o in live: continue
    k = 'GLOBE' if o in globe else 'PLATE' if mat(o) == 'TPN Sports' else 'GLOW' if mat(o) in GLOW else 'SET'; parts.setdefault(k, []).append(o)
print({k: len(v) for k, v in parts.items()}, flush=True)
scr = []
for w, n in (('Video wall', 'SCREEN_L'), ('Video wall.001', 'SCREEN_R')):
    me = D.meshes.new(n); me.from_pydata([(-.958, -.2085, -.636), (.958, -.2085, -.636), (.958, -.2085, .636), (-.958, -.2085, .636)], [], [(0, 1, 2, 3)]); uv = me.uv_layers.new(name='UV')
    for l, c in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))): l.uv = c
    me.transform(D.objects[w].matrix_world); o = D.objects.new(n, me); S.collection.objects.link(o); m = D.materials.new(n); me.materials.append(m); scr.append(o); o.hide_render = True
P = {}
for k, v in parts.items(): P[k] = merge(v, k)
for k in ('SET', 'GLOW', 'GLOBE'):
    for l in list(P[k].data.uv_layers): P[k].data.uv_layers.remove(l)
SET = P['SET']; uv = SET.data.uv_layers.new(name='LM'); SET.data.uv_layers.active = uv; uv.active_render = True
select([SET]); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.0008, area_weight=0., scale_to_bounds=False); bpy.ops.object.mode_set(mode='OBJECT'); print('unwrapped', len(SET.data.polygons), flush=True)
img = D.images.new('BAKE', SIZE, SIZE, float_buffer=True, alpha=False); img.colorspace_settings.name = 'Non-Color'; mine = []
for m in SET.data.materials:
    n = m.node_tree.nodes.new('ShaderNodeTexImage'); n.image = img; mine.append((m, n))
    for x in m.node_tree.nodes: x.select = False
    n.select = True; m.node_tree.nodes.active = n
S.cycles.samples = SPP; S.cycles.use_adaptive_sampling = False; S.cycles.max_bounces = 5; S.cycles.diffuse_bounces = 3; S.cycles.sample_clamp_indirect = 3; S.render.bake.margin = 8; S.render.bake.use_pass_direct = S.render.bake.use_pass_indirect = S.render.bake.use_pass_color = True
t = time.time(); select([SET]); bpy.ops.object.bake(type='DIFFUSE'); print('bake', round(time.time() - t), 's', flush=True)
a = np.empty(SIZE * SIZE * 4, np.float32); img.pixels.foreach_get(a); np.save(os.path.join(out, 'bake.npy'), a.reshape(SIZE, SIZE, 4)[::-1, :, :3].astype(np.float16))
for m, n in mine: m.node_tree.nodes.remove(n)
with D.libraries.load(os.path.abspath(ball)) as (a, b): b.objects = [n for n in a.objects if n == 'Match ball' or n.startswith('Leather') or n == 'Felt.176']
got = [o for o in b.objects if o]
for o in got: S.collection.objects.link(o)
bpy.context.view_layer.update(); P['BALL'] = merge([o for o in got if o.type == 'MESH'], 'BALL')
select([*P.values(), *scr]); bpy.ops.export_scene.gltf(filepath=os.path.join(out, 'set_raw.glb'), export_format='GLB', use_selection=True, export_animations=False, export_yup=True, export_normals=True, export_texcoords=True, export_materials='EXPORT', export_image_format='NONE'); print('done', flush=True)
