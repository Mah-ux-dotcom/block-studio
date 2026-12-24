"use client";
import { useEffect, useState } from "react";
import { PageShell, Notice, QualitySelect, card, input, label, primary, useJobLauncher } from "@/components/ui";

import { POSES } from "@/lib/comicPoses";
import { GENRES } from "@/lib/orchestrator/storyReader";

type Panel={shot:string;yaw:number;angle:string;pose:string};
const PLACES=["street","park","bedroom","living_room","kitchen","classroom","office","cafe","shop","hallway","alley"],TIMES=["day","dusk","night"];
const SHOTS=["wide","medium","close"],ANGLES=["eye","low","high"];
export default function MangaPage(){
 const [characters,setCharacters]=useState<{id:string;name:string}[]>([]),[characterId,setCharacterId]=useState("");
 const [mode,setMode]=useState("manga"),[quality,setQuality]=useState("standard");
 const [panels,setPanels]=useState<Panel[]>([{shot:"wide",yaw:0,angle:"eye",pose:"relaxed"},{shot:"medium",yaw:-30,angle:"low",pose:"relaxed"},{shot:"close",yaw:15,angle:"eye",pose:"relaxed"},{shot:"medium",yaw:40,angle:"high",pose:"relaxed"}]);
 const [assemble,setAssemble]=useState(true),[clip,setClip]=useState(true),[krita,setKrita]=useState(true);
 const [place,setPlace]=useState("street"),[timeOfDay,setTimeOfDay]=useState("day"),[genre,setGenre]=useState("drama"),[tension,setTension]=useState(5);
 const job=useJobLauncher();
 useEffect(()=>{fetch("/api/characters").then(r=>r.json()).then(d=>{setCharacters(d.characters||[]);if(d.characters?.[0])setCharacterId(d.characters[0].id);});},[]);
 const setPanel=(i:number,p:Partial<Panel>)=>setPanels(ps=>ps.map((x,k)=>k===i?{...x,...p}:x));
 async function go(){
  const steps:{action:string;title:string;params:Record<string,unknown>}[]=[];
  const name=characters.find(c=>c.id===characterId)?.name||"Character";const cast=[{characterId,name}];
  steps.push({action:"scene.render",title:"Make "+panels.length+" background(s) and mannequin guide(s) in Blender: "+place.replace("_"," "),params:{preset:place,timeOfDay,angles:[],characters:cast,shots:panels.map(({pose,...p})=>({...p,target:0,look:{genre,emotion:"calm",tension:tension/10},poses:{[name]:pose}}))}});
  steps.push({action:"krita.drawings",title:"Your turn: draw "+name+" over the mannequins, save the files, then approve",params:{}});
  if(assemble)steps.push({action:"pages.compose",title:mode==="manhwa"?"Compose the vertical strip":"Compose the pages",params:{layout:mode}});
  if(krita)steps.push({action:"krita.compose",title:"Finish the pages in Krita",params:{}});
  if(clip)steps.push({action:"handoff.prepare",title:"Prepare Clip Studio Paint pages",params:{launch:false}});
  await job.launch({mode,quality,summary:(mode==="manhwa"?"Manhwa":"Manga")+" panels for "+(characters.find(c=>c.id===characterId)?.name||"character"),steps});
 }
 return <PageShell kicker="Manga / Manhwa mode / Blender backgrounds + your drawings + Clip Studio / Krita" title="Panels and pages" intro="Blender makes the background of each panel in weighted line art and stands a posed mannequin in it. You get one layered file per panel, with light guides and empty Line art and Colour layers. Draw your character in Clip Studio Paint or Krita, save, and approve the job: your drawings go into the finished pages with frames, balloons and lettering.">
  <section className={card+" mt-7"}>
   <div className="grid gap-3 sm:grid-cols-3">
    <label className={label}>Character<select value={characterId} onChange={e=>setCharacterId(e.target.value)} className={input}>{characters.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}{!characters.length&&<option value="">No saved characters — create one first</option>}</select></label>
    <label className={label}>Format<select value={mode} onChange={e=>setMode(e.target.value)} className={input}><option value="manga">Manga (pages)</option><option value="manhwa">Manhwa (vertical strip)</option></select></label>
    <QualitySelect value={quality} onChange={setQuality}/>
   </div>
   <div className="mt-3 grid gap-3 sm:grid-cols-3">
    <label className={label}>Place<select value={place} onChange={e=>setPlace(e.target.value)} className={input}>{PLACES.map(x=><option key={x} value={x}>{x.replace("_"," ")}</option>)}</select></label>
    <label className={label}>Time of day<select value={timeOfDay} onChange={e=>setTimeOfDay(e.target.value)} className={input}>{TIMES.map(x=><option key={x}>{x}</option>)}</select></label>
    <label className={label}>Genre look<select value={genre} onChange={e=>setGenre(e.target.value)} className={input}>{GENRES.map(x=><option key={x} value={x}>{x.replace(/_/g," ")}</option>)}</select></label>
    <label className={label}>Tension: {tension} of 10<input type="range" min={0} max={10} value={tension} onChange={e=>setTension(Number(e.target.value))} className="mt-3 block w-full"/></label>
   </div>
   <h2 className="mt-5 text-sm font-semibold">Panels</h2>
   {panels.map((p,i)=><div key={i} className="mt-2 grid grid-cols-[40px_1fr_1fr_1fr_100px_auto] items-center gap-2"><span className="font-mono text-xs text-monitor">{String(i+1).padStart(2,"0")}</span>
    <select value={p.shot} onChange={e=>setPanel(i,{shot:e.target.value})} className={input}>{SHOTS.map(s=><option key={s}>{s}</option>)}</select>
    <select value={p.angle} onChange={e=>setPanel(i,{angle:e.target.value})} className={input}>{ANGLES.map(s=><option key={s} value={s}>{s} angle</option>)}</select>
    <select value={p.pose} onChange={e=>setPanel(i,{pose:e.target.value})} className={input} aria-label="Mannequin pose">{POSES.map(s=><option key={s}>{s}</option>)}</select>
    <input type="number" value={p.yaw} onChange={e=>setPanel(i,{yaw:Number(e.target.value)})} className={input} aria-label="Turn in degrees" title="Camera turn around the character (degrees)"/>
    <button onClick={()=>setPanels(ps=>ps.filter((_,k)=>k!==i))} className="text-xs text-mist-500">remove</button></div>)}
   <button onClick={()=>setPanels(ps=>[...ps,{shot:"medium",yaw:0,angle:"eye",pose:"relaxed"}])} className="mt-2 text-xs text-monitor">+ add panel</button>
   <div className="mt-5 space-y-2 text-sm">
    {([["Compose the pages / strip",assemble,setAssemble],["Prepare layered Clip Studio Paint pages",clip,setClip],["Finish the pages in Krita",krita,setKrita]] as const).map(([t,v,set])=><label key={t} className="flex items-center gap-2"><input type="checkbox" checked={v} onChange={e=>set(e.target.checked)}/> {t}</label>)}
   </div>
   <button disabled={job.busy||!characterId||!panels.length} onClick={go} className={primary+" mt-5"}>Queue panel job</button>
   <Notice text={job.message}/>
  </section>
 </PageShell>;
}
