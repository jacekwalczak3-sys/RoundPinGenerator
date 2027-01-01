"""Pure geometry helpers for matching stored modifiers to current pin faces.
All lengths in cm. A modifier is circular, so roll around its axis is irrelevant.
"""
import math
TOL=.0008  # 0.008 mm, much smaller than printing clearances

def add(a,b): return [x+y for x,y in zip(a,b)]
def sub(a,b): return [x-y for x,y in zip(a,b)]
def mul(a,t): return [x*t for x in a]
def dot(a,b): return sum(x*y for x,y in zip(a,b))
def norm(a): return math.sqrt(dot(a,a))
def unit(a):
    n=norm(a)
    if n<1e-12: raise ValueError('Zero axis')
    return mul(a,1/n)
def cross(a,b):
    return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
def close(a,b,tol=TOL): return norm(sub(a,b))<=tol
def near(a,b,tol=TOL): return abs(a-b)<=tol
def same_axis(a,b): return dot(a,b)>.99999
def radial(p,o,z): 
    v=sub(p,o)
    return norm(sub(v,mul(z,dot(v,z))))
def frame(z):
    x=unit(cross([0,0,1] if abs(z[2])<.9 else [0,1,0],z))
    return x,cross(z,x)

def cone_anchor(origin,axis,points):
    """The actual trimmed cone bounds, not infinite surface origin."""
    z=unit(axis)
    if len(points)<2: return None
    samples=[(dot(sub(p,origin),z),radial(p,origin,z)) for p in points]
    lo=min(samples,key=lambda v:v[0]); hi=max(samples,key=lambda v:v[0])
    if hi[0]-lo[0]<TOL or abs(hi[1]-lo[1])<TOL: return None
    if lo[1]<hi[1]:
        narrow,wide=lo,hi
        z=mul(z,-1)
    else:
        narrow,wide=hi,lo
    tip=add(origin,mul(unit(axis),narrow[0]))
    return dict(tip=tip,z=z,head=wide[1],tip_radius=narrow[1],
                cone_length=abs(hi[0]-lo[0]))

def cylinder_anchor(origin,axis,radius,points):
    if len(points)<2: return None
    z=unit(axis)
    bounds=[dot(sub(p,origin),z) for p in points]
    if max(bounds)-min(bounds)<TOL: return None
    return dict(a=add(origin,mul(z,min(bounds))),b=add(origin,mul(z,max(bounds))),z=z,r=radius)

def candidates_for(rec,cones,cylinders):
    """Recognize the tip cone AND a coaxial shank, not just any cone nearby."""
    results=[]
    L=rec['end']-.025
    head=rec['radius']-.025
    for cone in cones:
        if not (near(cone['head'],head) or near(cone['head'],head-.0012)): continue
        if 'cone_length' in rec and not near(cone['cone_length'],rec['cone_length']): continue
        if 'tip_radius' in rec and not near(cone['tip_radius'],rec['tip_radius']): continue
        z=cone['z']; p=sub(cone['tip'],mul(z,L))
        shoulder=L-cone['cone_length']-rec.get('land',0.)
        if shoulder<=0: continue
        if rec.get('land',0.)>0:
            # The shank ends at the *first* barb. The terminal cone starts
            # after the final land. Confirm both lands after a move/edit.
            shoulders=rec.get('shoulders',[])
            if not shoulders or not near(shoulders[-1],shoulder): continue
            def cylindrical_band(at):
                for band in cylinders:
                    if not near(band['r'],head) or abs(dot(z,band['z']))<.99999: continue
                    if radial(band['a'],p,z)>TOL: continue
                    a,b=sorted(dot(sub(q,p),z) for q in (band['a'],band['b']))
                    if near(a,at) and near(b,at+rec['land']): return True
                return False
            if not all(cylindrical_band(at) for at in shoulders): continue
            shoulder=shoulders[0]
        for cy in cylinders:
            if abs(dot(z,cy['z']))<.99999 or radial(cy['a'],p,z)>TOL: continue
            bounds=sorted(dot(sub(q,p),z) for q in (cy['a'],cy['b']))
            # Pins can have a merged/trimmed root face. The shank must reach the cone
            # and extend to the mating plane, without needing exact face topology.
            if bounds[0]>TOL or bounds[1]<shoulder-TOL or bounds[1]>shoulder+.004: continue
            r=cy['r']
            if 'shank_radius' in rec and not near(r,rec['shank_radius']): continue
            snap=(r<head-TOL and near(cone['head'],head) and near(cone['tip_radius'],r*.76))
            smooth=(near(r,head) and near(cone['head'],head-.0012) and near(cone['tip_radius'],r-.6*(cone['cone_length']+.002)))
            if not (snap or smooth): continue
            if 'snap' in rec and bool(rec['snap'])!=snap: continue
            item=dict(p=p,z=z,head=head,tip_radius=cone['tip_radius'],
                      cone_length=cone['cone_length'],shank_radius=r,snap=snap)
            if not any(close(item['p'],v['p']) and same_axis(item['z'],v['z']) for v in results): results.append(item)
            break
    return results

