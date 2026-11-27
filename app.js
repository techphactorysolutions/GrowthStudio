"use strict";
const el = id => document.getElementById(id);
const fmt = new Intl.NumberFormat();
const date = seconds => new Date(seconds * 1000).toLocaleString([], {dateStyle:"medium", timeStyle:"short"});
const present = v => v == null ? "—" : fmt.format(v);
let state, editing = null, messageTimer, dirty = false, initialized = false;
const ideas = {
  "personal / everyday life": [
    ["One moment from today","Show a few seconds from a run, a coffee ritual or a project. Tell people why you came back to it.","Reel","The moment I filmed today and why it mattered to me: "],
    ["Something I almost missed","Share one photo and the small detail that made you stop.","Photo","What caught my eye in this photo and the backstory: "],
    ["A second attempt","Show something you tried twice. Let viewers see what changed.","Reel","My two attempts at the same thing, and what changed on the second try: "]
  ],
  "tech repair": [
    ["Can you spot the damaged pin?","Use a close-up of a spare connector. Reveal the issue after viewers get a look.","Reel","My clip shows a connector up close. The visible damage and what it affects are: "],
    ["The Wi-Fi dead spot test","Show two readings at the same spot after changing one router setting or position.","Reel","I filmed two Wi-Fi readings in the same spot. The one change I made and my actual readings were: "],
    ["A checklist for buying used tech","Photograph a used device you own. Name three things a buyer can check on the spot.","Photo","My photo shows a used device. The model and three checks I can demonstrate are: "]
  ],
  "fitness": [
    ["What changed on my run","Show two moments from the same route and describe how the second felt.","Reel","The route, the change I noticed, and the clips I have: "],
    ["One detail in my routine","Photograph a piece of gear or a setup you use and explain your choice.","Photo","The gear in the photo and why I use it: "]
  ],
  "food and coffee": [
    ["The first pour","Film the pour and describe the taste in words you would use with a friend.","Reel","What I brewed, what the pour shows, and how it tasted to me: "],
    ["One ingredient, two plates","Show both versions and point out the one thing you changed.","Photo","The two versions, the ingredient I changed, and the difference I noticed: "]
  ],
  "small business": [
    ["A decision behind the order","Show one choice that goes into a product or service and why you made it.","Reel","What I was making or doing, the choice I made, and what it looks like: "],
    ["A question people ask","Show the detail someone would need to see to understand your answer.","Photo","The question, my answer and what my photo shows: "]
  ],
  "art and design": [
    ["Where the piece changed","Show an early version beside the moment you made a different choice.","Reel","The early version, the choice I changed, and what the piece looks like now: "],
    ["A detail at full size","Share a close-up of a texture or mark people could miss in the full piece.","Photo","The detail in the close-up and how I made it: "]

  ]
};
function note(msg, error = false) {
  const box = el("notice"); box.textContent = msg; box.classList.toggle("err",error); box.hidden = false;
  clearTimeout(messageTimer); messageTimer = setTimeout(() => box.hidden = true, error ? 10000 : 5000);
}
function node(tag, text, cls) {
  const n = document.createElement(tag); if (text != null) n.textContent = text;
  if (cls) n.className = cls; return n;
}
function tab(name) {
  document.querySelectorAll(".pane").forEach(p => p.hidden = p.id !== name);
  document.querySelectorAll(".nav").forEach(b => {
    b.classList.toggle("active",b.dataset.tab === name);
    if (b.dataset.tab === name) b.setAttribute("aria-current","page"); else b.removeAttribute("aria-current");
  });
}
async function api(route, body) {
  const r = await fetch("/api/" + route,{method:"POST",headers:{"Content-Type":"application/json","X-Studio-Session":state.session},body:JSON.stringify(body || {})});
  const data = await r.json(); if (!r.ok) throw new Error(data.error || "Request failed."); return data;
}
function bind(id, action) {
  el(id).addEventListener("click", async () => {
    const b = el(id); b.disabled = true;
    try { await action(); } catch(e) { note(e.message,true); } finally { b.disabled = false; }
  });
}
async function refresh() {
  const r = await fetch("/api/state",{cache:"no-store"});
  if (!r.ok) throw new Error("Could not load the studio.");
  state = await r.json();
  const cfg = state.settings;
  el("identity").textContent = state.connected ? "@"+cfg.username : "Manual posting";
  el("scheduling-fields").hidden = !state.connected;
  el("schedule").hidden = !state.connected;
  el("manual-help").hidden = state.connected;
  el("identity").classList.toggle("on",state.connected);
  el("connection").textContent = state.connected ? "Connected to @"+cfg.username : "Optional for manual posting.";
  el("disconnect").hidden = !state.connected;
  el("schedule").title = state.connected ? "Schedule on @"+cfg.username : "Connect your account in Setup first.";
  if (!initialized) {
    ["niche","audience","voice","model"].forEach(k => el(k).value = cfg[k] || "");
    initialized = true;
  }
  renderIdeas(); renderQueue(); renderResults();
}
function renderIdeas() {
  const target = el("ideas"); target.replaceChildren();
  const focus = state?.settings.niche?.trim() || "Personal / everyday life";
  el("focus-label").textContent = focus;
  const suggestions = Object.hasOwn(ideas,focus.toLowerCase()) ? ideas[focus.toLowerCase()] : [
    ["Show the first step","Pick one thing a newcomer to "+focus+" would want to see in action.","Reel","My example of "+focus+", what the camera shows, and why the first step matters: "],
    ["Zoom in on a detail","Share a close-up from "+focus+" and explain what someone might miss at first glance.","Photo","One detail from "+focus+" that my photo shows, and why I chose it: "],
    ["Answer a real question","Use a question someone has asked you about "+focus+" as the opening.","Reel","The question about "+focus+", my answer, and the visible example: "]
  ];
  for (const [title,description,kind,prompt] of suggestions) {
    const b=node("button",null,"idea"); b.append(node("strong",title),node("span",description));
    b.onclick=() => {
      if (!clearAllowed()) return;
      editor(null); el("kind").value=kind; el("brief").value=prompt; dirty=true; mediaHint(); el("brief").focus();
    };
    target.append(b);
  }
}
function clearAllowed() { return !dirty || window.confirm("Discard unsaved changes in the editor?"); }
function mediaHint() {
  el("mediahint").textContent = el("kind").value==="Reel" ? "Direct HTTPS link to your original MP4 or MOV file." : "Direct HTTPS link to your original JPEG file.";
}
function editor(p) {
  editing=p?p.id:null; dirty=false; el("composer-title").textContent=p?"Edit draft":"New post";
  ["brief","caption","url"].forEach(key=>el(key).value=p?p[key]:"");
  el("kind").value=p?p.kind:"Reel"; el("goal").value=p?p.goal:"followers"; el("due").value="";
  el("experiment").textContent=p?p.experiment:""; el("experiment").hidden=!p || !p.experiment;
  mediaHint(); tab("studio");
}
function form() {
  return {id:editing,kind:el("kind").value,brief:el("brief").value,caption:el("caption").value,url:el("url").value,goal:el("goal").value,experiment:el("experiment").hidden?"":el("experiment").textContent};
}
async function saveDraft() {
  const data=await api("save",form()); editing=data.id; dirty=false;
  el("composer-title").textContent="Edit draft"; return data.id;
}
function queueAction(label,run) {
  const b=node("button",label,"textbutton");
  b.onclick=async()=>{b.disabled=true;try {await run();} catch(e){note(e.message,true);} finally {b.disabled=false;}};
  return b;
}
function renderQueue() {
  const box=el("queue"); box.replaceChildren(); el("queue-count").textContent=state.posts.length;
  if (!state.posts.length) box.append(node("p","Your saved drafts and scheduled posts will appear here.","empty"));
  for (const p of state.posts) {
    const row=node("div",null,"queueitem");
    row.append(node("strong",p.brief.slice(0,95)),node("small",[p.kind,p.state,p.due&&p.state!=="Draft"?date(p.due):""].filter(Boolean).join(" · ")));
    if (p.note) row.append(node("small",p.note));
    if (p.state==="Draft") {
      row.append(queueAction("Edit draft",()=>{if(clearAllowed()){editor(p);el("brief").focus();}}));
      if (p.caption) row.append(queueAction("Mark as posted",async()=>{
        if (editing===p.id && dirty) throw new Error("Save your changes before marking this draft as posted.");
        if (!window.confirm("Have you already posted this in Instagram? This records it in your local results.")) return;
        await api("posted",{id:p.id});
        if (editing===p.id) editor(null);
        await refresh();note("Recorded in Manual results.");
      }));
    }
    if (p.manual_date) row.append(node("small","Logged "+date(p.manual_date)+" · Likes: "+present(p.manual_likes)));
    if (["Scheduled","Preparing"].includes(p.state)) row.append(queueAction("Return to drafts",async()=>{await api("cancel",{id:p.id});await refresh();note("Returned to drafts.");}));
    if (p.state==="Verify") row.append(queueAction("Check publication status",async()=>{await api("verify",{id:p.id});await refresh();}));
    box.append(row);
  }
}
function metricOptions() {
  const feed=el("filter").value==="FEED"; const opts=feed?["follows","likes","shares","saved"]:["shares","likes","saved"];
  el("metric").replaceChildren(...opts.map(m=>{const opt=node("option",m==="saved"?"Saves":m[0].toUpperCase()+m.slice(1));opt.value=m;return opt;}));
}
function loadManualLikes() {
  const post = state.posts.find(p=>String(p.id)===el("manual-post").value);
  el("manual-likes").value = post?.manual_likes ?? "";
}
function readCount(id) {
  const value=el(id).value.trim();
  if (!/^\d+$/.test(value) || !Number.isSafeInteger(Number(value))) throw new Error("Enter a whole-number count of zero or more.");
  return Number(value);
}
function renderResults() {
  if (!state) return;
  const cfg=state.settings, base=state.baseline, has=cfg.followers!=null;
  el("followers").textContent=has?present(Number(cfg.followers)):"—";
  const delta=base&&has?Number(cfg.followers)-base.followers:null;
  el("delta").textContent=delta==null?"—":(delta>0?"+":"")+present(delta);
  el("baseline").textContent=base?"Since "+new Date(base.at*1000).toLocaleDateString():"Since first sync";
  const logs=state.posts.filter(p=>p.manual_date);
  el("api-results").hidden=!state.connected && !state.media.length;
  el("sync").hidden=!state.connected;
  el("manual-results").hidden=state.connected && !logs.length;
  el("follower-entry").hidden=state.connected;
  el("likes-entry").hidden=!logs.length;
  const select=el("manual-post");
  const ids=logs.map(p=>p.id).join(",");
  if (select.dataset.ids!==ids) {
    const old=select.value;
    select.replaceChildren(...logs.map(p=>{const o=node("option",p.brief.slice(0,80));o.value=String(p.id);return o;}));
    select.value=logs.some(p=>String(p.id)===old)?old:String(logs[0]?.id??"");
    select.dataset.ids=ids;loadManualLikes();
  }
  const counted=logs.filter(p=>p.manual_likes!=null);
  el("manual-summary").textContent=counted.length ?
    "You’ve logged likes for "+counted.length+" of "+logs.length+" manually posted items. Compare counts at a similar age." :
    logs.length ? "After a post has had time to reach people, record the likes you see in Instagram." :
    "After sharing a saved draft in Instagram, choose Mark as posted in the queue to log its likes here.";
  el("post-count-label").textContent=state.connected?"API-tracked posts":"Manually posted";
  el("tracked").textContent=state.connected?state.media.length:logs.length;
  if (cfg.follower_source) el("baseline").textContent+=" · "+cfg.follower_source;
  el("sync-status").textContent=[state.syncing?"Updating insights…":cfg.last_sync?"Last updated "+date(Number(cfg.last_sync)):"No insights imported yet.",cfg.sync_note].filter(Boolean).join(" ");
  const kind=el("filter").value,m=el("metric").value;
  const rate=p=>p[m]!=null && p.reach>0 ? 1000*p[m]/p.reach : null;
  const ranked=state.media.filter(p=>p.kind===kind).sort((a,b)=>(rate(b)??-1)-(rate(a)??-1) || (b.reach??0)-(a.reach??0));
  const usable=ranked.filter(p=>rate(p)!=null && (Date.now()/1000-p.published)>=48*3600);
  const word=m==="saved"?"saves":m, best=usable[0];
  let finding=best ? "Among "+usable.length+" measured "+(usable.length===1?"post":"posts")+" at least 48 hours old, the highest observed rate was "+rate(best).toFixed(1)+" "+word+" per 1,000 reached ("+best[m]+" from "+best.reach+"). Test that opening again on a similar subject." : "Once a post has reach, the selected metric and 48 hours of history, its result can inform your next test.";
  if (kind==="REELS") finding+=" Instagram reports shares for Reels. Account follower change appears above.";
  el("finding").textContent=finding;
  const body=el("rows");body.replaceChildren();
  ranked.forEach(p=>{
    const tr=node("tr"),td=node("td"),title=p.caption||"Untitled post";
    let link;try{link=new URL(p.link);}catch{}
    if(link && link.protocol==="https:" && ["instagram.com","www.instagram.com"].includes(link.hostname)){
      const a=node("a",title.slice(0,85));a.href=link.href;a.rel="noreferrer";a.target="_blank";td.append(a);
    } else td.textContent=title.slice(0,85);
    td.append(node("small",new Date(p.published*1000).toLocaleDateString(),"hint"));tr.append(td);
    [p.reach,p.likes,p.shares,p.saved,p.follows].forEach(v=>tr.append(node("td",present(v))));
    tr.append(node("td",rate(p)==null?"—":rate(p).toFixed(1)));body.append(tr);
  });
  if(!ranked.length){const tr=node("tr"),td=node("td","No measured posts of this format yet.");td.colSpan=7;tr.append(td);body.append(tr);}
}
document.querySelectorAll("[data-tab]").forEach(b=>b.onclick=()=>tab(b.dataset.tab));
["kind","brief","url","caption","goal"].forEach(id=>el(id).addEventListener("input",()=>dirty=true));
el("kind").onchange=mediaHint;el("manual-post").onchange=loadManualLikes;
bind("change-focus",()=>{tab("setup");el("niche").focus();});
bind("copy",async()=>{
  const caption=el("caption");
  if (!caption.value.trim()) throw new Error("Write or generate a caption first.");
  try { await navigator.clipboard.writeText(caption.value);note("Caption copied. Paste it into your Instagram post."); }
  catch {caption.focus();caption.select();note("Caption selected. Use your device’s Copy command.");}
});
bind("log-likes",async()=>{
  const id=Number(el("manual-post").value);
  await api("likes",{id,count:readCount("manual-likes")});await refresh();loadManualLikes();note("Like count saved.");
});
bind("log-followers",async()=>{
  await api("followers",{count:readCount("manual-followers")});el("manual-followers").value="";await refresh();note("Follower count saved.");
});
el("filter").onchange=()=>{metricOptions();renderResults();};el("metric").onchange=renderResults;
bind("reset",()=>{if(clearAllowed())editor(null);});
bind("save",async()=>{await saveDraft();await refresh();note("Draft saved.");});
bind("schedule",async()=>{
  if(!state.connected){tab("setup");throw new Error("Connect Instagram in Setup. Your editor is still open in Studio.");}
  const when=el("due").value, due=new Date(when).getTime()/1000;
  if(!when || !Number.isFinite(due) || due<Date.now()/1000-30)throw new Error("Choose a future posting time.");
  if(!el("url").value.trim() || !el("caption").value.trim())throw new Error("Add a caption and a direct media URL.");
  const id=await saveDraft();await api("schedule",{id,due});editor(null);await refresh();note("Post scheduled for "+date(due)+".");
});
bind("generate",async()=>{
  const before=JSON.stringify(form());el("generate").textContent="Writing…";
  try{
    const result=await api("generate",form());
    if(before!==JSON.stringify(form()))throw new Error("The draft changed while the model was writing. Generate again for the current draft.");
    el("caption").value=result.caption;dirty=true;
    el("experiment").textContent="Next test · "+result.experiment+" · "+result.model+
      (result.evidence.count?" · Based on "+result.evidence.count+" measured posts.":" · First test with no comparable posts yet.");
    el("experiment").hidden=false;note("AI draft ready.");
  }finally{el("generate").textContent="Draft with AI ✦";}
});
bind("preferences",async()=>{
  await api("settings",Object.fromEntries(["niche","audience","voice","model"].map(k=>[k,el(k).value])));
  await refresh();note("Preferences saved.");
});
bind("detect",async()=>{
  const data=await api("models");if(!data.models.length)throw new Error("No chat models installed in Ollama.");
  el("model-list").replaceChildren(...data.models.map(m=>{const opt=node("option");opt.value=m;return opt;}));
  if(!el("model").value)el("model").value=data.models[0];note("Found "+data.models.length+" models. Save your preference.");
});
bind("connect",async()=>{await api("connect",{token:el("token").value});el("token").value="";await refresh();note("Connected to @"+state.settings.username+".");});
bind("disconnect",async()=>{
  if(!window.confirm("Disconnect this account and return its scheduled posts to drafts?"))return;
  await api("disconnect");await refresh();note("Disconnected.");
});
bind("sync",async()=>{await api("sync");await refresh();note("Insights update started.");});
el("timezone").textContent=Intl.DateTimeFormat().resolvedOptions().timeZone;
renderIdeas();metricOptions();mediaHint();refresh().catch(e=>note(e.message,true));
setInterval(()=>{if(!document.hidden)refresh().catch(()=>{});},10000);
