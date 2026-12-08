"""Conserved particles in a continuous field or two communicating regions."""
import hashlib
import json
import math
import random

import cv2
import numpy as np

from .ir_fields import ValidationCollector
from .parametric_scene import Samples, check, compile_scene, identities, mask, particle, windows

NAME = "spatial_gradient"
MODES = ("open_medium","selective_membrane","equilibrium_exchange")
PROMPT = """{archetype:spatial_gradient,field_mode:open_medium|selective_membrane|equilibrium_exchange,
regions:[{id,label,side:left|right|center,tint_color}],barrier:{id,label,style:none|permeable|semi_permeable},
species:[{id,label,color,shape:circle|square|diamond,permeant:boolean,initial_counts:{region_id:int},final_counts:{region_id:int}}],
phases:[{id,start_frac,end_frac,process:diffuse|osmosis_net_flow|dynamic_equilibrium,active_species_ids:[id],net_flux_direction:left_to_right|right_to_left|outward|balanced_zero}],
label_events:[{target_id,text,start_frac}]}. open_medium is radial diffusion in one center region. Use selective_membrane for left/right net migration, with barrier style none for a continuous medium and all species permeant. Use equilibrium_exchange for balanced exchange. Particle shapes: circle, square, diamond.
Use 12-36 particles per species and distinct colors. Transfer then equilibrate in separate shots."""


def validate(ir):
    c=ValidationCollector()
    ir=dict(label_events=[]) | ir if isinstance(ir,dict) else {}
    c.check_fields(ir,NAME,"archetype field_mode regions barrier species phases label_events")
    c.check_choice(ir,NAME,"archetype",[NAME])
    mode=ir.get("field_mode")
    known=c.check_choice(ir,NAME,"field_mode",MODES)
    ids=set()
    regions=list(c.rows(ir,"regions"))
    species=list(c.rows(ir,"species"))
    phases=list(c.rows(ir,"phases"))
    for path,row in regions:
        c.check_fields(row,path,"id label side tint_color")
        c.structure(row,path,ids)
        c.check_choice(row,path,"side",("left","right","center"))
    sides=[r.get("side") for _,r in regions]
    expected=["center"] if mode=="open_medium" else ["left","right"]
    if known:
        c.add(sorted(sides,key=str)==expected,f"regions[*].side={sides!r} for field_mode={mode!r}; expected {expected!r}")
    region_ids=ids.copy()
    left=next((r.get("id") for _,r in regions if r.get("side")=="left"),None)
    barrier=ir.get("barrier")
    c.check_fields(barrier,"barrier","id label style")
    if isinstance(barrier,dict):
        c.structure(barrier,"barrier",ids)
        c.check_choice(barrier,f"barrier (field_mode={mode!r})","style",("none",) if mode=="open_medium" else ("none","permeable","semi_permeable"))
    c.add(1<=len(species)<=2,"species: expected 1 or 2 entries")
    species_ids=[r.get("id") for _,r in species if isinstance(r.get("id"),str)]
    allowed={"open_medium":(("diffuse",),("outward",)), "selective_membrane":(("diffuse","osmosis_net_flow"),("left_to_right","right_to_left")),
             "equilibrium_exchange":(("dynamic_equilibrium",),("balanced_zero",))}
    c.add(0<len(phases)<=12,"phases: expected 1-12 entries")
    previous=0
    for path,row in phases:
        c.check_fields(row,path,"id start_frac end_frac process active_species_ids net_flux_direction")
        previous=c.window(row,path,previous)
        active=row.get("active_species_ids")
        c.add(isinstance(active,list) and active and all(k in species_ids for k in active),f"{path}.active_species_ids={active!r}; expected nonempty IDs from {species_ids}")
        if known:
            processes,directions=allowed[mode]
            c.check_choice(row,path,"process",processes)
            c.check_choice(row,path,"net_flux_direction",directions)
    for path,row in species:
        c.check_fields(row,path,"id label color shape permeant initial_counts final_counts")
        c.structure(row,path,ids)
        c.check_choice(row,path,"shape",("circle","square","diamond"))
        c.add(type(row.get("permeant")) is bool,f"{path}.permeant: expected boolean")
        if mode=="selective_membrane" and isinstance(barrier,dict) and barrier.get("style")=="none":
            c.add(row.get("permeant") is True,f"{path}.permeant must be true for free diffusion")
        a,b=row.get("initial_counts"),row.get("final_counts")
        valid=True
        for key,counts in (("initial_counts",a),("final_counts",b)):
            valid &= c.add(isinstance(counts,dict) and all(type(n) is int and n>=0 for n in counts.values()),
                           f"{path}.{key}={counts!r}; expected nonnegative integer counts")
            if isinstance(counts,dict):
                c.add(counts.keys()<=region_ids,f"{path}.{key} contains unknown regions {sorted(counts.keys()-region_ids)}")
        if not valid:
            continue
        start,end=sum(a.values()),sum(b.values())
        c.add(start==end,f"{path} ({row.get('id')!r}) is not conserved: sum(initial_counts)={start} != sum(final_counts)={end} (difference={end-start})")
        c.add(1<=start<=36,f"{path}: initial particle total {start}, expected 1-36")
        if row.get("permeant") is False or mode=="equilibrium_exchange":
            c.add(all(a.get(k,0)==b.get(k,0) for k in region_ids),f"{path}: forbidden redistribution {a} -> {b}")
        if mode=="equilibrium_exchange":
            c.add(len({a.get(k,0) for k in region_ids})==1,f"{path}: unequal equilibrium counts {a}")
        if mode=="selective_membrane" and isinstance(left,str):
            before,after=a.get(left,0),b.get(left,0)
            active=[(p,r) for p,r in phases if isinstance(r.get("active_species_ids"),list) and row.get("id") in r["active_species_ids"]]
            if before!=after or (row.get("permeant") and active):
                direction="left_to_right" if before>after else "right_to_left"
                c.add(active and before!=after and all(r.get("net_flux_direction")==direction for _,r in active)
                      and abs(2*after-start)<abs(2*before-start),
                      f"{path}: left count went {before}->{after}; net_flux_direction={[r.get('net_flux_direction') for _,r in active]}")
    c.labels(ir,ids)
    c.raise_if_any(NAME)
    return ir