def same_location(a,b):
    return close(a['p'],b['p']) and same_axis(a['z'],b['z'])

def moved_record(rec,anchor):
    r=dict(rec)
    r.update(p=anchor['p'],z=anchor['z'],cone_length=anchor['cone_length'],
             shank_radius=anchor['shank_radius'],tip_radius=anchor['tip_radius'],snap=anchor['snap'])
    r['x'],r['y']=frame(r['z'])
    r.pop('unresolved',None)
    return r

def signature_translation(old,new):
    """A pure translation must preserve volume and shift all three landmarks equally."""
    if len(old)!=10 or len(new)!=10: return None
    if abs(old[6]-new[6])>max(1e-6,abs(old[6])*1e-6): return None
    d=sub(new[:3],old[:3])
    if close(d,sub(new[3:6],old[3:6]),1e-5) and close(d,sub(new[7:10],old[7:10]),1e-5): return d
    return None

def resolve(records,cones,cylinders,translation=None,reserved=()):
    """Resolve unambiguously; keep unavailable records marked, never drop or guess."""
    opts=[[a for a in candidates_for(r,cones,cylinders) if not any(same_location(a,q) for q in reserved)] for r in records]
    result=[None]*len(records)
    used=[]
    def available(i): return [a for a in opts[i] if not any(same_location(a,u) for u in used)]
    def assign(i,a):
        result[i]=moved_record(records[i],a)
        used.append(a)
    # Prefer the verified whole-body translation over the former coordinates
    # (a moved array can occupy some former pin positions).
    if translation is not None:
        matches=[]
        for i,r in enumerate(records):
            dest=dict(p=add(r['p'],translation),z=r['z'])
            hits=[a for a in opts[i] if same_location(a,dest)]
            matches.append(hits[0] if len(hits)==1 else None)
        if all(a is not None for a in matches) and all(not same_location(a,b) for i,a in enumerate(matches) for b in matches[:i]):
            for i,a in enumerate(matches): assign(i,a)
    # Match the original location when geometry still agrees. Then resolve unique
    # remaining candidates without taking another record's only possible anchor.
    for i,r in enumerate(records):
        if result[i] is not None: continue
        hits=[a for a in available(i) if same_location(a,r)]
        if len(hits)==1: assign(i,hits[0])
    changed=True
    while changed:
        changed=False
        for i,r in enumerate(records):
            if result[i] is not None: continue
            hits=available(i)
            if len(hits)==1 and not any(j!=i and result[j] is None and len(available(j))==1 and same_location(hits[0],available(j)[0]) for j in range(len(records))):
                assign(i,hits[0]);changed=True
    # Identically configured modifiers may be permuted between identical pins:
    # require every candidate to match every member and equal counts.
    for i,r in enumerate(records):
        if result[i] is not None: continue
        hits=available(i)
        def same_config(a,b):
            return all(near(a[k],b[k],1e-8) for k in ('radius','start','end')) and a['density']==b['density']
        group=[j for j in range(len(records)) if result[j] is None and same_config(r,records[j])
               and len(available(j))==len(hits) and all(any(same_location(a,b) for b in available(j)) for a in hits)]
        others=[j for j in range(len(records)) if result[j] is None and j not in group]
        if len(group)==len(hits)>0 and not any(same_location(a,b) for j in others for a in hits for b in available(j)):
            for j,a in zip(group,hits): assign(j,a)
    return [v if v is not None else dict(records[i],unresolved=True) for i,v in enumerate(result)]
