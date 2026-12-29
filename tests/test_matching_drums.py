"""Musicians can change several drum voices in one undoable step."""

from test_harmony_api import make_settings
from test_roll_corrections import _roll
from test_score_corrections import build, client_for, hits_of, saved, score_file_digest
from test_score_percussion import _midi_channel_events, create_drum_job


def voice(event, index=0, name="open_high_frequency"):
    return {"op": "set_drum_voice", "target": {"eventId": event, "hitIndex": index}, "broadVoice": name}


def test_group_voice_edit_is_atomic_and_reversible(tmp_path):
    settings = make_settings(tmp_path)
    job_id = create_drum_job(settings)
    url = f"/api/jobs/{job_id}/score"
    hats = [voice("d_kick_1", 1), voice("d_hat_1")]
    with client_for(settings) as client:
        build(client, job_id)
        original = hits_of(saved(client, job_id))
        digest = score_file_digest(settings, job_id)

        def send(changes, revision=0):
            return client.post(url + "/corrections/together", json={"expectedRevision": revision, "operations": changes})

        for wrong in (
            hats[0], voice("missing"), voice("d_hat_1", name="mid_drum"),
            voice("d_hat_1", name=[]), {"op": "delete_hit", "target": hats[1]["target"]},
            {"op": "delete_note", "target": {"noteId": "p_c"}},
        ):
            assert send([hats[0], wrong]).status_code == 422
            assert send([wrong, hats[0]]).status_code == 422
        assert send([{"op": []}]).status_code == 422
        assert hits_of(saved(client, job_id)) == original
        result = send(hats)
        assert result.status_code == 200, result.text
        assert result.json()["undoCount"] == 1
        assert send(hats).status_code == 409
        corrected = hits_of(saved(client, job_id))
        assert {(hit["eventId"], hit["hitIndex"]) for hit in corrected if hit["broadVoice"] == "open_high_frequency"} == {
            ("d_kick_1", 1), ("d_hat_1", 0)
        }
        assert hits_of(saved(client, job_id, "original")) == original
        midi = client.get(url + "/saved/download?format=midi").content
        assert sum(status == 0x99 and pitch == 46 for _, status, pitch, _ in _midi_channel_events(midi)) == 2
        xml = client.get(url + "/saved/download?format=musicxml").text
        assert xml.count(">circle-x</notehead>") == 2
    with client_for(settings) as client:
        assert client.post(url + "/corrections/undo", json={"expectedRevision": 1}).status_code == 200
        assert hits_of(saved(client, job_id)) == original
        assert client.post(url + "/corrections/redo", json={"expectedRevision": 2}).status_code == 200
        assert hits_of(saved(client, job_id)) == corrected
        assert score_file_digest(settings, job_id) == digest


GROOVE = """
song.corrections.urls.together="/api/jobs/s/score/corrections/together";
job.files=[{kind:"analysis",preview_url:"/api/jobs/s/files/analysis.wav"}];
const hit=(eventId,quantizedBeat,more={})=>({eventId,hitIndex:0,quantizedBeat,notation:"notated",broadVoice:"cymbal_like",...more});
song.measures[0].percussionHits=[hit("a",1.5)];
song.measures[1].percussionHits=[hit("earlier",5),hit("kick",5.5,{broadVoice:"low_drum"}),
  hit("hidden",5.5,{notation:"collapsed"}),hit("b",5.5,{hitIndex:1})];
for(let i=2;i<26;i++)song.measures.push({measureIndex:i,notes:[],harmony:[],percussionHits:[]});
song.measures[2].percussionHits=[hit("c",9.5)];
song.measures[25].percussionHits=[hit("outside",101.5)];
R.rollChoices.set("s","hit:a#0");
const panel=()=>R.renderRollPanel(job,song);
"""


def test_roll_offers_only_visible_matches_at_the_local_beat():
    result = _roll(GROOVE + """
const html=panel().split("<summary>Change matching hits")[1];
job.files=[];
const writtenOnly=panel();
song.measures[2].beats=1;
song.measures[1].percussionHits.pop();
const alone=panel();
console.log(JSON.stringify({html,writtenOnly,alone}));
""")
    html = result["html"]
    assert "Cymbal or similar on beat 2.5" in html
    assert html.count('type="checkbox"') == 3 and html.count(" checked") == 1
    assert 'value="hit:a#0" checked' in html and 'value="hit:b#1"' in html and 'value="hit:c#0"' in html
    assert html.count("Play bar") == 2 and "Play bar 2" in html
    assert " required" in html and "Open hi-hat" in html and 'value="cymbal_like"' not in html
    assert "Change selected hits" in result["writtenOnly"] and "Play bar 2" in result["writtenOnly"]
    assert "Change matching hits" not in result["alone"]


def test_submit_checks_current_score_and_sends_only_selected_hits():
    result = _roll(GROOVE + """
const sent=[];
t.setFetch(async(url,options={})=>{
  if(options.method==="POST")sent.push([url,JSON.parse(options.body)]);
  return {ok:true,status:200,headers:{get:()=>"application/json"},json:async()=>options.method==="POST"?{}:song,text:async()=>""};
});
R.setJobs([{...job,score:{...job.score,detailsUrl:"/api/jobs/s/score/saved"}}]);
document.getElementById=()=>null;document.querySelector=()=>null;
const select={value:"",reportValidity:()=>!!select.value},keys=[];
const fields={dataset:{group:panel().match(/data-group="([^"]+)"/)[1]},
  querySelector:name=>name==="select"?select:{focus(){}},querySelectorAll:()=>keys.map(value=>({value}))};
const button={dataset:{action:"roll-drums",jobId:"s"},closest:()=>fields};
const press=()=>t.getListener("#jobs","click")({target:{closest:()=>button}});
await press();
keys.push("hit:a#0","hit:b#1");
await press();
select.value="open_high_frequency";
song.corrections.revision++;
await press();
song.corrections.revision--;
keys.push("hit:outside#0");
await press();
keys.pop();
await press();
console.log(JSON.stringify(sent));
""")
    assert result == [["/api/jobs/s/score/corrections/together", {
        "expectedRevision": 3, "operations": [voice("a"), voice("b", 1)]
    }]]
