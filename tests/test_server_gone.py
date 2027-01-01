"""When PopEx has stopped, the page says so, keeps what it shows and goes on by itself (Cycle 206)."""

from __future__ import annotations

from pathlib import Path

from test_frontend_score import _run_node

SCENE = """
const jobs=t.getElement("#jobs"),bar=t.getElement("#server-gone"),message=t.getElement("#jobs-message");bar.hidden=true;
let answers=false,waiting=[];global.setTimeout=(look)=>{waiting.push(look);return waiting.length;};
const seen=[];
t.setFetch(async url=>{seen.push(url);if(!answers)throw new TypeError("Failed to fetch");return {ok:true,status:200,json:async()=>[]};});
const settle=async()=>{for(let turn=0;turn<20;turn++)await Promise.resolve();};
const look=()=>({html:jobs.innerHTML,bar:bar.hidden?"":bar.textContent,message:message.textContent});
"""


def test_the_recordings_stay_and_the_page_finds_its_way_back() -> None:
    result = _run_node(SCENE + """
jobs.innerHTML="<li class='job-card'>My song</li>";jobs.querySelector=()=>({});
await t.loadJobs({announce:true});await settle();
const gone=look();
await waiting.pop()();const still=look();
answers=true;await waiting.pop()();await settle();
console.log(JSON.stringify({gone,still,back:look(),waiting:waiting.length,health:seen.filter(url=>url==="/api/health").length}));
""")
    assert "My song" in result["gone"]["html"]
    assert result["gone"]["bar"].startswith("PopEx has stopped. Start it again") and "not lost" in result["gone"]["bar"]
    assert result["gone"]["message"] == ""  # the bar says it, once
    assert result["still"]["bar"] == result["gone"]["bar"]
    assert result["back"]["bar"] == "" and result["back"]["message"] == "PopEx is running again."
    assert result["health"] == 3


def test_a_request_that_fails_while_popex_runs_shows_no_bar() -> None:
    result = _run_node(SCENE + """
t.setFetch(async url=>{if(url==="/api/health")return {ok:true,status:200,json:async()=>({})};throw new TypeError("Failed to fetch");});
await t.loadJobs();await settle();console.log(JSON.stringify(look()));
""")
    assert result["bar"] == ""
    assert "PopEx does not answer" in result["html"] and "Failed to fetch" not in result["html"]


def test_an_error_of_the_server_is_not_taken_for_a_stop() -> None:
    result = _run_node(SCENE + """
jobs.innerHTML="<li class='job-card'>My song</li>";jobs.querySelector=()=>({});
t.setFetch(async()=>({ok:false,status:500,json:async()=>({detail:"No."})}));
await t.loadJobs();await settle();console.log(JSON.stringify(look()));
""")
    assert "My song" in result["html"] and result["bar"] == "" and result["message"] == "Your recordings could not be refreshed."


def test_the_bar_is_in_the_header_and_is_read_out() -> None:
    page = Path("app/templates/index.html").read_text(encoding="utf-8")
    header = page[page.index("<header"):page.index("</header>")]
    assert '<div class="server-gone" role="status" aria-live="polite"><p id="server-gone" hidden></p></div>' in header
