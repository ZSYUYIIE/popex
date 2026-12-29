"""Table controls use the destination bar, including when it changes."""

import copy
import json
import re

import pytest

from test_frontend_score import _run_node
from test_score_corrections import EDIT_DETAIL, EDIT_JOB


def editor(modern, body):
    detail = copy.deepcopy(EDIT_DETAIL)
    detail["percussion"] = {"voiceSource": "raw-hit-kinds"}
    if modern:
        detail["percussion"]["gridUnit"] = "eighth"
    first = detail["measures"][0]
    first["notes"][0]["sourceKind"] = "bass"
    first.update(beats=2, endSeconds=1)
    detail["measures"].append(dict(measureIndex=1, startSeconds=1, endSeconds=3, notes=[], percussionHits=[]))
    detail["counts"]["measures"] = 2
    return _run_node(f"""
t.setDetail("edit", {json.dumps(detail)});
t.setEdit("edit");
const html=t.renderScore({json.dumps(EDIT_JOB)});
{body}
""")


@pytest.mark.parametrize("modern", [True, False])
def test_each_add_menu_stops_at_the_bar_line(modern):
    html = editor(modern, "console.log(JSON.stringify({html}));")["html"]
    menus = re.findall(r'<select data-add-input="[^"]+-beat">(.*?)</select>', html)
    assert len(menus) == 4
    for menu, beats, steps in zip(menus, [2, 2, 4, 4], [4, 4 if modern else 2] * 2):
        assert [float(v) for v in re.findall(r'value="([^"]+)"', menu)] == [
            i / steps for i in range(beats * steps)
        ]


@pytest.mark.parametrize("modern", [True, False])
def test_timing_limits_follow_the_destination_without_changing_the_typed_beat(modern):
    result = editor(modern, """
const limits=[];
for(const group of html.matchAll(/<details class="note-timing".*?<\\/details>/g)){
  const inputs=[...group[0].matchAll(/<input [^>]+>/g)].map(([tag])=>
    Object.fromEntries([...tag.matchAll(/([\\w-]+)="([^"]*)"/g)].map(([,k,v])=>[k,v])));
  const [bar,beat]=inputs;
  const target={...beat,value:"3"};
  const change=t.getListener("#jobs","input");
  const move=value=>{
    const dataset={timingJob:bar["data-timing-job"]};
    change({target:{value,dataset,closest:()=>({querySelector:()=>target})}});
    return Number(target.max);
  };
  limits.push([Number(beat.max),move("2"),move("1"),target.value]);
}
console.log(JSON.stringify(limits));
""")
    quarters = [2.75, 4.75, 2.75, "3"]
    assert result == [quarters, quarters if modern else [2.5, 4.5, 2.5, "3"]]


@pytest.mark.parametrize("kind", ["timing", "hit-timing"])
def test_save_rechecks_the_destination_before_posting(kind):
    result = editor(True, f'const kind="{kind}";' + """
const key=html.match(new RegExp('data-action="correction-'+kind+'"[^>]*data-input-key="([^"]+)"'))[1];
const input=field=>t.getElement('[data-'+kind+'-input="'+key+'-'+field+'"]');
input("bar").value="1";
input("duration").value="1";
const beat=input("beat");
Object.assign(beat,{step:"0.25",value:"3",max:"4.75",reportValidity(){return Number(this.value)<=Number(this.max);}});
const sent=[];
t.setFetch(async(url,options={})=>{
  if(options.method==="POST")sent.push(JSON.parse(options.body));
  return {ok:true,status:200,json:async()=>t.getDetail("edit")};
});
const button={dataset:{jobId:"edit",action:"correction-"+kind,inputKey:key,noteId:"b1",eventId:"d1",hitIndex:"0"}};
const save=()=>t.getListener("#jobs","click")({target:{closest:()=>button}});
await save();
const blocked=sent.length===0 && beat.value==="3";
beat.value="2.75";
await save();
console.log(JSON.stringify({blocked,sent}));
""")
    assert result["blocked"]
    request, = result["sent"]
    assert request["expectedRevision"] == 3
    assert request["operation"]["measureIndex"] == 0
    assert request["operation"]["beat"] == 1.75
