"""Opening and closing relative to a fixed anatomical reference."""
import math
from functools import partial
import cv2
from PIL import Image, ImageDraw
from .baseplate import place
import numpy as np

from .ir_fields import ValidationCollector
from .parametric_scene import Samples, check, compile_scene, fraction, identities, mask, windows

NAME = "hinge_valve_aperture"
MODES = ("curtain_cover","radial_aperture","paired_pore","hinged_valve")
PROMPT = """{archetype:hinge_valve_aperture,mechanism_mode:curtain_cover|radial_aperture|paired_pore|hinged_valve,
reference_structure:{id,label,color}, moving_structure:{id,label,color}, auxiliary_structures:[{id,label,color,role:actuator|nerve|stimulus|context,side:left|right|top}],
initial_value:0..1, transitions:[{id,start_frac,end_frac,to_value,active_auxiliary_ids:[]}],
flow_cue:null or {start_frac,end_frac,direction:forward|reverse_blocked},label_events:[{target_id,text,start_frac}]}. When labeling, include both the reference and moving structure.
Use active_auxiliary_ids only for active contraction or neural firing, never for a relaxing or resting actuator. Use distinct high contrast colors. For curtain_cover 1 means covered; for other modes 1 means open.
Use curtain_cover for covering/uncovering, radial_aperture for concentric resizing. Preserve reference and moving structure roles across neighboring shots. Place flow cues on an open (forward) or closed (reverse_blocked) hold. Optional static_contrast:true."""


def validate(ir,*,labels_required=False):
    c = ValidationCollector()
    ir = dict(auxiliary_structures=[], label_events=[], flow_cue=None) | ir if isinstance(ir,dict) else {}
    c.check_fields(ir,NAME,"archetype mechanism_mode reference_structure moving_structure initial_value transitions",
                   "static_contrast auxiliary_structures label_events flow_cue")
    c.check_choice(ir,NAME,"archetype",[NAME])
    c.check_choice(ir,NAME,"mechanism_mode",MODES)
    ids,aux_ids,sides=set(),set(),set()
    for path in ("reference_structure","moving_structure"):
        row=ir.get(path)
        c.check_fields(row,path,"id label color")
        if isinstance(row,dict):
            c.structure(row,path,ids)
    colors=set()
    for path,row in c.rows(ir,"auxiliary_structures"):
        color=row.get("color")
        if isinstance(color,str):
            c.add(color.lower() not in colors,f"{path}.color: auxiliary colors must be distinct")
            colors.add(color.lower())
        c.check_fields(row,path,"id label color role side")
        c.structure(row,path,ids)
        if isinstance(row.get("id"),str):
            aux_ids.add(row["id"])
        c.check_choice(row,path,"role",("actuator","nerve","stimulus","context"))
        if c.check_choice(row,path,"side",("left","right","top")):
            side=row["side"]
            c.add(side not in sides,f"{path}.side={side!r} already occupied; available {sorted({'left','right','top'}-sides)}")
            sides.add(side)
    c.labels(ir,ids,ids-aux_ids if labels_required or ir.get("label_events") else ())
    initial=ir.get("initial_value")
    valid_curve=c.add(fraction(initial),f"initial_value={initial!r}; expected [0,1]")
    previous=0
    changed=False
    transitions=list(c.rows(ir,"transitions"))
    c.add(len(transitions)<=64,"transitions: maximum 64 windows")
    for path,row in transitions:
        c.check_fields(row,path,"id start_frac end_frac to_value","active_auxiliary_ids")
        previous=c.window(row,path,previous)
        value=row.get("to_value")
        valid_curve &= c.add(fraction(value),f"{path}.to_value={value!r}; expected [0,1]")
        valid_curve &= fraction(row.get("start_frac")) and fraction(row.get("end_frac")) and row["start_frac"]<row["end_frac"]
        changed |= value!=initial
        active=row.get("active_auxiliary_ids",[])
        c.add(isinstance(active,list) and all(isinstance(k,str) and k in aux_ids for k in active),
              f"{path}.active_auxiliary_ids={active!r}; expected IDs from {sorted(aux_ids)}")
    c.add(changed or ir.get("static_contrast") is True,"Missing observable change")
    cue=ir.get("flow_cue")
    if cue is not None:
        c.check_fields(cue,"flow_cue","start_frac end_frac direction")
        if isinstance(cue,dict):
            c.add(ir.get("mechanism_mode")=="hinged_valve","flow_cue requires hinged_valve")
            c.check_choice(cue,"flow_cue","direction",("forward","reverse_blocked"))
            c.window(cue,"flow_cue")
            if valid_curve and isinstance(ir.get("transitions"),list) and len(transitions)==len(ir["transitions"]) and fraction(cue.get("start_frac")) and fraction(cue.get("end_frac")):
                a,b=cue["start_frac"],cue["end_frac"]
                times=[a,b]+[r["end_frac"] for _,r in transitions if a<r["end_frac"]<b]
                c.add(all(abs(state(ir,t)-(cue.get("direction")=="forward"))<.1 for t in times),"flow_cue requires a stable hold")
    c.raise_if_any(NAME)
    return ir