def compile_ir(ir,scene,folder,ctx):
    validate(ir)
    rng=random.Random(int(hashlib.sha256((scene["scene_id"]+json.dumps(ir,sort_keys=True,separators=(",",":"))).encode()).hexdigest()[:8],16))
    regions=sorted(ir["regions"],key=lambda r:r["side"])
    objects=[]
    tracks=[]
    top,bottom=220,495
    for r in regions:
        x0,x1={"left":(195,640),"right":(640,1085),"center":(195,1085)}[r["side"]]
        objects.append(r|dict(role="region",box=[x0,top,x1,bottom],slot=[x0,115,x1,190]))
    barrier=ir["barrier"]
    objects.append(barrier|dict(role="barrier",slot=[450,526,830,610]))
    mode=ir["field_mode"]
    for k,s in enumerate(ir["species"]):
        objects.append(s|dict(role="species",slot=([60,526,430,610] if k==0 else [850,526,1220,610])))
        counts=s["initial_counts"]
        n=sum(counts.values())
        left=counts.get(regions[0]["id"],0)
        new_left=s["final_counts"].get(regions[0]["id"],0)
        for i in range(n):
            side=-1 if i<left else 1
            dest=-1 if i<new_left else 1
            if mode=="equilibrium_exchange" and s["permeant"] and i in (0,left):
                dest=-side
            if mode=="open_medium":
                angle=i*2.39996
                radius=math.sqrt(i/max(1,n-1))
                start=[640+53*radius*math.cos(angle),356+47*radius*math.sin(angle)]
                end=[640+360*radius*math.cos(angle),356+115*radius*math.sin(angle)]
            else:
                # Keep two disjoint exchange lanes per species near the membrane.
                index=i if side<0 else i-left
                x=640+side*(95+(index%6)*49)
                y=top+30+(index//6)*34+k*16
                if side!=dest:
                    y=top+55+(index%8)*19+k*9 if mode!="equilibrium_exchange" else (340 if side<0 else 415)+k*18
                start=[x,y]
                end=[640+dest*abs(x-640),y]
            tracks.append(dict(species=s["id"],start=start,end=end,phase=rng.uniform(0,2*math.pi)))
    geometry=dict(objects=objects,ir=ir,field_mode=mode,tracks=tracks,barrier_x=640,
                  phases=ir["phases"],expected_counts={s["id"]:{"start":s["initial_counts"],"end":s["final_counts"]} for s in ir["species"]},
                  paired_crossings=sum(t["start"][0]<640<t["end"][0] for t in tracks) if mode=="equilibrium_exchange" else 0)
    return compile_scene(ir,scene,folder,ctx,geometry,draw_frame)


def progress(ir,sid,t):
    phases=[p for p in ir["phases"] if sid in p["active_species_ids"]]
    span=sum(p["end_frac"]-p["start_frac"] for p in phases)
    return sum(max(0,min(t,p["end_frac"])-p["start_frac"]) for p in phases)/span if span else 0


def draw_frame(draw,r,t):
    ir=r["ir"]
    free = ir["field_mode"] != "open_medium" and ir["barrier"]["style"] == "none"
    for obj in r["objects"]:
        if obj["role"]=="region":
            draw.rectangle(obj["box"],fill=obj["tint_color"],outline=None if free else "#ACB7C1",width=2)
    if free:
        draw.rectangle((195,220,1085,495),outline="#ACB7C1",width=2)
        for y in range(220,496,16):
            draw.line((640,y,640,y+5),fill="#667380",width=1)
    if ir["barrier"]["style"]!="none":
        for y in range(220,496,24):
            draw.line((640,y,640,y+13),fill="#C6CED6",width=4)
    for p in ir["phases"]:
        if p["start_frac"]<=t<=p["end_frac"]:
            direction=p["net_flux_direction"]
            active = [s for s in ir["species"] if s["id"] in p["active_species_ids"]]
            if ir["field_mode"]=="selective_membrane" and all(
                    all(s["initial_counts"].get(k,0)==s["final_counts"].get(k,0) for k in
                        s["initial_counts"].keys() | s["final_counts"].keys()) for s in active):
                continue
            signs={"outward":(-1,1),"balanced_zero":(-1,1),"left_to_right":(1,),"right_to_left":(-1,)}[direction]
            for sign in signs:
                x=640+sign*60
                draw.line((640,204,x,204),fill="#DEE7EB",width=3)
                draw.polygon([(x,204),(x-sign*9,199),(x-sign*9,209)],fill="#DEE7EB")
    for s in ir["species"]:
        p=progress(ir,s["id"],t)
        for track in r["tracks"]:
            if track["species"]!=s["id"]:
                continue
            a,b=track["start"],track["end"]
            phase=track["phase"]
            x=a[0]+(b[0]-a[0])*p+4*math.sin(2*math.pi*t+phase)
            y=a[1]+(b[1]-a[1])*p+4*math.cos(4*math.pi*t+phase)
            particle(draw,x,y,s)


def audit(video,r):
    samples=Samples(video)
    ir=r["ir"]
    try:
        rows=samples.labels(r)
        for s in ir["species"]:
            times=sorted({float(t) for phase in ir["phases"] for t in np.linspace(phase["start_frac"],phase["end_frac"],11)})
            points=[]
            for t in times:
                binary=mask(samples.frame(t)[220:496,195:1086],s["color"]).astype(np.uint8)
                _,_,stats,centers=cv2.connectedComponentsWithStats(binary)
                points.append(centers[1:][stats[1:,cv2.CC_STAT_AREA]>=35]+[195,220])
            n=sum(s["initial_counts"].values())
            passed=all(len(q)>0 for q in points)
            counts=[int(sum(q[:,0]<640)) for q in points]
            metrics={"left_counts":counts}
            if passed and ir["field_mode"]=="open_medium":
                spread=[float(np.std(q[:,0])) for q in points]
                core=[bool(np.any(((q[:,0]-640)/54)**2+((q[:,1]-356)/48)**2<1)) for q in points]
                passed=all(core) and spread[-1]>spread[0]*2 and all(np.diff(spread)>-8)
                metrics.update(spread=spread,center_occupied=core)
            elif passed:
                left=next(obj["id"] for obj in ir["regions"] if obj["side"]=="left")
                a,b=s["initial_counts"].get(left,0),s["final_counts"].get(left,0)
                passed=counts[0]==a and counts[-1]==b and all(len(q)==n for q in (points[0],points[-1]))
                if not s["permeant"]:
                    passed &= all(c==a and len(q)==n for c,q in zip(counts,points))
                elif ir["field_mode"]=="equilibrium_exchange":
                    # Match actual detections across adjacent samples around the interface.
                    from scipy.optimize import linear_sum_assignment
                    forward=reverse=0
                    for u,v in zip(points,points[1:]):
                        costs=np.linalg.norm(u[:,None]-v,axis=2)
                        i,j=linear_sum_assignment(costs)
                        good=costs[i,j]<65
                        x,y=u[i[good],0],v[j[good],0]
                        forward+=int(sum((x<640)&(y>=640)))
                        reverse+=int(sum((x>=640)&(y<640)))
                    passed &= max(abs(c-a) for c in counts)<=1 and min(forward,reverse)>0 and abs(forward-reverse)<=1
                    metrics.update(forward=forward,reverse=reverse)
                elif a!=b:
                    passed &= all(np.diff(counts)*np.sign(b-a)>=-1)
            rows.append(dict(id=s["id"],passed=bool(passed),**metrics))
        return dict(passed=all(row["passed"] for row in rows),events=rows)
    finally:
        samples.cap.release()
