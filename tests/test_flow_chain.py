import cv2
import numpy as np
import pytest

from biology_expert.flow_chain import LayoutConflict, SmartLabel, validate_flow
from biology_expert.flow_audit import audit_flow


def test_topology_rejects_coordinates():
    graph = dict(archetype="flow_chain",nodes=[dict(id=n,entity_name=n,role_label="",visual_kind="symbol") for n in ("a","b")],
                 edges=[{"from":"a","to":"b","edge_type":"signal","start_frac":0,"end_frac":1}],node_events=[])
    assert validate_flow(graph) == graph
    graph["nodes"][0]["x"] = 40
    with pytest.raises(ValueError):
        validate_flow(graph)


def test_label_conflict_keeps_time_and_ids():
    occupied = []
    slot = [(0,0,125,90)]
    SmartLabel.fit("first role","a",slot,(0,.5),occupied)
    SmartLabel.fit("next role","b",slot,(.5,1),occupied)
    with pytest.raises(LayoutConflict) as info:
        SmartLabel.fit("next role","c",slot,(.7,.9),occupied)
    assert info.value.details["object_ids"] == ["b","c"]
    assert info.value.details["overflow_px"] > 0


@pytest.mark.parametrize("mode,passed",[("forward",True),("backwards",False),("off_path",False),("background_flash",False)])
def test_decoded_flow_events(tmp_path,mode,passed):
    path = tmp_path/"sample.mp4"
    writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*"mp4v"),30,(1280,720))
    assert writer.isOpened()
    for i in range(30):
        frame=np.zeros((720,1280,3),np.uint8)
        if mode=="background_flash":
            frame[:]=255 if i%2 else 0
        cv2.arrowedLine(frame,(400,300),(650,300),(77,211,255),4)
        if mode!="background_flash":
            position=1-i/30 if mode=="backwards" else i/30
            cv2.circle(frame,(400+round(position*250),340 if mode=="off_path" else 300),8,(239,88,239),-1)
        writer.write(frame)
    writer.release()
    event=dict(kind="energy",id="edge",start=0,stop=1,begin=[400,300],end=[650,300])
    assert audit_flow(path,dict(duration=1,events=[event]))["passed"] is passed
