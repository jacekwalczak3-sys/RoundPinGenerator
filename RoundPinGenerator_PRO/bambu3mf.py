"""Original model-only Bambu 3MF writer. No printer or filament profile is embedded."""
import math
import os
import uuid
import zipfile
import tempfile
import xml.etree.ElementTree as ET

CORE = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
PROD = 'http://schemas.microsoft.com/3dmanufacturing/production/2015/06'
BAMBU = 'http://schemas.bambulab.com/package/2021'
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
MODEL_REL = 'http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel'
IDENTITY = '1 0 0 0 1 0 0 0 1 0 0 0'
MATRIX = '1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1'

def fmt(value):
    if not math.isfinite(value):
        raise ValueError('Non-finite mesh coordinate')
    return format(value, '.9g')

def xml(element):
    return ET.tostring(element, encoding='utf-8', xml_declaration=True)

def uid():
    return str(uuid.uuid4())

def cylinder_mesh(center, x, y, z, radius, start, end):
    """Closed outward-wound cylindrical mesh, coordinates already in mm."""
    n = max(64, min(512, math.ceil(math.pi / math.acos(1-min(.01/radius,.5)))))
    vertices = []
    for t in (start, end):
        for k in range(n):
            angle = 2*math.pi*k/n
            vertices.append(tuple(center[j]+z[j]*t+radius*(x[j]*math.cos(angle)+y[j]*math.sin(angle)) for j in range(3)))
    vertices += [tuple(center[j]+z[j]*t for j in range(3)) for t in (start,end)]
    triangles = []
    for k in range(n):
        l = (k+1)%n
        triangles.extend([(k,l,n+l),(k,n+l,n+k),(2*n,l,k),(2*n+1,n+k,n+l)])
    return vertices, triangles

def model():
    return ET.Element('model', {'xmlns':CORE,'xmlns:p':PROD,'xmlns:BambuStudio':BAMBU,
                                'unit':'millimeter','requiredextensions':'p',
                                'xml:lang':'en-US'})

def metadata(parent,key,value):
    ET.SubElement(parent,'metadata',key=key,value=str(value))

def mesh_object(resources, ident, name, vertices, triangles):
    if not vertices or not triangles:
        raise ValueError('Empty mesh: '+name)
    obj=ET.SubElement(resources,'object',{'id':str(ident),'type':'model','name':name,'p:UUID':uid()})
    mesh=ET.SubElement(obj,'mesh')
    vs=ET.SubElement(mesh,'vertices')
    ts=ET.SubElement(mesh,'triangles')
    for x,y,z in vertices:
        ET.SubElement(vs,'vertex',x=fmt(x),y=fmt(y),z=fmt(z))
    for a,b,c in triangles:
        if min(a,b,c)<0 or max(a,b,c)>=len(vertices) or len({a,b,c})!=3:
            raise ValueError('Invalid mesh triangle: '+name)
        ET.SubElement(ts,'triangle',v1=str(a),v2=str(b),v3=str(c))

