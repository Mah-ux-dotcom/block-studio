"use client";
import { useEffect, useState } from "react";
import { PageShell, Notice, QualitySelect, card, fileUrl, input, label, primary, useJobLauncher } from "@/components/ui";

interface SetRow{id:string;name:string;aliases:string[];interior:boolean;preview:string|null;triangles?:number;size?:number[];source?:string}

export default function ScenesPage(){
 const [preset,setPreset]=useState("street"),[tod,setTod]=useState("day"),[angles,setAngles]=useState("0, 45, 90"),[mode,setMode]=useState("custom"),[quality,setQuality]=useState("standard");
 const job=useJobLauncher();
 const imp=useJobLauncher();
 const [sets,setSets]=useState<SetRow[]>([]);
 const [src,setSrc]=useState(""),[setName,setSetName]=useState(""),[aliases,setAliases]=useState(""),[inside,setInside]=useState("");
 useEffect(()=>{fetch("/api/sets").then(r=>r.json()).then(d=>setSets(d.sets||[])).catch(()=>undefined);},[]);
 async function importSet(){await imp.launch({mode:"custom",quality:"draft",summary:"Import background "+(setName||src),
  steps:[{action:"set.import",title:"Import "+(setName||"background")+" as a set",params:{source:src,name:setName,aliases,...(inside?{interior:inside}:{})}}]});}
 const list=angles.split(/[ ,]+/).map(Number).filter(n=>Number.isFinite(n)).slice(0,12);
 async function go(){await job.launch({mode,quality,summary:preset+" background ("+tod+")",steps:[{action:"scene.render",title:"Render "+preset+" background, "+list.length+" angles",params:{preset,timeOfDay:tod,angles:list}}]});}
 return <PageShell kicker="Blender / environments" title="Backgrounds" intro="Generates a furnished location: a street with shopfronts, cars, trees and lamps; a park; or an interior (bedroom, living room, kitchen, classroom, office, cafe, shop, school hallway) with furniture and props, textured with procedural brick, wood, tile and fabric. Lights it for the time of day and renders each camera angle. Manga and manhwa modes add line art. The .blend is saved so you can dress the set further by hand. To put characters in a location, use the one-prompt director on the Production Desk.">
  <section className={card+" mt-7"}>
   <div className="grid gap-3 sm:grid-cols-3">
    <label className={label}>Preset<select value={preset} onChange={e=>setPreset(e.target.value)} className={input}>{["street","park","bedroom","living_room","kitchen","classroom","office","cafe","shop","hallway"].map(p=><option key={p}>{p}</option>)}</select></label>
    <label className={label}>Time of day<select value={tod} onChange={e=>setTod(e.target.value)} className={input}>{["day","dusk","night"].map(p=><option key={p}>{p}</option>)}</select></label>
    <label className={label}>Camera angles (degrees)<input value={angles} onChange={e=>setAngles(e.target.value)} className={input}/></label>
    <label className={label}>Workspace mode<select value={mode} onChange={e=>setMode(e.target.value)} className={input}>{["custom","roblox","manga","manhwa"].map(p=><option key={p}>{p}</option>)}</select></label>
    <QualitySelect value={quality} onChange={setQuality}/>
   </div>
   <button disabled={job.busy||!list.length} onClick={go} className={primary+" mt-5"}>Queue background render</button>
   <Notice text={job.message}/>
  </section>
  <section className={card+" mt-7"}>
   <h2 className="text-lg font-semibold">Import a downloaded background</h2>
   <p className="mt-1 text-sm leading-6 text-mist-500">Use a ready-made scene from an asset site (a furnished apartment, a school, a street) instead of a generated one. Paste a <b>Sketchfab</b> model link (needs your API token under Studios &amp; integrations → Blender), a <b>Poly Haven</b> model link, a direct download link, or the path of a file you saved: .blend (e.g. from BlenderKit), .glb/.gltf, .fbx, .obj, .usd, or a .zip of one. Blender converts its units, finds the floor, places where characters can stand and a clear camera, and renders a preview. Then name it in a prompt ("they talk in Mara's apartment") and the director shoots the scene there, with line art and the comic styles. Check each site's licence (Sketchfab models are often CC-BY: credit the author).</p>
   <div className="mt-4 grid gap-3 sm:grid-cols-2">
    <label className={label+" sm:col-span-2"}>File, folder or link<input value={src} onChange={e=>setSrc(e.target.value)} placeholder="C:\\Downloads\\apartment.zip  or  https://sketchfab.com/3d-models/..." className={input}/></label>
    <label className={label}>Name used in prompts<input value={setName} onChange={e=>setSetName(e.target.value)} placeholder="Mara's apartment" className={input}/></label>
    <label className={label}>Other words for it (comma separated)<input value={aliases} onChange={e=>setAliases(e.target.value)} placeholder="apartment, flat" className={input}/></label>
    <label className={label}>Indoors?<select value={inside} onChange={e=>setInside(e.target.value)} className={input}><option value="">detect</option><option value="yes">yes</option><option value="no">no</option></select></label>
   </div>
   <button disabled={imp.busy||!src.trim()} onClick={importSet} className={primary+" mt-5"}>Queue import</button>
   <Notice text={imp.message}/>
   {sets.length>0&&<div className="mt-6 grid gap-4 sm:grid-cols-2">{sets.map(s=><div key={s.id} className="rounded border border-ink-700 p-3">
    {s.preview&&<img src={fileUrl(s.preview)} alt={"Preview of "+s.name} className="w-full rounded"/>}
    <p className="mt-2 font-semibold">{s.name}</p>
    <p className="text-xs text-mist-500">id {s.id} · {s.interior?"indoors":"outdoors"}{s.size?" · "+s.size.join(" × ")+" m":""}{s.triangles?" · "+s.triangles.toLocaleString()+" triangles":""}{s.aliases.length?" · also: "+s.aliases.join(", "):""}</p>
   </div>)}</div>}
  </section>
 </PageShell>;
}
