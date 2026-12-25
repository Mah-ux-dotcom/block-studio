"use client";
import { useEffect, useState } from "react";
import { PageShell, Notice, QualitySelect, card, input, label, primary, useJobLauncher } from "@/components/ui";

type Panel={shot:string;yaw:number;angle:string};
const SHOTS=["wide","medium","close"],ANGLES=["eye","low","high"];
export default function MangaPage(){
 const [characters,setCharacters]=useState<{id:string;name:string}[]>([]),[characterId,setCharacterId]=useState("");
 const [mode,setMode]=useState("manga"),[quality,setQuality]=useState("standard");
 const [panels,setPanels]=useState<Panel[]>([{shot:"wide",yaw:0,angle:"eye"},{shot:"medium",yaw:-30,angle:"low"},{shot:"close",yaw:15,angle:"eye"},{shot:"medium",yaw:40,angle:"high"}]);
 const [assemble,setAssemble]=useState(true),[clip,setClip]=useState(true),[procreate,setProcreate]=useState(false),[krita,setKrita]=useState(false),[build,setBuild]=useState(false),[publish,setPublish]=useState(true);
 const compose=clip||procreate||krita||publish;
 const job=useJobLauncher();
 useEffect(()=>{fetch("/api/characters").then(r=>r.json()).then(d=>{setCharacters(d.characters||[]);if(d.characters?.[0])setCharacterId(d.characters[0].id);});},[]);
 const setPanel=(i:number,p:Partial<Panel>)=>setPanels(ps=>ps.map((x,k)=>k===i?{...x,...p}:x));
 async function go(){
  const steps:{action:string;title:string;params:Record<string,unknown>;requiresApproval?:boolean}[]=[];
  if(build)steps.push({action:"character.build",title:"Build character first",params:{characterId}});
  steps.push({action:"panels.render",title:"Render "+panels.length+" panels (lines + tone)",params:{characterId,panels}});
  if(assemble&&!compose)steps.push({action:"pages.assemble",title:mode==="manhwa"?"Assemble vertical strip":"Assemble pages",params:{layout:mode}});
  // layered pages: what Krita finishes, Clip Studio and Procreate open, and publishing slices
  if(compose)steps.push({action:"pages.compose",title:mode==="manhwa"?"Compose layered strips in Blender":"Compose layered pages in Blender",params:{layout:mode}});
  if(krita)steps.push({action:"krita.compose",title:"Finish the pages in Krita",params:{}});
  if(clip)steps.push({action:"handoff.prepare",title:"Prepare Clip Studio Paint handoff",params:{launch:false}});
  if(procreate)steps.push({action:"procreate.export",title:"Send to Procreate (layered PSD)",params:{}});
  if(publish)steps.push({action:"publish.export",title:clip||procreate?"Publish: approve when your drawings are in the finished folder, or right away without them":"Export publish-ready files",params:{waitForArtist:clip||procreate},requiresApproval:clip||procreate});
  await job.launch({mode,quality,summary:(mode==="manhwa"?"Manhwa":"Manga")+" panels for "+(characters.find(c=>c.id===characterId)?.name||"character"),steps});
 }
 return <PageShell kicker="Manga / Manhwa mode / Blender + FFmpeg + Clip Studio / Procreate / Krita" title="Panels and pages" intro="Frames a built character in Blender for each panel and renders three layers: Freestyle line art (transparent), a grey tone layer and a preview. FFmpeg lays them out as manga pages or a manhwa vertical strip. Then either a Clip Studio Paint handoff folder (layers + canvas spec + import guide), layered PSDs for Procreate on your iPad, or layered Krita documents through the BlockTales Krita plugin. Build the character on the Characters page first, or tick “build first”.">
  <section className={card+" mt-7"}>
   <div className="grid gap-3 sm:grid-cols-3">
    <label className={label}>Character<select value={characterId} onChange={e=>setCharacterId(e.target.value)} className={input}>{characters.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}{!characters.length&&<option value="">No saved characters — create one first</option>}</select></label>
    <label className={label}>Format<select value={mode} onChange={e=>setMode(e.target.value)} className={input}><option value="manga">Manga (pages)</option><option value="manhwa">Manhwa (vertical strip)</option></select></label>
    <QualitySelect value={quality} onChange={setQuality}/>
   </div>
   <h2 className="mt-5 text-sm font-semibold">Panels</h2>
   {panels.map((p,i)=><div key={i} className="mt-2 grid grid-cols-[40px_1fr_1fr_100px_auto] items-center gap-2"><span className="font-mono text-xs text-monitor">{String(i+1).padStart(2,"0")}</span>
    <select value={p.shot} onChange={e=>setPanel(i,{shot:e.target.value})} className={input}>{SHOTS.map(s=><option key={s}>{s}</option>)}</select>
    <select value={p.angle} onChange={e=>setPanel(i,{angle:e.target.value})} className={input}>{ANGLES.map(s=><option key={s} value={s}>{s} angle</option>)}</select>
    <input type="number" value={p.yaw} onChange={e=>setPanel(i,{yaw:Number(e.target.value)})} className={input} aria-label="Turn in degrees" title="Camera turn around the character (degrees)"/>
    <button onClick={()=>setPanels(ps=>ps.filter((_,k)=>k!==i))} className="text-xs text-mist-500">remove</button></div>)}
   <button onClick={()=>setPanels(ps=>[...ps,{shot:"medium",yaw:0,angle:"eye"}])} className="mt-2 text-xs text-monitor">+ add panel</button>
   <div className="mt-5 space-y-2 text-sm">
    {([["Build the character first (if not built yet)",build,setBuild],["Quick page layout with FFmpeg (only when nothing below is ticked)",assemble,setAssemble],["Prepare a Clip Studio Paint handoff folder",clip,setClip],["Send layered pages to Procreate on your iPad",procreate,setProcreate],["Finish the pages in Krita first, so Clip Studio and Procreate get its colours",krita,setKrita],["Export publish-ready files (WEBTOON slices or full pages)",publish,setPublish]] as const).map(([t,v,set])=><label key={t} className="flex items-center gap-2"><input type="checkbox" checked={v} onChange={e=>set(e.target.checked)}/> {t}</label>)}
   </div>
   <button disabled={job.busy||!characterId||!panels.length} onClick={go} className={primary+" mt-5"}>Queue panel job</button>
   <Notice text={job.message}/>
  </section>
 </PageShell>;
}
