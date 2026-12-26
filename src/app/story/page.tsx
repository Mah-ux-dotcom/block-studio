"use client";
import { useEffect, useMemo, useRef, useState } from "react";
import { PageShell, card, fileUrl, input, label, primary } from "@/components/ui";
import { CastShelf, PostStep, StoryIdea, Tips, forgetCharacter, saveCharacter } from "@/components/StoryMaker";
import { withHook } from "@/lib/story/storyWriter";
import { coverLine } from "@/lib/story/storyPost";
import { AROUND, PUBLIC, SQUARES, EFFECTS, WINGS, effectsFor, ACTIONS, AGES, EXTRAS, HAIR, MAX_CAST, MAX_LINES, MOODS, OUTFITS, PACES, PLACES, PROPS, TIMES, baseName, cleanStory, findCast, guessSeconds, newCharacter, planStory, type Story, type StoryCharacter, type StoryLine, type StoryPet } from "@/lib/story/storyPlan";

const EXAMPLE=`My brother Sam was my best friend.
Every day we played in the park with our puppy, Biscuit.
Then one night, there was a big storm.
Biscuit ran out the front door, and Sam ran after him into the woods.
I waited by the door. I cried all night.
The next morning, I heard a knock.
It was Sam, and he was holding Biscuit in his arms.
I hugged him, and I never let go.`;
const FPS:Record<string,number>={draft:12,standard:24,high:24,maximum:30};
// seconds per frame measured with Blender's Cycles on a 4-core PC without a graphics card (maximum: estimated from the others)
const SPEED:Record<string,number>={draft:2,standard:3.9,high:8,maximum:25};
const QUALITIES=[["draft","Draft: fast and blurry, to check the story"],["standard","Standard"],["high","High: sharper, slower"],["maximum","Maximum: slowest"]];
interface Job{id:string;status:string;progress:number;error?:string;logs:{at:string;level:string;message:string}[];outputs?:Record<string,string[]>}
const small="rounded border border-ink-600 bg-ink-950 p-1.5 text-xs text-mist-100";
const time=(s:number)=>s<90?Math.round(s)+" seconds":s<5400?Math.round(s/60)+" minutes":(s/3600).toFixed(1)+" hours";

