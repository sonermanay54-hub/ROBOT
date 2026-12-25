"""Yapay sahne üretici (Blender + Microsoft Rocketbox, MIT). Kareler ölçüm içindir, gerçek insan yoktur."""
import bpy, sys, os, math, json, random, time, glob
from mathutils import Vector, Matrix
R=os.environ.get('ROCKETBOX','Microsoft-Rocketbox/Assets/')
YETISKIN=['Male_Adult_01','Male_Adult_03','Male_Adult_05','Male_Adult_08','Male_Adult_11','Male_Adult_14','Female_Adult_01','Female_Adult_04','Female_Adult_07','Female_Adult_10','Female_Adult_13']
COCUK=['Male_Child_01','Male_Child_02','Female_Child_01','Female_Child_02']
W,H,HFOV=960,540,math.radians(70)
KAM=Vector((4.0,-0.3,2.2)); EGIM=math.radians(27)
D=bpy.data
class Kisi: pass
def mat(ad,renk,r=.7,doku=None,metal=0):
    m=D.materials.new(ad); m.use_nodes=True; n=m.node_tree; b=n.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*renk,1); b.inputs['Roughness'].default_value=r; b.inputs['Metallic'].default_value=metal
    if doku:
        t=n.nodes.new('ShaderNodeTexChecker' if doku=='kare' else 'ShaderNodeTexNoise'); c=n.nodes.new('ShaderNodeTexCoord')
        n.links.new(c.outputs['Object'],t.inputs['Vector'])
        t.inputs['Scale'].default_value=2 if doku=='kare' else 6
        if doku=='kare':
            t.inputs['Color1'].default_value=(*renk,1); t.inputs['Color2'].default_value=(*[v*.8 for v in renk],1); n.links.new(t.outputs['Color'],b.inputs['Base Color'])
        else:
            x=n.nodes.new('ShaderNodeMixRGB'); x.inputs[1].default_value=(*renk,1); x.inputs[2].default_value=(*[v*.7 for v in renk],1)
            n.links.new(t.outputs[0],x.inputs[0]); n.links.new(x.outputs[0],b.inputs['Base Color'])
    return m
def kutu(ad,merkez,boy,m):
    bpy.ops.mesh.primitive_cube_add(size=1,location=merkez); o=bpy.context.object; o.name=ad; o.scale=boy; o.data.materials.append(m); return o
def kamera(h,e,x=4.0):
    global KAM,EGIM
    KAM=Vector((x,-0.3,h)); EGIM=math.radians(e)
def kur(ayna=False,siper=False,karanlik=1.0,seed=0,orn=12):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene; s.render.engine='CYCLES'; s.cycles.device='CPU'; s.cycles.samples=orn; s.cycles.use_denoising=True; s.cycles.denoising_quality='FAST'; s.cycles.denoising_prefilter='NONE'; s.cycles.denoising_input_passes='RGB_ALBEDO_NORMAL'; s.cycles.max_bounces=3
    s.render.threads_mode='FIXED'; s.render.threads=int(os.environ.get('IP','1')); s.render.resolution_x,s.render.resolution_y=W,H
    s.render.use_persistent_data=True; s.render.image_settings.file_format='PNG'; s.view_settings.view_transform='Standard'
    rn=random.Random(seed)
    zr=rn.choice([(.45,.33,.22),(.5,.5,.5),(.3,.32,.36),(.6,.56,.48)])
    kutu('zemin',(4,3.5,-.05),(12,10,.1),mat('z',zr,.5,rn.choice(['kare','gurultu'])))
    dv=rn.choice([(.75,.74,.7),(.55,.62,.68),(.8,.72,.6)])
    kutu('arka',(4,8,1.5),(12,.1,3),mat('d',dv,.8,'gurultu')); kutu('sol',(-1.6,3.5,1.5),(.1,10,3),mat('d2',dv,.8)); kutu('sag',(9.6,3.5,1.5),(.1,10,3),mat('d3',dv,.8))
    kutu('dolap',(8.6,7.3,.9),(1.4,.6,1.8),mat('k',(.25,.14,.08))); kutu('pano',(1.5,7.8,1.5),(2,.08,1.2),mat('p',(.7,.15,.1),.6,'kare')); kutu('masa',(-.6,5.5,.4),(1,1.6,.8),mat('m',(.7,.7,.72)))
    if siper: kutu('tezgah',(4,3.2,.5),(3.2,.5,1.0),mat('t',(.35,.4,.45),.5))
    if ayna: kutu('ayna',(4,7.9,1.3),(4,.05,2.4),mat('a',(.95,.95,.95),.02,None,1))
    for x,y in ((1.5,2),(6.5,2),(4,5.5)):
        l=D.lights.new('l','AREA'); l.energy=62*karanlik; l.size=1.2; o=D.objects.new('l',l); o.location=(x,y,2.95); s.collection.objects.link(o)
    w=D.worlds.new('w'); s.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.8,.85,1,1); w.node_tree.nodes['Background'].inputs[1].default_value=.25*karanlik
    c=D.cameras.new('c'); c.sensor_fit='HORIZONTAL'; c.angle=HFOV; o=D.objects.new('c',c); o.location=KAM; o.rotation_euler=(math.pi/2-EGIM,0,0); s.collection.objects.link(o); s.camera=o
    return s