def state(ir,t):
    value = ir["initial_value"]
    for row in ir["transitions"]:
        p = np.clip((t-row["start_frac"])/(row["end_frac"]-row["start_frac"]),0,1)
        value += (row["to_value"]-value)*p
    return float(value)


def compile_ir(ir,scene,folder,ctx):
    validate(ir,labels_required=bool(scene.get("diagram_labels")))
    ref, moving = ir["reference_structure"], ir["moving_structure"]
    objects = [dict(**ref,role="reference",slot=[65,205,390,275],leader=[390,240,520,310]),
               dict(**moving,role="moving",slot=[890,350,1215,420],leader=[890,385,752,365])]
    if ir["mechanism_mode"] == "curtain_cover":
        objects[1].update(slot=[890,205,1215,275],leader=[890,240,690,250],preserve_anchor=True)
    slots = {"left":[65,425,390,500],"right":[890,185,1215,260],"top":[450,110,830,172]}
    for a in ir.get("auxiliary_structures",[]):
        anchors = {"left":[390,462,406,460],"right":[890,222,877,225],"top":[640,172,640,188]}
        if ir["mechanism_mode"]=="curtain_cover":
            slots["right"]=[890,350,1215,420]
            anchors["right"]=[890,385,865,385]
        objects.append(a | {"slot":slots[a["side"]],"leader":anchors[a["side"]]})
    geom = dict(objects=objects, ir=ir, mechanism_mode=ir["mechanism_mode"],ref_box=[510,235,770,485],
                moving_box=[515,240,765,480],transitions=[tr | {"start_s":tr["start_frac"]*scene["duration"],"end_s":tr["end_frac"]*scene["duration"],
                    "direction":int(np.sign(tr["to_value"]-state(ir,tr["start_frac"])))} for tr in ir["transitions"]])
    frame=draw_frame
    plate=getattr(ctx,"bound_sprites",{}).get(ref["id"],{})
    if plate.get("kind")=="baseplate":
        image,origin,box=place(plate)
        x,y,u,v=box
        geom.update(has_baseplate=True,ref_box=box,baseplate=plate)
        objects[0]["leader"][-2:]=[x,(y+v)//2]
        objects[1].update(leader=[890,240,round(x+.62*(u-x)),y+1],preserve_anchor=True)
        frame=partial(draw_grounded,image=image,origin=origin)
    result = compile_scene(ir,scene,folder,ctx,geom,frame)
    return result


def draw_grounded(draw,r,t,*,image,origin):
    draw._image.paste(image,origin)
    x,y,u,v=r["ref_box"]
    layer=Image.new("RGBA",(1280,720))
    canonical=r | {"ref_box":[510,235,770,485],"moving_box":[510,235,770,485]}
    draw_mechanism(ImageDraw.Draw(layer),canonical,t)
    patch=layer.crop((510,235,770,485)).resize((u-x,v-y),Image.Resampling.LANCZOS)
    draw._image.paste(patch,(x,y),patch)
    draw_auxiliary(draw,r,t)


def draw_frame(draw,r,t):
    draw_mechanism(draw,r,t)
    draw_auxiliary(draw,r,t)


def draw_mechanism(draw,r,t):
    ir = r["ir"]
    mode, value = ir["mechanism_mode"], state(ir,t)
    ref, moving = ir["reference_structure"]["color"], ir["moving_structure"]["color"]
    box = r["ref_box"]
    if mode in ("curtain_cover","radial_aperture"):
        if not r.get("has_baseplate"):
            draw.ellipse(box,fill=ref,outline="#F9E7A5",width=5)
        if mode=="curtain_cover":
            # Clip each vertical span to the ellipse and bend the leading margin.
            left, top, right, bottom = r["moving_box"]
            rx, ry = (right-left)/2, (bottom-top)/2
            cx, cy = left+rx, top+ry
            depth = .09 + .91*value
            edge = []
            for x in range(left, right+1):
                u = (x-cx)/rx
                radius = ry*math.sqrt(max(0, 1-u*u))
                boundary = top + 2*ry*depth - 15*u*u
                if boundary < cy-radius:
                    continue
                end = min(cy+radius, boundary)
                draw.line((x,cy-radius,x,end),fill=moving)
                if boundary <= cy+radius:
                    edge.append((x,end))
            if len(edge)>1:
                draw.line(edge,fill="#DDD5BD",width=2)
        else:
            radius = 16+80*value
            draw.ellipse((640-radius,360-radius,640+radius,360+radius),fill=moving)
    elif mode=="paired_pore":
        if not r.get("has_baseplate"):
            draw.ellipse(box,fill=ref,outline="#F9E7A5",width=5)
        for side in (-1,1):
            pts = []
            for y in range(-94,95,3):
                arc = math.sqrt(max(0,1-(y/94)**2))
                pts.append((640+side*(2+45*value*arc),360+y))
            for y in range(94,-95,-3):
                arc = math.sqrt(max(0,1-(y/94)**2))
                pts.append((640+side*(2+(45*value+45)*arc),360+y))
            draw.polygon(pts,fill=moving)
    else:
        for x in (() if r.get("has_baseplate") else (510,763)):
            draw.rectangle((x,235,x+7,485),fill=ref,outline="#F9E7A5",width=2)
        theta = value*1.39
        for x,sign in ((517,1),(763,-1)):
            draw.line((x,360,x+sign*123*math.cos(theta),360-123*math.sin(theta)),fill=moving,width=9)
        cue = ir.get("flow_cue")
        if cue and cue["start_frac"]<=t<=cue["end_frac"]:
            p=(t-cue["start_frac"])/(cue["end_frac"]-cue["start_frac"])
            y=456-192*p if cue["direction"]=="forward" else 257+96*(1-abs(2*p-1))
            draw.ellipse((632,y-8,648,y+8),fill="#FF39E2")



def draw_auxiliary(draw,r,t):
    ir=r["ir"]
    mode=ir["mechanism_mode"]
    left,top,right,bottom=r["ref_box"]
    for a in ir.get("auxiliary_structures",[]):
        onset=min((event["start_frac"] for event in ir.get("label_events",[])
                   if event["target_id"]==a["id"]),default=0)
        if t<onset:
            continue
        x,y={"left":(418,460),"right":(865,225),"top":(640,200)}[a["side"]]
        if mode=="curtain_cover" and a["side"]=="right":
            y=385
        target={"left":(left,(top+bottom)//2),"right":(right,(top+bottom)//2),"top":((left+right)//2,top)}[a["side"]]
        dx,dy=target[0]-x,target[1]-y
        length=max(1,math.hypot(dx,dy))
        for offset in range(12,int(length)-3,10):
            draw.line((x+dx*offset/length,y+dy*offset/length,x+dx*(offset+4)/length,y+dy*(offset+4)/length),fill="#667785",width=1)
        active=any(row["start_frac"]<=t<=row["end_frac"] and a["id"] in row.get("active_auxiliary_ids",[])
                   for row in ir["transitions"])
        draw.ellipse((x-12,y-12,x+12,y+12),fill=a["color"],outline="white" if active else a["color"],width=4)


def audit(video,r):
    samples=Samples(video)
    ir=r["ir"]
    mode=ir["mechanism_mode"]
    grounded=r.get("has_baseplate",False)
    if grounded:
        plate,(px,py),box=place(r["baseplate"])
        template=np.asarray(plate)[:,:,::-1].astype(float)
        stable=np.max(abs(template-[21,13,8]),axis=2)>30
        l,a,b,d=box
        stable[max(0,a-py-4):d-py+4,max(0,l-px-4):b-px+4]=False
    def canonical_frame(t):
        frame=samples.frame(t)
        if not grounded:
            return frame
        x,y,u,v=r["ref_box"]
        normalized=np.zeros_like(frame)
        normalized[235:485,510:770]=cv2.resize(frame[y:v,x:u],(260,250))
        return normalized
    def measure(t):
        left,top,right,bottom=(510,235,770,485) if grounded else r["ref_box"]
        pad_x,pad_y=15,10
        img=canonical_frame(t)[top-pad_y:bottom+pad_y,left-pad_x:right+pad_x]
        width,height=right-left,bottom-top
        mid_y=height//2+pad_y
        ref=mask(img,"#F9E7A5",28)
        ys,xs=np.where(ref)
        fixed=bool(len(xs) and abs(np.ptp(xs)-width)<=width*.1
                   and abs(int(xs.max())+int(xs.min())-width-2*pad_x)<width*.1
                   and abs(int(ys.max())+int(ys.min())-height-2*pad_y)<height*.1)
        if grounded:
            frame=samples.frame(t)[py:py+plate.height,px:px+plate.width]
            fixed=stable.sum()>80 and np.abs(frame-template)[stable].mean()<14
        # A textured baseplate may contain skin tones near the motion overlay.
        # Match the flat overlay more specifically on decoded grounded frames.
        moving=mask(img,ir["moving_structure"]["color"],12 if grounded else 44)
        if mode=="curtain_cover":
            open_area = 0.041 * math.pi * 123 * 118
            full_area = math.pi * 123 * 118
            if grounded:
                full_area=math.pi*130*125
                open_area=.041*full_area
            val = (moving.sum()-open_area)/(full_area-open_area)
        elif mode=="radial_aperture":
            val=(moving[mid_y].sum()-32)/160
        elif mode=="paired_pore":
            idx=np.where(moving[mid_y])[0]
            val=(np.diff(idx).max(initial=0)-4)/90
        else:
            _,ix=np.where(moving)
            mid_x=width//2+pad_x
            left_tip=ix[ix<mid_x]
            right_tip=ix[ix>=mid_x]
            if len(left_tip) and len(right_tip):
                gap=max(0,int(right_tip.min())-int(left_tip.max())-1)
                val=math.acos(np.clip(1-gap/246,-1,1))/1.39
            else:
                val=-1
        return bool(fixed),float(val)
    try:
        rows=samples.labels(r)
        rows.append(dict(id="fixed_reference",passed=all(measure(t)[0] for t in (0,.5,1))))
        if not ir["transitions"]:
            rows.append(dict(id="static_contrast",passed=all(abs(measure(t)[1]-ir["initial_value"])<.16
                                                            for t in (0,.5,1))))
        for tr in ir["transitions"]:
            times=np.linspace(tr["start_frac"],tr["end_frac"],5)
            values=np.array([measure(t)[1] for t in times])
            expected=np.array([state(ir,t) for t in times])
            sign=np.sign(expected[-1]-expected[0])
            passed=np.max(abs(values-expected))<.16 and np.min(np.diff(values)*sign)>=-.04
            if sign:
                passed &= (values[-1]-values[0])*sign >= abs(expected[-1]-expected[0])*.55
            rows.append(dict(id=tr["id"],passed=bool(passed),measured=values.tolist()))
        cue=ir.get("flow_cue")
        if cue:
            positions=[]
            for p in (.1,.5,.9):
                img=canonical_frame(cue["start_frac"]+p*(cue["end_frac"]-cue["start_frac"]))
                ys=np.where(mask(img[:,625:655],"#FF39E2"))[0]
                positions.append(float(np.median(ys)) if len(ys) else 999)
            a,b,c=positions
            passed=(a>395 and a>b>c and c<320) if cue["direction"]=="forward" else (a<b and c<b<=360 and abs(a-c)<25)
            rows.append(dict(id="valve_flow",passed=bool(passed),positions=positions))
        return dict(passed=all(row["passed"] for row in rows),events=rows)
    finally:
        samples.cap.release()
