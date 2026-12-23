"use client";
import { useState } from "react";
import { PageShell, Notice, QualitySelect, card, input, label, primary, useJobLauncher } from "@/components/ui";

export default function ScenesPage(){
 const [preset,setPreset]=useState("street"),[tod,setTod]=useState("day"),[angles,setAngles]=useState("0, 45, 90"),[mode,setMode]=useState("custom"),[quality,setQuality]=useState("standard");
 const job=useJobLauncher();
 const list=angles.split(/[ ,]+/).map(Number).filter(n=>Number.isFinite(n)).slice(0,12);
 async function go(){await job.launch({mode,quality,summary:preset+" background ("+tod+")",steps:[{action:"scene.render",title:"Render "+preset+" background, "+list.length+" angles",params:{preset,timeOfDay:tod,angles:list}}]});}
 return <PageShell kicker="Blender / environments" title="Backgrounds" intro="Generates a furnished location: a toy suburb with houses, fences and gardens; a street with shopfronts, cars, trees and lamps; a park; or an interior (bedroom, living room, kitchen, classroom, office, cafe, shop, school hallway) with furniture and props, textured with procedural brick, wood, tile and fabric. Lights it for the time of day and renders each camera angle. Manga and manhwa modes add line art. The .blend is saved so you can dress the set further by hand. To put characters in a location, use the one-prompt director on the Production Desk.">
  <section className={card+" mt-7"}>
   <div className="grid gap-3 sm:grid-cols-3">
    <label className={label}>Preset<select value={preset} onChange={e=>setPreset(e.target.value)} className={input}>{["neighborhood","street","park","bedroom","living_room","kitchen","classroom","office","cafe","shop","hallway"].map(p=><option key={p}>{p}</option>)}</select></label>
    <label className={label}>Time of day<select value={tod} onChange={e=>setTod(e.target.value)} className={input}>{["day","dusk","night"].map(p=><option key={p}>{p}</option>)}</select></label>
    <label className={label}>Camera angles (degrees)<input value={angles} onChange={e=>setAngles(e.target.value)} className={input}/></label>
    <label className={label}>Workspace mode<select value={mode} onChange={e=>setMode(e.target.value)} className={input}>{["custom","roblox","manga","manhwa"].map(p=><option key={p}>{p}</option>)}</select></label>
    <QualitySelect value={quality} onChange={setQuality}/>
   </div>
   <button disabled={job.busy||!list.length} onClick={go} className={primary+" mt-5"}>Queue background render</button>
   <Notice text={job.message}/>
  </section>
 </PageShell>;
}