def yukle(ad):
    """Avatarı yükler, yürüyüş hareketini bağlar."""
    kok=glob.glob(R+'Avatars/*/'+ad)[0]; once=set(D.objects); om=set(D.materials)
    bpy.ops.wm.fbx_import(filepath=f'{kok}/Export/{ad}.fbx'); yeni=set(D.objects)-once
    for m in set(D.materials)-om:
        for n in m.node_tree.nodes:
            if n.type=='TEX_IMAGE':
                f=os.path.join(kok,'Textures',os.path.basename(n.image.filepath.replace('\\','/')))
                if os.path.exists(f): n.image.filepath=f; n.image.reload()
                else: 
                    for l in list(n.outputs[0].links)+list(n.outputs[1].links): m.node_tree.links.remove(l)
        b=[n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED']
        for x in b:
            for a in ('Metallic','Emission Strength'): x.inputs[a].default_value=0
            x.inputs['Roughness'].default_value=.8
    k=Kisi(); k.ad=ad; k.arm=[o for o in yeni if o.type=='ARMATURE'][0]; k.mesh=[o for o in yeni if o.type=='MESH'][0]
    oa=set(D.actions); o2=set(D.objects); bpy.ops.wm.fbx_import(filepath=R+'Animations/all_animations_max_motextr_xy/%s_walk_neutral.max.fbx'%('f' if ad[0]=='F' else 'm'))
    y=[o for o in set(D.objects)-o2 if o.type=='ARMATURE'][0]; k.act=y.animation_data.action; slot=y.animation_data.action_slot
    for b in k.arm.data.bones:
        if b.name.startswith('Bip02'): b.name='Bip01'+b.name[5:]
    if 'Child' in ad:        # yetişkin hareketindeki kemik boyları çocuğu uzatmasın
        for ka in k.act.layers[0].strips[0].channelbags:
            for f in list(ka.fcurves):
                if f.data_path.endswith('location') or f.data_path.endswith('scale'): ka.fcurves.remove(f)
    k.arm.animation_data_create(); k.arm.animation_data.action=k.act; k.arm.animation_data.action_slot=slot
    for o in set(D.objects)-o2: D.objects.remove(o)
    k.ust=D.objects.new('ust_'+ad,None); bpy.context.scene.collection.objects.link(k.ust); k.arm.parent=k.ust
    k.son=int(k.act.frame_range[1]); return k
def pozla(k,faz):
    """O fazdaki duruşu kalıp olarak döndürür: ağ, kalça altı merkez."""
    s=bpy.context.scene; k.ust.location=(0,0,0); k.ust.rotation_euler=(0,0,0); s.frame_set(1+int(faz*(k.son-1)))
    dg=bpy.context.evaluated_depsgraph_get(); e=k.mesh.evaluated_get(dg); me=D.meshes.new_from_object(e); me.transform(e.matrix_world)
    a=k.arm.evaluated_get(dg); p=a.matrix_world@a.pose.bones['Bip01 Pelvis'].head; z=min(v.co.z for v in me.vertices)
    me.transform(Matrix.Translation((-p.x,-p.y,-z))); return me
def koy(me,x,y,yon):
    o=D.objects.new('insan',me); o.matrix_world=Matrix.Translation((x,y,0))@Matrix.Rotation(yon,4,'Z'); bpy.context.scene.collection.objects.link(o); return o
def gorunurluk(o,adim=23):
    """Köşelerin ne kadarı görünüyor: (tüm gövde, ayaklar). Kamera ışını ile."""
    from bpy_extras.object_utils import world_to_camera_view as wc
    s=bpy.context.scene; dg=bpy.context.evaluated_depsgraph_get(); t=g=ta=ga=0; ys=[];xs=[]
    for i in range(0,len(o.data.vertices),adim):
        v=o.matrix_world@o.data.vertices[i].co; c=wc(s,s.camera,v); ic=0<c.x<1 and 0<c.y<1 and c.z>0; d=v-KAM
        ok=False
        if ic:
            hit,l,_,_,ho,_=s.ray_cast(dg,KAM,d.normalized(),distance=d.length+.05); ok=hit and (ho.name==o.name or (l-v).length<.05)
        xs.append(c.x*W); ys.append((1-c.y)*H)
        t+=1; g+=ok
        if v.z<.12: ta+=1; ga+=ok
    return g/t, ga/max(1,ta), [min(xs),min(ys),max(xs),max(ys)]
def izdusum(x,y,z=0):
    from bpy_extras.object_utils import world_to_camera_view as wc
    s=bpy.context.scene; c=wc(s,s.camera,Vector((x,y,z))); return c.x*W,(1-c.y)*H
def ciz(yol): bpy.context.scene.render.filepath=yol; bpy.ops.render.render(write_still=True)
