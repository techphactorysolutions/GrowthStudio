"use strict";
const el = id => document.getElementById(id);
const fmt = new Intl.NumberFormat();
const date = seconds => new Date(seconds * 1000).toLocaleString([], {dateStyle:"medium", timeStyle:"short"});
const present = v => v == null ? "—" : fmt.format(v);
let state, editing = null, messageTimer, dirty = false, initialized = false;
let revision = null, draftKey = null, saveInProgress = false, editorVersion = 0, lastRead = 0;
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
  const read = ++lastRead;
  const r = await fetch("/api/state",{cache:"no-store"});
  if (!r.ok) throw new Error("Could not load the studio.");
  const latest = await r.json();
  if (read !== lastRead) return;
  state = latest;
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
  if(state.pilot){renderPilot();renderTrials();}
}
let pilotInitialized=false;
function renderPilot(){
  const p=state.pilot, active=p.mode!=="off";
  el("pilot-mode").textContent=p.mode==="live"?"Live publishing · @"+state.settings.username:p.mode==="draft"?"Automatic drafts":"Autopilot off";
  el("pilot-status").textContent=[p.note||"Choose a plan to begin.",active && p.next>Date.now()/1000?"Next content cycle "+date(p.next):""].filter(Boolean).join(" ");
  el("pilot-pause").hidden=!active;
  el("pilot-fields").disabled=active;
  el("pilot-start-live").disabled=!state.connected || active;
  el("pilot-start-help").textContent=state.connected?"Live mode queues the first eligible post automatically.":"Personal accounts can start automatic drafts. Connect a Creator or Business account in Setup to publish automatically.";
  if(!pilotInitialized){
    el("trial-source").value=state.connected?"api":"manual";
    el("trial-goal").value=state.connected?p.plan.goal:"likes";
  }
  if(!pilotInitialized || active){
    el("pilot-format").value=p.plan.format||"photo";el("pilot-hours").value=p.plan.hours;el("pilot-goal").value=p.plan.goal;
    el("pilot-topics").value=p.plan.topics;el("pilot-faq").value=p.plan.faq;el("pilot-cards").checked=p.plan.cards;
    pilotInitialized=true;
  }
  el("pilot-host-status").textContent=p.host?"Media host configured.":"A host is optional for drafts and for media already available by URL.";
  const bank=el("asset-list");bank.replaceChildren();
  for(const a of p.assets){
    const row=node("div",null,"queueitem");row.append(node("strong",a.brief),node("small",a.kind));
    if(a.local_file){const link=node("a","Preview import");link.href="/cards/"+a.local_file;link.target="_blank";link.rel="noreferrer";row.append(link);}
    row.append(queueAction("Remove",async()=>{await api("pilot-remove",{id:a.id});await refresh();}));
    bank.append(row);
  }
  const posts=el("pilot-posts");posts.replaceChildren();
  if(!p.history.length) posts.append(node("p","Your first completed cycle will appear here.","empty"));
  for(const h of p.history){
    const row=node("div",null,"queueitem");row.append(node("strong",h.topic),node("small",date(h.created)+" · "+h.state));
    if(h.note) row.append(node("small",h.note));
    if(h.card){const link=node("a",h.card.endsWith(".mp4")?"Download Reel":"Download photo");link.href="/cards/"+h.card;link.download=h.card;row.append(link);}
    posts.append(row);
  }
  const events=el("pilot-events");events.replaceChildren();
  if(!p.events.length)events.append(node("p","Autopilot activity will appear here.","empty"));
  for(const event of p.events){const row=node("div",null,"queueitem");row.append(node("small",date(event.at)),node("p",event.message));events.append(row);}
}
async function startPilot(mode){
  if(mode==="live" && !window.confirm("Automatically publish to @"+state.settings.username+" at the selected interval? The first eligible post can go live within minutes.")) return;
  await api("pilot-start",{mode,hours:Number(el("pilot-hours").value),goal:el("pilot-goal").value,cards:el("pilot-cards").checked,
    format:el("pilot-format").value,topics:el("pilot-topics").value,faq:el("pilot-faq").value});
  await refresh();note("Autopilot started.");
}
bind("pilot-start-draft",()=>startPilot("draft"));
bind("pilot-start-live",()=>startPilot("live"));
bind("pilot-pause",async()=>{await api("pilot-pause");await refresh();note("Autopilot paused.");});
el("asset-kind").onchange=()=>{
  const reel=el("asset-kind").value==="Reel";
  el("asset-file").value="";el("asset-file").accept=reel?".mov,.mp4,.m4v":".jpg,.jpeg,.png,.webp,.heic,.heif";
  el("import-help").textContent=reel?"Choose an MP4 or MOV up to 64 MiB. FFmpeg prepares a local MP4 and retains the audio.":"Up to 64 MiB. Photos are saved as JPEGs. Drafts stay local. Scheduling or live publishing sends a copy to your media host.";
};
bind("pilot-add",async()=>{
  const kind=el("asset-kind").value,brief=el("asset-brief").value.trim(),url=el("asset-url").value.trim();
  const file=el("asset-file").files?.[0];
  if(!brief)throw new Error("Describe what the media shows so Autopilot can write an accurate caption.");
  if(file && url)throw new Error("Choose one file or one hosted URL for this media item.");
  if(file){
    if(file.size>64*1024*1024)throw new Error("Choose a file up to 64 MiB, or use its hosted link.");
    el("pilot-add").textContent="Importing…";
    try{
      const response=await fetch("/api/pilot-file",{method:"POST",headers:{"X-Studio-Session":state.session,
        "X-Asset-Kind":kind,"X-Asset-Brief":encodeURIComponent(brief),"Content-Type":"application/octet-stream"},body:file});
      const result=await response.json();
      if(!response.ok)throw new Error(result.error||"Import failed.");
    }finally{el("pilot-add").textContent="Add to bank";}
  }else{
    await api("pilot-asset",{kind,url,brief});
  }
  el("asset-file").value="";el("asset-url").value="";el("asset-brief").value="";await refresh();note("Media added.");
});
bind("pilot-host-save",async()=>{await api("pilot-host",{host:el("pilot-host").value});el("pilot-host").value="";await refresh();note("Media host saved.");});
function renderIdeas() {
  const target = el("ideas"); target.replaceChildren();
  const focus = state?.settings.niche?.trim() || "Personal / everyday life";
  el("focus-label").textContent = focus;
  const suggestions = Object.prototype.hasOwnProperty.call(ideas,focus.toLowerCase()) ? ideas[focus.toLowerCase()] : [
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
  const filename=state?.posts.find(p=>p.id===editing)?.post_card;
  if(filename){
    const matches=(el("kind").value==="Reel")===filename.endsWith(".mp4");
    el("mediahint").textContent=matches?"This draft has a local file. Leave the URL blank to schedule it using your configured media host.":"Choose the format of the local file or supply a URL for replacement media.";
    return;
  }
  el("mediahint").textContent = el("kind").value==="Reel" ? "Direct HTTPS link to your original MP4 or MOV file." : "Direct HTTPS link to your original JPEG file.";
}
function editor(p) {
  editorVersion++; revision=p?p.revision:null; draftKey=null;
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
  if (!editing && !draftKey) draftKey = crypto.randomUUID();
  const data=await api("save",{...form(),revision,draft_key:draftKey});
  editing=data.id; revision=data.revision; dirty=false;
  el("composer-title").textContent="Edit draft"; return data;
}
async function writeEditor(action) {
  if (saveInProgress) return;
  saveInProgress=true;
  el("studio").inert=true;
  try { await action(); }
  finally { el("studio").inert=false;saveInProgress=false; }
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
    if (p.post_card) {
      const download=node("a",p.kind==="Reel"?"Download Reel":"Download photo");
      download.href="/cards/"+p.post_card;download.download=p.post_card;row.append(download);
    } else if (p.url && p.url.startsWith("https://")) {
      const link=node("a","Open source media");link.href=p.url;link.target="_blank";link.rel="noreferrer";row.append(link);
    }
    if (p.state==="Draft") {
      row.append(queueAction("Edit draft",()=>{if(clearAllowed()){editor(p);el("brief").focus();}}));
      if (p.caption) row.append(queueAction("Mark as posted",async()=>{
        if (editing===p.id && dirty) throw new Error("Save your changes before marking this draft as posted.");
        if (!window.confirm("Have you already posted this in Instagram? This records it in your local results.")) return;
        await api("posted",{id:p.id,revision:p.revision});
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
  manualWindow(post);
}
function manualWindow(post){
  const hint=el("manual-window");
  hint.hidden=!post?.manual_trial;
  if(hint.hidden)return;
  const start=post.manual_date+48*3600,end=post.manual_date+72*3600,now=Date.now()/1000;
  if(now<start)hint.textContent="For the opening test, enter likes between "+date(start)+" and "+date(end)+".";
  else if(now<=end)hint.textContent=(post.trial_measured?"Opening test measured. You can update it":"This post is ready for the opening test. Enter likes")+" through "+date(end)+".";
  else hint.textContent=post.trial_measured?"The opening test has a saved measurement. You can still update your general log.":"The opening test window has closed. You can still log this post’s likes.";
}
function readCount(id) {
  const value=el(id).value.trim();
  if (!/^\d+$/.test(value) || !Number.isSafeInteger(Number(value))) throw new Error("Enter a whole-number count of zero or more.");
  return Number(value);
}
function renderTrials(){
  if(!state?.pilot)return;
  const kind=el("trial-kind").value,goal=el("trial-goal").value,basis=el("trial-source").value;
  const group=(state.pilot.opening_tests||[]).find(x=>x.kind===kind && x.goal===goal && x.basis===basis);
  const blind=basis==="manual" && goal==="followers";
  const metric=goal==="likes"?"likes":kind==="Reel"?"shares":"follows";
  const unit=basis==="manual"?"likes":metric+" / 1k reached";
  el("trial-unit").textContent=blind?"Post-level follows":"Median "+unit;
  const rows=el("trial-rows");rows.replaceChildren();
  for(const [key,label] of [["question","Question first"],["statement","Statement first"]]){
    const data=group?.arms[key], row=node("tr");
    [label,data?.assigned??0,data?.scored??0,data?.median==null?"—":fmt.format(Number(data.median.toFixed(2)))].forEach(v=>row.append(node("td",v)));
    rows.append(row);
  }
  let text="While results accumulate, Autopilot balances the two openings. Each needs four eligible posts before the plan can favor one.";
  if(blind)text="Manual follower totals cover the whole account. Choose Earn likes for a measurable manual test.";
  else if(group?.leader)text=(group.leader==="question"?"Question-first":"Statement-first")+" currently has the higher median. Autopilot gives it a 75% chance on the next comparable post and keeps testing the other opening.";
  else if(group && Object.values(group.arms).every(a=>a.scored>=4))text="Both openings have the same median. Autopilot will keep balancing them.";
  if(basis==="api" && kind==="Reel" && goal==="followers")text+=" For Reels, shares measure distribution. Account follower change is tracked separately.";
  el("trial-summary").textContent=text;
}
["trial-kind","trial-source","trial-goal"].forEach(id=>el(id).onchange=renderTrials);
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
  manualWindow(logs.find(p=>String(p.id)===select.value));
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
  const usable=ranked.filter(p=>rate(p)!=null && p.measured!=null && p.measured-p.published>=48*3600);
  const word=m==="saved"?"saves":m, best=usable[0];
  let finding=best ? "Among "+usable.length+" "+(usable.length===1?"post":"posts")+" measured at least 48 hours after posting, the highest observed rate was "+rate(best).toFixed(1)+" "+word+" per 1,000 reached ("+best[m]+" from "+best.reach+"). Test that opening again on a similar subject." : "Sync once the post is at least 48 hours old. A measurement with reach and the selected metric can then inform your next test.";
  if (best && best[m]===0) finding="All "+usable.length+" eligible posts recorded zero "+word+". Try a new opening and compare after 48 hours.";
  if (kind==="REELS") finding+=" Instagram reports shares for Reels. Account follower change appears above.";
  el("finding").textContent=finding;
  const body=el("rows");body.replaceChildren();
  ranked.forEach(p=>{
    const tr=node("tr"),td=node("td"),title=p.caption||"Untitled post";
    let link;try{link=new URL(p.link);}catch{}
    if(link && link.protocol==="https:" && ["instagram.com","www.instagram.com"].includes(link.hostname)){
      const a=node("a",title.slice(0,85));a.href=link.href;a.rel="noreferrer";a.target="_blank";td.append(a);
    } else td.textContent=title.slice(0,85);
    td.append(node("small","Posted "+new Date(p.published*1000).toLocaleDateString(),"hint"));
    if(p.measured) td.append(node("small","Measured "+date(p.measured),"hint"));
    tr.append(td);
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
bind("save",()=>writeEditor(async()=>{await saveDraft();await refresh();note("Draft saved.");}));
bind("schedule",()=>writeEditor(async()=>{
  if(!state.connected){tab("setup");throw new Error("Connect Instagram in Setup. Your editor is still open in Studio.");}
  const when=el("due").value, due=new Date(when).getTime()/1000;
  if(!when || !Number.isFinite(due) || due<Date.now()/1000-30)throw new Error("Choose a future posting time.");
  const local=state.posts.find(p=>p.id===editing)?.post_card;
  if(!el("caption").value.trim() || (!el("url").value.trim() && !local))throw new Error("Add a caption and a media source before scheduling.");
  const saved=await saveDraft();await api("schedule",{...saved,due});editor(null);await refresh();note("Post scheduled for "+date(due)+".");
}));
bind("generate",async()=>{
  const version=editorVersion;
  const before=JSON.stringify(form());el("generate").textContent="Writing…";
  try{
    const result=await api("generate",form());
    if(saveInProgress || version!==editorVersion || before!==JSON.stringify(form()))throw new Error("The draft changed while the model was writing. Generate again for the current draft.");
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