def write_3mf(filename, objects):
    """objects = [(name, [(partname, vertices, triangles, density_or_None), ...])].
    Each body is a separate build item; modifiers only belong to its own body.
    Coordinates are in mm. Bodies are initially spaced apart along X.
    """
    if not objects:
        raise ValueError('No printable bodies')
    root=model()
    ET.SubElement(root,'metadata',name='BambuStudio:3mfVersion').text='1'
    # Compatibility marker used by Bambu's model reader. The actual authoring tool is below.
    ET.SubElement(root,'metadata',name='Application').text='BambuStudio-02.00.00.00'
    ET.SubElement(root,'metadata',name='Designer').text='Round Pin Generator PRO 2.0'
    resources=ET.SubElement(root,'resources')
    build=ET.SubElement(root,'build',{'p:UUID':uid()})
    cfg=ET.Element('config')
    plate=ET.SubElement(cfg,'plate')
    metadata(plate,'plater_id','1')
    metadata(plate,'plater_name','')
    metadata(plate,'locked','false')
    rels=ET.Element('Relationships',xmlns=REL)
    files={}
    cursor=5.0
    for index,(name,parts) in enumerate(objects,1):
        if not parts or parts[0][3] is not None or any(p[3] is None for p in parts[1:]):
            raise ValueError('Each object must have one printable body followed by modifiers')
        child=model()
        childres=ET.SubElement(child,'resources')
        ET.SubElement(child,'build')
        path='3D/Objects/object_%d.model'%index
        ET.SubElement(rels,'Relationship',Id='rel%d'%index,Type=MODEL_REL,Target='/'+path)
        top=ET.SubElement(resources,'object',{'id':str(index),'type':'model','name':name,'p:UUID':uid()})
        comps=ET.SubElement(top,'components')
        objcfg=ET.Element('object',id=str(index))
        cfg.insert(index-1,objcfg)
        metadata(objcfg,'name',name)
        metadata(objcfg,'extruder',1)
        metadata(objcfg,'face_count',sum(len(p[2]) for p in parts))
        for pid,(partname,verts,tris,density) in enumerate(parts,1):
            mesh_object(childres,pid,partname,verts,tris)
            ET.SubElement(comps,'component',{'objectid':str(pid),'p:path':'/'+path,'p:UUID':uid(),'transform':IDENTITY})
            part=ET.SubElement(objcfg,'part',id=str(pid),subtype='normal_part' if density is None else 'modifier_part')
            metadata(part,'name',partname)
            metadata(part,'matrix',MATRIX)
            metadata(part,'extruder',1 if density is None else 0)
            if density is not None:
                if not 20 <= density <= 100:
                    raise ValueError('Density outside 20–100%')
                metadata(part,'sparse_infill_density',str(density)+'%')
            ET.SubElement(part,'mesh_stat',face_count=str(len(tris)),edges_fixed='0',degenerate_facets='0',
                          facets_removed='0',facets_reversed='0',backwards_edges='0')
        files[path]=xml(child)
        # Position using printable mesh bounds, not the modifier's overlapping tool volume.
        verts=parts[0][1]
        lower=[min(v[j] for v in verts) for j in range(3)]
        upper=[max(v[j] for v in verts) for j in range(3)]
        delta=(cursor-lower[0],5-lower[1],-lower[2])
        cursor+=upper[0]-lower[0]+10
        ET.SubElement(build,'item',{'objectid':str(index),'p:UUID':uid(),
            'transform':'1 0 0 0 1 0 0 0 1 '+' '.join(map(fmt,delta)),'printable':'1'})
        instance=ET.SubElement(plate,'model_instance')
        metadata(instance,'object_id',index)
        metadata(instance,'instance_id',0)
        metadata(instance,'identify_id',index)
    package=ET.Element('Relationships',xmlns=REL)
    ET.SubElement(package,'Relationship',Id='rel0',Type=MODEL_REL,Target='/3D/3dmodel.model')
    types=ET.Element('Types',xmlns='http://schemas.openxmlformats.org/package/2006/content-types')
    for ext,typ in [('rels','application/vnd.openxmlformats-package.relationships+xml'),
                    ('model','application/vnd.ms-package.3dmanufacturing-3dmodel+xml'),
                    ('config','application/octet-stream')]:
        ET.SubElement(types,'Default',Extension=ext,ContentType=typ)
    files.update({'[Content_Types].xml':xml(types),'_rels/.rels':xml(package),
                  '3D/3dmodel.model':xml(root),'3D/_rels/3dmodel.model.rels':xml(rels),
                  'Metadata/model_settings.config':xml(cfg)})
    # Never leave half a ZIP at the selected destination after failure.
    fd,tmp=tempfile.mkstemp(suffix='.3mf',dir=os.path.dirname(os.path.abspath(filename)))
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as archive:
            for path,data in files.items():
                archive.writestr(path,data)
        os.replace(tmp,filename)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
