"""Turn clip_plan.json into an interactive approval page.

The page lets the user enable/disable clips, edit source in/out, style,
visibility, PiP corner, beats and metadata, then download the approved plan.

Usage:
  python make_plan_html.py WORK [--out clip_plan.html]
"""
import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from plan_topics import GRAPHIC_TYPES as TYPES
except Exception:
    TYPES = ["split", "ladder", "donut", "graph", "curve", "flow", "sail", "bars", "tabs", "kinetic"]

HTML = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Clip plan - approve before rendering</title>
<style>
:root{--bg:#0f1216;--panel:#171c22;--p2:#1e252d;--line:#2b3540;--tx:#e8edf2;--mut:#93a1af;--gold:#f2c14e;--cyan:#4fd1c5;--bad:#e06c6c}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--tx);font:14px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
header{padding:20px 28px;border-bottom:1px solid var(--line);position:sticky;top:0;background:var(--bg);z-index:2}
h1{margin:0;font-size:21px}.sub{color:var(--mut);margin-top:5px}
.wrap{display:grid;grid-template-columns:250px 1fr;min-height:calc(100vh - 82px)}
nav{border-right:1px solid var(--line);padding:12px;background:#12171d;max-height:calc(100vh - 82px);overflow:auto}
nav button{display:block;width:100%;text-align:left;background:none;color:var(--mut);border:0;border-radius:8px;padding:10px;cursor:pointer;font-size:13px;margin-bottom:3px}
nav button.on{background:var(--p2);color:var(--tx);box-shadow:inset 2px 0 var(--gold)}
nav button.off{opacity:.45;text-decoration:line-through}
nav small{display:block;color:#6f7d8b;text-decoration:none}
main{padding:24px 28px;max-width:1200px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:16px}
h2{margin:0 0 4px;font-size:19px}h3{color:var(--gold);font-size:13px;text-transform:uppercase;letter-spacing:.08em;margin:18px 0 8px}
.meta{color:var(--mut);font-size:12px}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}.grid.two{grid-template-columns:repeat(2,1fr)}
.field{background:var(--p2);border-radius:8px;padding:10px}
label{display:block;color:var(--mut);font-size:11px;text-transform:uppercase;margin-bottom:4px}
input,select,textarea{width:100%;background:#0e1318;color:var(--tx);border:1px solid var(--line);border-radius:6px;padding:7px;font:inherit;font-size:13px}
textarea{min-height:70px;resize:vertical}.check{display:flex;align-items:center;gap:8px;color:var(--mut);font-size:12px;text-transform:none}
.check input{width:auto}.tl{position:relative;height:36px;background:#0d1217;border:1px solid var(--line);border-radius:8px;overflow:hidden;margin:8px 0}
.seg{position:absolute;top:0;bottom:0;background:linear-gradient(90deg,rgba(79,209,197,.3),rgba(242,193,78,.3))}
table{width:100%;border-collapse:collapse;font-size:13px}th{text-align:left;color:var(--mut);font-size:11px;text-transform:uppercase;padding:7px 5px;border-bottom:1px solid var(--line)}
td{padding:7px 5px;border-bottom:1px solid #232b33;vertical-align:top}
.actions{display:flex;gap:10px;margin-top:16px;flex-wrap:wrap}
button.act{background:var(--gold);color:#16120a;border:0;border-radius:8px;padding:10px 16px;font-weight:700;cursor:pointer}
button.ghost{background:none;color:var(--tx);border:1px solid var(--line);border-radius:8px;padding:10px 16px;cursor:pointer}
button.del{background:none;color:var(--bad);border:1px solid var(--line);border-radius:6px;padding:5px 9px;cursor:pointer}
.note{color:var(--cyan);font-size:12px;margin-top:8px}
@media(max-width:850px){.wrap{grid-template-columns:1fr}nav{display:flex;overflow:auto;border-right:0;border-bottom:1px solid var(--line);max-height:none}nav button{min-width:190px}.grid{grid-template-columns:1fr 1fr}.grid.two{grid-template-columns:1fr}}
</style></head><body>
<header><h1>Clip plan - approve before rendering</h1>
<div class="sub">Choose the clips, edit source ranges, styles and graphic beats. Download the approved JSON and send it back to the agent.</div></header>
<div class="wrap"><nav id="nav"></nav><main><div id="view"></div><div class="actions">
<button class="act" id="export">Download approved plan</button>
<button class="ghost" id="all">Enable all</button><button class="ghost" id="none">Disable all</button></div>
<div class="note" id="msg"></div></main></div>
<script>
const PLAN=__DATA__, STYLES=__STYLES__, TYPES=__TYPES__, TRANSITIONS=__TRANSITIONS__, SOURCES=__SOURCES__, CANDIDATES=__CANDIDATES__;
let cur=0;const nav=document.getElementById('nav'),view=document.getElementById('view'),msg=document.getElementById('msg');
function esc(s){return String(s==null?'':s).replace(/[&<>\"]/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;'}[x]))}
function thumb(s){if(s.segments)return (s.segments.length||0)+' segments · '+Math.round(s.estimated_duration||0)+'s';return Math.round((s.source_out||0)-(s.source_in||0))+'s · '+(s.style||'auto')}
function rebuildNav(){nav.innerHTML='';PLAN.clips.forEach((c,i)=>{let b=document.createElement('button');b.className=(i===cur?'on ':'')+(c.enabled===false?'off':'');b.innerHTML=`<b>${i+1}</b> ${esc(c.title||'Untitled')}<small>${thumb(c)}</small>`;b.onclick=()=>{cur=i;draw()};nav.appendChild(b)})}
function opts(list,val){return list.map(s=>`<option ${s===val?'selected':''}>${esc(s)}</option>`).join('')}
function sourceOpts(val){return Object.keys(SOURCES).map(k=>`<option value="${esc(k)}" ${k===val?'selected':''}>${esc(SOURCES[k].label||k)}</option>`).join('')}
function segmentHtml(c,idx){const segs=c.segments||[];let h=`<div class="card"><h3>Source segments</h3><div class="meta">Times are on each source's cleaned master. Reorder or swap a segment before approval.</div><table><tr><th>#</th><th>Source</th><th>In</th><th>Out</th><th>Why matched</th><th></th><th></th></tr>`;
segs.forEach((g,j)=>{h+=`<tr><td><input type="number" data-g="${j}" data-gf="order" value="${g.order||j+1}" style="width:54px"></td><td><select data-g="${j}" data-gf="source_id">${sourceOpts(g.source_id)}</select><div class="meta">${esc(g.source_label||'')}</div></td><td><input type="number" step="0.1" data-g="${j}" data-gf="source_in" value="${g.source_in||0}"></td><td><input type="number" step="0.1" data-g="${j}" data-gf="source_out" value="${g.source_out||0}"></td><td>${esc(g.why_matched||'')}</td><td><button class="ghost" data-swap="${j}">Swap</button></td><td><button class="del" data-gdel="${j}">x</button></td></tr>`});
return h+`</table><div class="actions"><button class="ghost" id="addseg">Add segment</button></div></div>`}
function bindSegments(c,idx){view.querySelectorAll('[data-g]').forEach(e=>e.onchange=()=>{const g=c.segments[+e.dataset.g],f=e.dataset.gf;g[f]=(f==='source_in'||f==='source_out'||f==='order')?e.valueAsNumber:e.value;draw()});
view.querySelectorAll('[data-gdel]').forEach(e=>e.onclick=()=>{c.segments.splice(+e.dataset.gdel,1);draw()});
view.querySelectorAll('[data-swap]').forEach(e=>e.onclick=()=>{const list=CANDIDATES[idx]||[],g=c.segments[+e.dataset.swap];if(!list.length||!g)return;const used=new Set(c.segments.map(x=>x.source_id+':'+x.source_in));const pick=list.find(w=>!used.has(w.source_id+':'+w.source_in))||list[0];g.source_id=pick.source_id;g.source_label=pick.source_label||pick.source_label||'';g.source_file=pick.source_file||'';g.source_work=pick.source_work||'';g.source_in=pick.source_in;g.source_out=pick.source_out;g.duration=pick.duration;g.why_matched=pick.why_matched||'candidate swap';g.text=pick.text||'';draw()});
const add=document.getElementById('addseg');if(add)add.onclick=()=>{const list=CANDIDATES[idx]||[];if(!list.length)return;const pick=list[0];c.segments=c.segments||[];c.segments.push({order:c.segments.length+1,source_id:pick.source_id,source_label:pick.source_label||'',source_file:pick.source_file||'',source_work:pick.source_work||'',source_in:pick.source_in,source_out:pick.source_out,duration:pick.duration,why_matched:pick.why_matched||'candidate',text:pick.text||''});draw()}}
function draw(){rebuildNav();const c=PLAN.clips[cur],idx=cur,d=Math.max(1,(c.source_out||0)-(c.source_in||0));
let h=`<div class="card"><div class="check"><input type="checkbox" data-k="enabled" ${c.enabled!==false?'checked':''}><span>Include this clip in the render</span></div>
<h2><input data-k="title" value="${esc(c.title)}"></h2><div class="meta">${esc(c.hook||'')}</div>
<div class="grid">
${c.segments?`<div class="field"><label>Time base</label><div style="font-size:18px;color:var(--cyan)">cleaned</div></div><div class="field"><label>Segments</label><div style="font-size:22px;color:var(--cyan)">${(c.segments||[]).length}</div></div>`:`<div class="field"><label>Source in (s)</label><input type="number" step="0.1" data-k="source_in" value="${c.source_in||0}"></div><div class="field"><label>Source out (s)</label><input type="number" step="0.1" data-k="source_out" value="${c.source_out||0}"></div>`}
<div class="field"><label>Style</label><select data-k="style">${opts(STYLES.includes(c.style)?STYLES:[c.style].concat(STYLES),c.style)}</select></div>
<div class="field"><label>Visibility</label><select data-k="visibility">${opts(['Unlisted','Private','Public'],c.visibility||'Unlisted')}</select></div>
<div class="field"><label>Aspect</label><select data-k="aspect">${opts(['16:9','9:16'],c.aspect||'16:9')}</select></div>
<div class="field"><label>Layout</label><select data-k="layout">${opts(['auto','pip','overlay','split','video-left','graphic-right','video-right','full'],c.layout||'auto')}</select></div>
<div class="field"><label>PiP</label><select data-k="pip">${opts(['auto','on','off'],c.pip||'auto')}</select></div>
<div class="field"><label>PiP corner</label><select data-k="pip_corner">${opts(['auto','bottom-right','bottom-left','top-right','top-left'],c.pip_corner||'auto')}</select></div>
<div class="field"><label>Target min (s)</label><input type="number" data-t="min" value="${(c.target_duration||[180,300])[0]}"></div>
<div class="field"><label>Target max (s)</label><input type="number" data-t="max" value="${(c.target_duration||[180,300])[1]}"></div>
<div class="field"><label>Est. duration</label><div style="font-size:22px;color:var(--cyan)">${Math.round(c.estimated_duration||d)}s</div></div>
</div><div class="tl">${(c.beats||[]).map(b=>`<div class="seg" style="left:${100*Math.max(0,(b.t0||0))/(c.estimated_duration||d)}%;width:${100*Math.max(0.5,((b.t1||(b.t0||0)+13)-(b.t0||0)))/(c.estimated_duration||d)}%"></div>`).join('')}</div></div>`;
if(c.segments)h+=segmentHtml(c,idx);
h+=`<div class="card"><h3>Graphic beats</h3><table><tr><th>In</th><th>Out</th><th>Anchor / idea</th><th>Graphic</th><th>Transition</th><th>Quote</th><th></th></tr>`;
(c.beats||[]).forEach((b,i)=>{h+=`<tr>
<td><input type="number" step="0.1" data-b="${i}" data-f="t0" value="${b.t0||0}"></td>
<td><input type="number" step="0.1" data-b="${i}" data-f="t1" value="${b.t1||(b.t0||0)+13}"></td>
<td><input data-b="${i}" data-f="anchor" value="${esc(b.anchor||b.words||'')}"></td>
<td><select data-b="${i}" data-f="type">${opts(TYPES,b.type||'split')}</select></td>
<td><select data-b="${i}" data-f="transition">${opts(TRANSITIONS,b.transition||'push')}</select></td>
<td><input data-b="${i}" data-f="quote" value="${esc(b.quote||'')}"></td>
<td><button class="del" data-del="${i}">x</button></td></tr>`});
h+=`</table><div class="actions"><button class="ghost" id="addbeat">Add beat</button></div></div>`;
h+=`<div class="card"><h3>Metadata</h3><label>Hook</label><textarea data-k="hook">${esc(c.hook||'')}</textarea>
<label>Description</label><textarea data-k="description">${esc(c.description||'')}</textarea>
<label>Tags (comma separated)</label><input data-k="tags_text" value="${esc((c.tags||[]).join(', '))}"></div>`;
const s=c.subtitle||{},tk=c.ticker||{};
h+=`<div class="card"><h3>Subtitles</h3><div class="grid">
<div class="field"><label>Position</label><select data-s="position">${opts(['bottom','top','middle','top-left','bottom-left','top-right','bottom-right','custom'],s.position||'bottom')}</select></div>
<div class="field"><label>Animation</label><select data-s="animation">${opts(['pop','slam','slide-up','typewriter','bounce','wave','glitch','none'],s.animation||'pop')}</select></div>
<div class="field"><label>Size</label><input type="number" data-s="size" value="${s.size||68}"></div>
<div class="field"><label>Text colour</label><input type="color" data-s="color" value="${s.color||'#ffffff'}"></div>
<div class="field"><label>Highlight colour</label><input type="color" data-s="highlight" value="${s.highlight||'#f2c14e'}"></div>
<div class="field"><label>Align</label><select data-s="align">${opts(['center','left','right'],s.align||'center')}</select></div>
<div class="field"><label>Background</label><div class="check"><input type="checkbox" data-s="bg" ${s.bg!==false?'checked':''}><span>Show pill</span></div></div>
</div><div class="meta">Custom position uses x/y on the 1280×720 design canvas; 9:16 exports scale this canvas into a vertical window.</div><div class="grid"><div class="field"><label>X</label><input type="number" data-s="x" value="${s.x||640}"></div><div class="field"><label>Y</label><input type="number" data-s="y" value="${s.y||660}"></div></div></div>`;
h+=`<div class="card"><h3>Branding and scrolling text</h3><div class="grid two">
<div class="field"><label>Brand name</label><input data-k="brand" value="${esc(c.brand||'')}"></div>
<div class="field"><label>Logo</label><input value="Put logo.png in project/assets/logo.png" disabled></div>
</div><div class="grid two">
<div class="field"><label class="check"><input type="checkbox" data-tk="enabled" ${tk.enabled?'checked':''}> Scrolling text</label></div>
<div class="field"><label>Ticker text</label><input data-tk="text" value="${esc(tk.text||'')}"></div>
<div class="field"><label>Position</label><select data-tk="position">${opts(['bottom','top'],tk.position||'bottom')}</select></div>
<div class="field"><label>Speed</label><input type="number" data-tk="speed" value="${tk.speed||70}"></div>
</div></div>`;
view.innerHTML=h;
if(c.segments)bindSegments(c,idx);
view.querySelectorAll('[data-k]').forEach(e=>e.onchange=()=>{
 const k=e.dataset.k;c[k]=e.type==='checkbox'?e.checked:(e.type==='number'?e.valueAsNumber:e.value);
 if(k==='tags_text'){c.tags=e.value.split(',').map(x=>x.trim()).filter(Boolean);delete c.tags_text}
 draw()});
view.querySelectorAll('[data-s]').forEach(e=>e.onchange=()=>{c.subtitle=c.subtitle||{};c.subtitle[e.dataset.s]=e.type==='checkbox'?e.checked:(e.type==='number'?e.valueAsNumber:e.value);draw()});
view.querySelectorAll('[data-tk]').forEach(e=>e.onchange=()=>{c.ticker=c.ticker||{};c.ticker[e.dataset.tk]=e.type==='checkbox'?e.checked:(e.type==='number'?e.valueAsNumber:e.value);draw()});
view.querySelectorAll('[data-t]').forEach(e=>e.onchange=()=>{let a=c.target_duration||[180,300];if(e.dataset.t==='min')a[0]=e.valueAsNumber;else a[1]=e.valueAsNumber;c.target_duration=a;draw()});
view.querySelectorAll('[data-b]').forEach(e=>e.onchange=()=>{const f=e.dataset.f,b=c.beats[+e.dataset.b];b[f]=(f==='t0'||f==='t1')?e.valueAsNumber:e.value;draw()});
view.querySelectorAll('[data-del]').forEach(e=>e.onclick=()=>{c.beats.splice(+e.dataset.del,1);draw()});
document.getElementById('addbeat').onclick=()=>{c.beats=c.beats||[];c.beats.push({t0:Math.min(20,d-1),t1:Math.min(33,d),anchor:'',type:'split',quote:''});draw()}
}
function download(){const b=new Blob([JSON.stringify(PLAN,null,2)],{type:'application/json'});const a=document.createElement('a');a.href=URL.createObjectURL(b);a.download='clip_plan_approved.json';a.click();msg.textContent='Saved. You can also just tell the agent “approved” and it will import this plan for you.'}
document.getElementById('export').onclick=download;
document.getElementById('all').onclick=()=>{PLAN.clips.forEach(c=>c.enabled=true);draw()};
document.getElementById('none').onclick=()=>{PLAN.clips.forEach(c=>c.enabled=false);draw()};
draw();</script></body></html>"""


def available_styles(work):
    out = []
    skill_styles = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "styles")
    for path in glob.glob(os.path.join(skill_styles, "*", "style.json")):
        try:
            d = json.load(open(path, encoding="utf-8"))
            if d.get("id"):
                out.append(d["id"])
        except Exception:
            pass
    for path in glob.glob(os.path.join(work, "custom_styles", "*", "style.json")):
        sid = os.path.basename(os.path.dirname(path))
        if sid not in out:
            out.append(sid)
    return sorted(set(out)) or ["warm-canvas"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("work")
    ap.add_argument("--out", help="output HTML path (default: WORK/clip_plan.html)")
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    data = json.load(open(os.path.join(work, "clip_plan.json"), encoding="utf-8"))
    types = TYPES
    transitions = ["push", "fade", "whip", "whipV", "glitch", "flash", "iris", "zoom",
                   "reveal", "slide", "blur", "pop", "up", "down", "cut"]
    sources, candidates = {}, {}
    idx_path = os.path.join(work, "content_index.json")
    if os.path.exists(idx_path):
        try:
            idx = json.load(open(idx_path, encoding="utf-8"))
            sources = {s.get("id"): s for s in idx.get("sources", []) if s.get("id")}
            top = idx.get("windows", [])[:160]
            candidates = {str(i): top for i in range(len(data.get("clips", [])))}
        except Exception:
            sources, candidates = {}, {}
    html = (HTML.replace("__DATA__", json.dumps(data, ensure_ascii=False))
                .replace("__STYLES__", json.dumps(available_styles(work)))
                .replace("__TYPES__", json.dumps(types))
                .replace("__TRANSITIONS__", json.dumps(transitions))
                .replace("__SOURCES__", json.dumps(sources, ensure_ascii=False))
                .replace("__CANDIDATES__", json.dumps(candidates, ensure_ascii=False)))
    out = a.out or os.path.join(work, "clip_plan.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(out)


if __name__ == "__main__":
    main()