function Pick<T extends string>({value,options,onChange,name}:{value:T;options:Record<string,string>;onChange:(v:T)=>void;name:string}){
 return <select aria-label={name} title={name} value={value} onChange={e=>onChange(e.target.value as T)} className={small}>{Object.entries(options).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select>;
}

const same=(a:StoryCharacter,b:StoryCharacter)=>{const flat=(c:StoryCharacter)=>JSON.stringify(Object.entries(c).filter(([,v])=>v!==undefined&&v!==false).sort());return flat(a)===flat(b);};
/** A ready storyboard as changes to the guesses, so its words can still be edited. */
function byWords(lines:StoryLine[]){const seen=new Map<string,number>(),out:Record<string,Partial<StoryLine>>={};for(const l of lines){const n=(seen.get(l.text)||0)+1;seen.set(l.text,n);out[l.text+"#"+n]=l;}return out;}

export default function StoryPage(){
 const [text,setText]=useState(""),[cast,setCast]=useState<StoryCharacter[]>([]),[pet,setPet]=useState<StoryPet|null>(null);
 const [edits,setEdits]=useState<Record<string,Partial<StoryLine>>>({}),[ownCast,setOwnCast]=useState(false);
 const [quality,setQuality]=useState("standard"),[aspect,setAspect]=useState("vertical"),[voice,setVoice]=useState("lively"),[captions,setCaptions]=useState(false),[music,setMusic]=useState(false),[fixed,setFixed]=useState<StoryLine[]|null>(null),[narrator,setNarrator]=useState<string|undefined>();
 const [silent,setSilent]=useState(false),[title,setTitle]=useState(""),[coverTitle,setCoverTitle]=useState(true),[coverAt,setCoverAt]=useState(""),[pace,setPace]=useState<keyof typeof PACES>("fast"),[hooks,setHooks]=useState<string[]>([]),[saved,setSaved]=useState<StoryCharacter[]>([]);
 const [ready,setReady]=useState<{voices:Record<string,string>;problems:string[]}|null>(null),[message,setMessage]=useState(""),[busy,setBusy]=useState(false);
 const [job,setJob]=useState<Job|null>(null),[pictures,setPictures]=useState<{files:string[];of:string}|null>(null);const jobKind=useRef<{stills:boolean;of:string}>({stills:false,of:""});

 useEffect(()=>{setText(localStorage.getItem("story-text")||"");setTitle(localStorage.getItem("story-title")||"");
  fetch("/api/story/cast").then(r=>r.json()).then(d=>setSaved(d.cast||[])).catch(()=>{});
  fetch("/api/integrations").then(r=>r.json()).then(d=>{const s=d.settings||{};const o=s.piper?.enabled?s.piper.options||{}:{};const voices={...(o.livelyFolder?{am_fenrir:"Lively storyteller",am_puck:"Playful, deeper",bm_fable:"British storyteller",af_bella:"Lively, female"}:{}),...(o.voiceModel?{piper:"Calm narrator (Piper)"}:{})};
   setReady({voices,problems:[...(!s.blender?.enabled?["Blender"]:[]),...(!s.ffmpeg?.enabled?["FFmpeg"]:[])]});setVoice(Object.keys(voices)[0]||"");}).catch(e=>setMessage(String(e)));},[]);
 useEffect(()=>{const t=setTimeout(()=>{localStorage.setItem("story-text",text);localStorage.setItem("story-title",title);},400);return()=>clearTimeout(t);},[text,title]);
 // characters follow the text until the user changes one; new names are still added after that
 useEffect(()=>{const f=findCast(text);
  if(!ownCast){setCast(f.cast.map(c=>saved.find(x=>x.name===c.name)||c));setPet(f.pet);}
 },[text,ownCast,saved]);
 const start=(t:string,name:string,first:string[],ready?:Story)=>{if(text.trim()&&text!==EXAMPLE&&!window.confirm("Replace the story you have now?"))return false;setText(t);setTitle(name);setHooks(first);setCoverAt("");setFixed(null);setNarrator(undefined);setOwnCast(!!ready);if(ready){setCast(ready.cast);setPet(ready.pet);}setEdits(ready?byWords(ready.lines):{});setPictures(null);return true;};
 const keep=(work:Promise<StoryCharacter[]>)=>work.then(setSaved).catch(e=>setMessage(e instanceof Error?e.message:String(e)));

 // a change to one line is remembered by its words, so editing another line does not lose it
 const story:Story=useMemo(()=>{const s=fixed?{cast,pet,lines:fixed,narrator}:planStory(text,{cast,pet});const seen=new Map<string,number>();
  return {...s,lines:s.lines.map(l=>{const n=(seen.get(l.text)||0)+1;seen.set(l.text,n);const e=edits[l.text+"#"+n];return e?{...l,...e,...(e.who?{who:e.who.filter(w=>cast.some(c=>c.name===baseName(w)))}:{})}:l;})};},[text,cast,pet,edits,fixed,narrator]);
 const keyOf=(i:number)=>{const t=story.lines[i].text;return t+"#"+story.lines.slice(0,i+1).filter(l=>l.text===t).length;};
 const change=(i:number,patch:Partial<StoryLine>)=>{const k=keyOf(i);setEdits(e=>({...e,[k]:{...e[k],...patch}}));};
 const person=(i:number,patch:Partial<StoryCharacter>)=>{setOwnCast(true);setCast(c=>c.map((x,k)=>k===i?{...x,...patch}:x));};
 const seconds=guessSeconds(story.lines);const signature=JSON.stringify([story,aspect]);

 const running=!!job&&!["succeeded","failed","cancelled"].includes(job.status);
 useEffect(()=>{if(!job||!running)return;const id=job.id;const t=setInterval(async()=>{try{const d=await fetch("/api/jobs/"+id).then(r=>r.json());if(!d.job)return;setJob(d.job);
   if(d.job.status==="succeeded"&&jobKind.current.stills)setPictures({files:d.job.outputs?.storyboard||[],of:jobKind.current.of});}catch{/* the server restarted; try again */}},2500);return()=>clearInterval(t);},[job,running]);

 async function make(stills:boolean){
  setBusy(true);setMessage("");
  try{
   const steps:{action:string;title:string;params:Record<string,unknown>}[]=[];
   if(!stills&&voice&&!silent)steps.push({action:"tts.lines",title:"Record the narrator",params:{lines:story.lines.map(l=>({speaker:"Narrator",text:l.text})),...(voice==="piper"?{lengthScale:0.95}:{lively:voice})}},{action:"audio.assemble",title:"Put the narration together",params:{gapSeconds:voice==="piper"?0.35:0.2}});
   steps.push({action:"story.render",title:stills?"Render a picture of every line":"Render the story",params:{story:{...story,pace},aspect,stills,music}});
   if(!stills)steps.push({action:"story.assemble",title:"Finish the video and its cover",params:{captions,silent,cover:{line:story.lines[Number(coverAt)]&&coverAt!==""?Number(coverAt):coverLine(story),title:coverTitle?title:""}}});
   const post=async(url:string,body:unknown)=>{const r=await fetch(url,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});const d=await r.json();if(!r.ok)throw new Error(d.error);return d;};
   const d=await post("/api/jobs/direct",{mode:"roblox",quality,summary:(stills?"Story pictures: ":"Story video: ")+story.lines[0].text.slice(0,80),prompt:text,steps});
   jobKind.current={stills,of:signature};
   await post("/api/jobs/"+d.job.id,{action:"approve",all:true}); // pressing the button is the approval; every step only writes to the job's own folder
   setJob(d.job);
  }catch(e){setMessage(e instanceof Error?e.message:String(e));}finally{setBusy(false);}
 }
 async function cancel(){if(!job)return;const d=await fetch("/api/jobs/"+job.id,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action:"cancel"})}).then(r=>r.json());if(d.job)setJob(d.job);else setMessage(d.error);}
 const video=job?.outputs?.video?.[0];const lastLog=job?.logs?.filter(l=>l.level!=="error").at(-1)?.message;
 const blocked=busy||running||!story.lines.length||!!ready?.problems.length;

 return <PageShell kicker="From an idea to a finished video" title="Video maker" intro="Type an idea, get a story, choose who is in it, and get a finished video with a cover and a caption, ready for TikTok, Shorts or Reels.">
  {!!ready?.problems.length&&<p role="alert" className="mt-5 rounded border border-tungsten p-3 text-sm">Turn on {ready.problems.join(" and ")} first, under <a className="text-monitor underline" href="/?tab=integrations">Studios &amp; integrations</a>.</p>}
  <StoryIdea cast={saved} onStory={start}/>
  <section className={card+" mt-5"}>
   <h2 className="text-lg font-semibold">2. Your story</h2>
   <label className={label+" mt-2"}>Title<input value={title} maxLength={60} onChange={e=>setTitle(e.target.value)} className={input}/></label>
   {hooks.length>1&&<div className="mt-3"><p className="text-xs text-mist-500">Pick the first line. It decides whether people stay:</p><div className="mt-2 space-y-1">{hooks.map(h=><label key={h} className="flex items-start gap-2 text-sm"><input type="radio" name="hook" className="mt-1" checked={text.split("\n")[0].trim()===h} onChange={()=>{setText(withHook(text,h,hooks));setFixed(null);}}/>{h}</label>)}</div></div>}
   <label className={label+" mt-2"}>Each sentence becomes a scene. Name your characters, and say where they are and what they do.
    <textarea value={text} onChange={e=>{setText(e.target.value);setFixed(null);}} rows={10} maxLength={12000} placeholder={EXAMPLE} className={input+" text-base leading-7"}/></label>
   <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-xs text-mist-500"><span>{story.lines.length?story.lines.length+(story.lines.length>=MAX_LINES?" scenes (the most allowed; the rest is left out)":" scenes")+", about "+time(seconds)+" of video":"Aim for 10 to 30 sentences."}</span><label className="cursor-pointer text-monitor underline">Open a storyboard file<input type="file" accept=".json" className="hidden" onChange={async e=>{const f=e.target.files?.[0];e.target.value="";if(!f)return;try{const s=cleanStory(JSON.parse(await f.text()));setOwnCast(true);setText(s.lines.map(l=>l.text).join("\n"));setCast(s.cast);setPet(s.pet);setEdits({});setFixed(s.lines);setNarrator(s.narrator);setHooks([]);setMessage("");}catch(x){setMessage("That file is not a storyboard: "+(x instanceof Error?x.message:x));}}}/></label>{!text&&<button onClick={()=>setText(EXAMPLE)} className="text-monitor underline">Use the example story</button>}</div>
  </section>

  {!!story.lines.length&&<>
  <section className={card+" mt-5"}>
   <div className="flex flex-wrap items-baseline justify-between gap-2"><h2 className="text-lg font-semibold">3. Characters</h2>{ownCast&&<button onClick={()=>setOwnCast(false)} className="text-xs text-monitor underline">Find them in the story again</button>}</div>
   <div className="mt-3 space-y-2">{cast.map((c,i)=><div key={i} className="flex flex-wrap items-center gap-2 rounded border border-ink-700 p-2">
     <input aria-label="Name" value={c.name} maxLength={30} onChange={e=>person(i,{name:e.target.value})} className={small+" w-28"}/>
     <Pick name="Age" value={c.age} options={AGES} onChange={v=>person(i,{age:v})}/><Pick name="Hair" value={c.hair} options={HAIR} onChange={v=>person(i,{hair:v})}/><Pick name="On the head" value={c.extra} options={EXTRAS} onChange={v=>person(i,{extra:v})}/><Pick name="Clothes" value={c.outfit??"plain"} options={OUTFITS} onChange={v=>person(i,{outfit:v})}/>
     {([["skin","Skin"],["hairColour","Hair"],["top","Shirt"],["bottom","Trousers"]] as const).map(([k,n])=><label key={k} className="flex items-center gap-1 text-xs text-mist-500">{n}<input type="color" value={c[k]} onChange={e=>person(i,{[k]:e.target.value})} className="h-6 w-8 bg-transparent"/></label>)}
     <Pick name="Wings" value={String(c.wings??0)} options={WINGS as unknown as Record<string,string>} onChange={v=>person(i,{wings:Number(v)||undefined})}/>
     <label className="flex items-center gap-1 text-xs text-mist-300"><input type="checkbox" checked={!!c.halo} onChange={e=>person(i,{halo:e.target.checked||undefined})}/>Halo</label><label className="flex items-center gap-1 text-xs text-mist-300"><input type="checkbox" checked={!!c.cruel} onChange={e=>person(i,{cruel:e.target.checked||undefined})}/>Cruel god</label><label className="flex items-center gap-1 text-xs text-mist-300"><input type="checkbox" checked={!!c.cape} onChange={e=>person(i,{cape:e.target.checked?"#b01a22":undefined})}/>Cape</label>
     <button onClick={()=>keep(saveCharacter(c))} className="text-xs text-monitor underline">{saved.some(x=>x.name===c.name)?(same(saved.find(x=>x.name===c.name)!,c)?"Saved ✓":"Save changes"):"Save"}</button>
     <button onClick={()=>{setOwnCast(true);setCast(x=>x.filter((_,k)=>k!==i));}} className="ml-auto text-xs text-mist-500 hover:text-mist-100">Remove</button></div>)}
    {pet&&<div className="flex flex-wrap items-center gap-2 rounded border border-ink-700 p-2 text-xs text-mist-500"><span className="w-28 text-mist-100">{pet.name} (pet)</span><label className="flex items-center gap-1">Fur<input type="color" value={pet.fur} onChange={e=>{setOwnCast(true);setPet({...pet,fur:e.target.value});}} className="h-6 w-8 bg-transparent"/></label><label className="flex items-center gap-1">Collar<input type="color" value={pet.collar} onChange={e=>{setOwnCast(true);setPet({...pet,collar:e.target.value});}} className="h-6 w-8 bg-transparent"/></label><span>Pets always look like a puppy.</span><button onClick={()=>{setOwnCast(true);setPet(null);}} className="ml-auto hover:text-mist-100">Remove</button></div>}
    {!cast.length&&!pet&&<p className="text-sm text-mist-500">No characters found. Give someone a name in the story, or add one here.</p>}</div>
   <div className="mt-3 flex gap-4 text-xs text-monitor">{cast.length<MAX_CAST&&<button onClick={()=>{setOwnCast(true);setCast(c=>{let n=c.length+1;while(c.some(x=>x.name==="Character "+n))n++;return [...c,newCharacter("Character "+n,c.length)];});}}>+ add a character</button>}{!pet&&<button onClick={()=>{setOwnCast(true);setPet({name:"Puppy",fur:"#edb266",collar:"#2673f2"});}}>+ add a pet</button>}</div>
   <CastShelf saved={saved} used={cast.map(c=>c.name)} full={cast.length>=MAX_CAST} onAdd={c=>{setOwnCast(true);setCast(x=>[...x,c]);}} onForget={n=>keep(forgetCharacter(n))}/>
   <Tips of="cast"/>
  </section>

  <section className={card+" mt-5"}>
   <h2 className="text-lg font-semibold">4. Scenes</h2>
   <p className="mt-1 text-sm text-mist-500">These are guesses from your words. Change anything that looks wrong.</p>
   <ol className="mt-3 space-y-3">{story.lines.map((l,i)=>{const picture=pictures?.files[i];const old=pictures&&pictures.of!==signature;return <li key={i} className="flex gap-3 rounded border border-ink-700 p-3">
     {picture&&pictures!.files.length===story.lines.length&&<img src={fileUrl(picture)} alt={"Scene "+(i+1)} className={"h-32 rounded object-cover "+(old?"opacity-40":"")} title={old?"From before your last change":""}/>}
     <div className="min-w-0 flex-1"><p className="text-sm"><span className="mr-2 font-mono text-xs text-mist-500">{i+1}</span>{l.text}</p>
      <div className="mt-2 flex flex-wrap gap-2"><Pick name="Place" value={l.place} options={PLACES} onChange={v=>change(i,{place:v})}/><Pick name="Time and weather" value={l.time} options={TIMES} onChange={v=>change(i,{time:v})}/>
       {(l.who.length>0||l.pet)&&<><Pick name="Action" value={l.action} options={ACTIONS} onChange={v=>change(i,{action:v})}/><Pick name="Face" value={l.mood} options={MOODS} onChange={v=>change(i,{mood:v})}/><Pick name="In the hands" value={l.prop??"none"} options={{none:"Empty hands",...PROPS}} onChange={v=>change(i,{prop:v==="none"?null:v as StoryLine["prop"]})}/></>}</div>
      <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-xs text-mist-300">{cast.map(c=>{const on=l.who.some(n=>baseName(n)===c.name);return <label key={c.name} className="flex items-center gap-1"><input type="checkbox" checked={on} disabled={!on&&l.who.length>=3} onChange={()=>{const who=on?l.who.filter(n=>baseName(n)!==c.name):[...l.who,c.name];change(i,{who,action:!who.length&&!l.pet?"place":l.action==="place"?"stand":l.action});}}/>{c.name}</label>;})}
       {pet&&<label className="flex items-center gap-1"><input type="checkbox" checked={l.pet} onChange={()=>change(i,{pet:!l.pet,action:l.pet&&!l.who.length?"place":l.action==="place"?"stand":l.action})}/>{pet.name}</label>}
       {l.who.length>0&&<label className="flex items-center gap-1 text-tungsten"><input type="checkbox" checked={l.who.some(n=>n.endsWith(":zombie"))} onChange={e=>{const z=e.target.checked;change(i,{who:l.who.map(n=>baseName(n)+(z?":zombie":"")),action:z?"zombie":l.action==="zombie"?"stand":l.action,mood:z?"zombie":l.mood==="zombie"?"look":l.mood});}}/>Zombies</label>}
       <label className="flex items-center gap-1 text-tungsten"><input type="checkbox" checked={l.glow} onChange={()=>change(i,{glow:!l.glow})}/>Magic glow</label><label className="flex items-center gap-1 text-tungsten"><input type="checkbox" checked={l.memory} onChange={()=>change(i,{memory:!l.memory})}/>Memory (faded colours)</label></div>
      <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-mist-300">{(l.fx||[]).map(x=><button key={x} onClick={()=>change(i,{fx:(l.fx||[]).filter(y=>y!==x)})} title="Remove this effect" className="rounded bg-ink-800 px-2 py-1">{EFFECTS[x]?.label||x} ✕</button>)}
       <Pick name="Add an effect" value="" options={{"":"+ effect",...Object.fromEntries(effectsFor(l).filter(x=>!l.fx?.includes(x)).map(x=>[x,EFFECTS[x].label]))}} onChange={v=>v&&change(i,{fx:[...(l.fx||[]),v]})}/>
       {!l.who.length&&!!cast.length&&<Pick name="Storyteller in front" value={l.host||""} options={{"":"No storyteller in front",...Object.fromEntries(cast.map(c=>[c.name,c.name+" tells it in front"]))}} onChange={v=>change(i,{host:v||undefined})}/>}
       {PUBLIC.includes(l.place)&&l.crowd!==true&&<Pick name="People around" value={l.crowd==="people"&&!SQUARES.includes(l.place)?"notice":l.crowd==="people"||l.crowd==="notice"||l.crowd==="none"?l.crowd:"auto"} options={SQUARES.includes(l.place)?AROUND:{auto:AROUND.auto,notice:AROUND.notice,none:AROUND.none}} onChange={v=>change(i,{crowd:v==="auto"?undefined:v as "people"|"notice"|"none"})}/>}
       {l.place==="temple"&&<Pick name="Crowd" value={l.crowd==="kneel"||l.crowd==="rise"?l.crowd:"none"} options={{none:"No crowd",kneel:"Crowd kneels",rise:"Crowd stands up"}} onChange={v=>change(i,{crowd:v==="none"?undefined:v as "kneel"|"rise"})}/>}</div></div></li>;})}</ol>
   <Tips of="scenes"/>
  </section>

  <section className={card+" mt-5"}>
   <h2 className="text-lg font-semibold">5. Make it</h2>
   <div className="mt-3 grid gap-3 sm:grid-cols-2"><label className={label}>Quality<select value={quality} onChange={e=>setQuality(e.target.value)} className={input}>{QUALITIES.map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
    <label className={label}>Shape<select value={aspect} onChange={e=>setAspect(e.target.value)} className={input}><option value="vertical">Vertical (TikTok, Shorts, Reels)</option><option value="wide">Wide (YouTube)</option></select></label></div>
   <label className={label+" mt-3"}>Narrator<select value={voice} onChange={e=>setVoice(e.target.value)} className={input}>{Object.entries(ready?.voices||{}).map(([k,v])=><option key={k} value={k}>{v}</option>)}<option value="">No voice</option></select></label>
   {ready&&!Object.keys(ready.voices).length&&<p className="mt-1 text-xs text-tungsten">For a voice, turn on Piper under <a className="underline" href="/?tab=integrations">Studios &amp; integrations</a> and set the lively narrator folder or a voice model. STORY_VIDEOS.md has the steps.</p>}
   <label className={label+" mt-3"}>How fast the pictures change<select value={pace} onChange={e=>setPace(e.target.value as keyof typeof PACES)} className={input}>{Object.entries(PACES).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></label>
   <label className="mt-2 flex items-center gap-2 text-sm"><input type="checkbox" checked={captions} onChange={e=>setCaptions(e.target.checked)}/> Words on the video, one at a time</label>
   <label className="mt-2 flex items-center gap-2 text-sm"><input type="checkbox" checked={silent} onChange={e=>setSilent(e.target.checked)}/> No sound at all (to add your own voice and music later)</label>
   <label className={label+" mt-3"}>Scene for the cover picture<select value={story.lines[Number(coverAt)]?coverAt:""} onChange={e=>setCoverAt(e.target.value)} className={input}><option value="">Choose for me (scene {coverLine(story)+1})</option>{story.lines.map((l,i)=><option key={i} value={i}>{i+1}. {l.text.slice(0,70)}</option>)}</select></label>
   <label className="mt-2 flex items-center gap-2 text-sm"><input type="checkbox" checked={coverTitle} onChange={e=>setCoverTitle(e.target.checked)}/> Put the title on the cover picture</label>
   <label className="mt-2 flex items-center gap-2 text-sm"><input type="checkbox" checked={music&&!silent} disabled={silent} onChange={e=>setMusic(e.target.checked)}/> Background music made by BlockTales (leave off to add your own in TikTok or CapCut)</label>
   <div className="mt-5 flex flex-wrap gap-3"><button disabled={blocked} onClick={()=>make(false)} className={primary}>Make my video</button><button disabled={blocked} onClick={()=>make(true)} className="rounded border border-monitor px-5 py-3 text-sm text-monitor disabled:opacity-40">Preview the pictures first</button></div>
   <p className="mt-2 text-xs text-mist-500">The video takes roughly {time(seconds*FPS[quality]*SPEED[quality])} on a 4-core PC without a graphics card; a good graphics card is usually faster. The pictures take a minute or two. Keep BlockTales running until it is done.</p>
   {message&&<p role="alert" className="mt-4 rounded border border-tungsten p-3 text-sm">{message}</p>}
   {job&&<div role="status" className="mt-5 rounded border border-ink-600 bg-ink-800 p-4 text-sm">
     <p className="font-semibold">{job.status==="succeeded"?(video?"Your video is ready":"Pictures ready: see the scenes above"):job.status==="failed"?"It stopped":job.status==="cancelled"?"Cancelled":"Working…"}</p>
     {running&&<><p className="mt-1 text-mist-300">{lastLog||"Starting…"}</p><button onClick={cancel} className="mt-3 text-xs text-tungsten underline">Stop</button></>}
     {job.error&&<p className="mt-1 break-words text-tungsten">{job.error}</p>}
     {video&&<><video controls src={fileUrl(video)} className="mt-3 max-h-[70vh] rounded"/><p className="mt-2 break-all text-xs text-mist-500"><a href={fileUrl(video)} download="story-video.mp4" className="text-monitor underline">Download</a> · saved at {video}</p></>}
    </div>}
  </section>
  <PostStep story={story} title={title} cover={job?.outputs?.cover?.[0]}/></>}
 </PageShell>;
}
