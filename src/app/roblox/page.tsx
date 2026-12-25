"use client";
import { useState } from "react";
import { PageShell, Notice, QualitySelect, card, input, label, primary, useJobLauncher } from "@/components/ui";
import { parseDialogue } from "@/lib/script";

type Char={name:string;x:number;z:number};
export default function RobloxPage(){
 const [scene,setScene]=useState("Scene1"),[chars,setChars]=useState<Char[]>([{name:"Rook",x:-3,z:0},{name:"Mara",x:3,z:0}]);
 const [cam,setCam]=useState({x:0,y:6,z:-14}),[script,setScript]=useState("Rook: Where were you last night?\nMara: Out. Looking for the same thing you are.");
 const [withAudio,setWithAudio]=useState(true),[quality,setQuality]=useState("standard");
 const job=useJobLauncher();const dialogue=parseDialogue(script);
 const setChar=(i:number,patch:Partial<Char>)=>setChars(cs=>cs.map((c,k)=>k===i?{...c,...patch}:c));
 async function go(){
  const steps:{action:string;title:string;params:Record<string,unknown>}[]=[{action:"roblox.stageScene",title:"Stage "+scene+" in Roblox Studio",params:{sceneName:scene,
   characters:chars.filter(c=>c.name.trim()).map(c=>({name:c.name,position:[c.x,3,c.z]})),camera:{position:[cam.x,cam.y,cam.z],lookAt:[0,3,0]},dialogue}}];
  if(withAudio&&dialogue.length){steps.push({action:"tts.lines",title:"Voice "+dialogue.length+" lines",params:{lines:dialogue}});steps.push({action:"audio.assemble",title:"Dialogue track + subtitles",params:{gapSeconds:0.5}});}
  await job.launch({mode:"roblox",quality,summary:"Roblox story scene "+scene,prompt:script,steps});
 }
 return <PageShell kicker="Roblox mode / Studio MCP + Piper + FFmpeg" title="Roblox story scene" intro="Stages a scene in your open Roblox Studio place through its MCP server: a folder per scene, your characters moved into position (placeholder R15 rigs are created for missing names), a camera marker and the dialogue stored as ordered values. Then Piper voices the lines and FFmpeg builds the dialogue track. Recording is manual: capture Studio with OBS or Xbox Game Bar, then use the Audio page to combine it.">
  <section className={card+" mt-7"}>
   <div className="grid gap-3 sm:grid-cols-2"><label className={label}>Scene name<input value={scene} onChange={e=>setScene(e.target.value)} className={input}/></label><QualitySelect value={quality} onChange={setQuality}/></div>
   <h2 className="mt-5 text-sm font-semibold">Characters (studs)</h2>
   {chars.map((c,i)=><div key={i} className="mt-2 grid grid-cols-[1fr_90px_90px_auto] gap-2"><input value={c.name} onChange={e=>setChar(i,{name:e.target.value})} placeholder="Model name in workspace" className={input}/><input type="number" value={c.x} onChange={e=>setChar(i,{x:Number(e.target.value)})} className={input} aria-label="X"/><input type="number" value={c.z} onChange={e=>setChar(i,{z:Number(e.target.value)})} className={input} aria-label="Z"/><button onClick={()=>setChars(cs=>cs.filter((_,k)=>k!==i))} className="text-xs text-mist-500">remove</button></div>)}
   <button onClick={()=>setChars(cs=>[...cs,{name:"",x:0,z:3}])} className="mt-2 text-xs text-monitor">+ add character</button>
   <h2 className="mt-5 text-sm font-semibold">Camera position (looks at the scene centre)</h2>
   <div className="mt-2 grid grid-cols-3 gap-2">{(["x","y","z"] as const).map(k=><label key={k} className={label}>{k.toUpperCase()}<input type="number" value={cam[k]} onChange={e=>setCam(c=>({...c,[k]:Number(e.target.value)}))} className={input}/></label>)}</div>
   <label className={label+" mt-5"}>Dialogue (Speaker: line)<textarea rows={6} value={script} onChange={e=>setScript(e.target.value)} className={input+" font-mono"}/></label>
   <label className="mt-3 flex items-center gap-2 text-sm"><input type="checkbox" checked={withAudio} onChange={e=>setWithAudio(e.target.checked)}/> Also voice the dialogue with Piper and build the dialogue track</label>
   <button disabled={job.busy} onClick={go} className={primary+" mt-5"}>Queue Roblox scene job</button>
   <p className="mt-2 text-xs text-mist-500">Staging changes your open place, so that step always waits for your approval. New placeholders, the camera marker and the dialogue go in the folder BlockTales_{scene}; your existing models are only moved, never re-parented or deleted.</p>
   <Notice text={job.message}/>
  </section>
  <GameAnimations/>
 </PageShell>;
}

/** Blender actions -> Roblox animations a game can play. */
function GameAnimations(){
 const [source,setSource]=useState(""),[toStudio,setToStudio]=useState(false),[forPlayers,setForPlayers]=useState(false);
 const job=useJobLauncher();
 async function go(){
  const steps:{action:string;title:string;params:Record<string,unknown>}[]=[{action:"animation.export",title:source.trim()?"Export my Blender animations":"Make the starter animation pack",params:{source:source.trim()}}];
  if(toStudio)steps.push({action:"roblox.importAnimations",title:"Import the animations into Roblox Studio",params:{useForPlayers:forPlayers}});
  await job.launch({mode:"roblox",quality:"draft",summary:"Game animations from Blender",prompt:source.trim()||"Starter animation pack",steps});
 }
 return <section className={card+" mt-7"}>
  <h2 className="text-lg font-semibold">Game animations</h2>
  <p className="mt-1 text-sm text-mist-500">Turns Blender actions on an R15 rig into Roblox animations your game can play.</p>
  <label className={label+" mt-4"}>Blender file (leave empty for the starter pack: Idle, Walk, Run, Jump, Fall, Wave, Talk, Cheer, Punch)<input value={source} onChange={e=>setSource(e.target.value)} placeholder="C:\MyGame\hero.blend" className={input}/></label>
  <label className="mt-3 flex items-center gap-2 text-sm"><input type="checkbox" checked={toStudio} onChange={e=>setToStudio(e.target.checked)}/> Import into the open Roblox Studio place (needs Roblox Studio MCP)</label>
  {toStudio&&<label className="mt-2 flex items-center gap-2 text-sm"><input type="checkbox" checked={forPlayers} onChange={e=>setForPlayers(e.target.checked)}/> Players idle, walk, run, jump and fall with them</label>}
  <button disabled={job.busy} onClick={go} className={primary+" mt-5"}>Queue animation export</button>
  <p className="mt-2 text-xs text-mist-500">Always writes final/roblox/BlockTalesAnimations.rbxmx to the job folder. By hand: right-click ReplicatedStorage in Studio, Insert from File.</p>
  <Notice text={job.message}/>
 </section>;
}
