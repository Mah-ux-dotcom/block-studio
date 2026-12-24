/**
 * krita.drawings: bring the artist's own drawings into the pages.
 *
 * scene.render leaves one layered PSD per panel in <job>/drawings: light background lines and posed
 * mannequins (layers called GUIDE ...) under two empty layers, Colour and Line art. The artist draws in
 * Clip Studio Paint or Krita and saves over the file (or saves panel-NN.png / panel-NN.kra next to it).
 * Krita then exports everything that is not a GUIDE layer. Nothing here draws or changes a character.
 */
import fs from "node:fs/promises";
import path from "node:path";
import { ensureDir, exists, readJson, writeJson } from "../jobs/workspace";
import { WaitForUser } from "../jobs/waitForUser";
import { tail } from "./proc";
import type { DriverContext } from "../jobs/worker";
import type { PanelEntry } from "./blenderDriver";

type RunKrita=(context:DriverContext,script:string,request:string,label:string)=>Promise<{code:number|null;stdout:string;stderr:string}>;

/** Go on when every panel is drawn, or when the user approves again without adding to an incomplete set. */
export function drawingStatus(needed:number[],drawn:number[],askedBefore:number[]|null){
 const missing=needed.filter(n=>!drawn.includes(n));
 return {missing,go:!missing.length||(drawn.length>0&&!!askedBefore&&askedBefore.join()===missing.join())};
}

export async function importDrawings(context:DriverContext,runKrita:RunKrita){
 const manifest=path.join(context.workspace,"panels","panels.json");
 if(!await exists(manifest))throw new Error("krita.drawings needs the panels first: run scene.render in manga or manhwa mode.");
 const doc=await readJson<{panels:PanelEntry[]}>(manifest);
 const needed=doc.panels.filter(p=>p.drawing);
 if(!needed.length){await context.log("No panel in this job has a character to draw.");return;}
 const dir=await ensureDir(path.join(context.workspace,"drawings"));
 const out=await ensureDir(path.join(context.workspace,"panels","characters"));
 const jobs:{index:number;source:string;output:string}[]=[];
 for(const p of needed){
  const base=path.join(dir,"panel-"+String(p.index).padStart(2,"0"));
  let source="",newest=-1; // the file saved last wins
  for(const ext of [".psd",".kra",".png"])if(await exists(base+ext)){const t=(await fs.stat(base+ext)).mtimeMs;if(t>newest){newest=t;source=base+ext;}}
  if(source)jobs.push({index:p.index,source,output:path.join(out,"panel-"+String(p.index).padStart(2,"0")+".png")});
 }
 const drawn:number[]=[];
 if(jobs.length){
  const req=path.join(out,"krita-drawings-request.json"),resPath=path.join(out,"krita-drawings-result.json");
  await writeJson(req,{panels:jobs});await fs.rm(resPath,{force:true});
  const r=await runKrita(context,"kritarunner_drawings",req,"Reading your drawings");
  if(!await exists(resPath))throw new Error("kritarunner exited ("+r.code+") without a result. Output: "+tail(r.stdout+r.stderr));
  const res=await readJson<{ok:boolean;error?:string;panels?:{index:number;drawn:boolean}[]}>(resPath);
  if(!res.ok)throw new Error("Krita reported an error: "+res.error);
  for(const p of res.panels||[])if(p.drawn)drawn.push(p.index);
 }
 const askedPath=path.join(out,"asked.json");
 const st=drawingStatus(needed.map(p=>p.index),drawn,await exists(askedPath)?await readJson<number[]>(askedPath):null);
 if(!st.go){
  await writeJson(askedPath,st.missing);
  throw new WaitForUser((drawn.length?"Your drawings for panel(s) "+drawn.join(", ")+" are in. Still empty: "+st.missing.join(", ")+". ":"Nothing is drawn yet. ")
   +"Draw on the Line art and Colour layers of the files in "+dir+", save, and approve this step again."+(drawn.length?" To leave the empty panels without characters, approve again without changing anything.":""));
 }
 if(st.missing.length)await context.log("Going on without a drawing in panel(s) "+st.missing.join(", ")+".","warn");
 for(const p of doc.panels)if(drawn.includes(p.index))p.characters=jobs.find(j=>j.index===p.index)!.output;
 await writeJson(manifest,doc);
 await context.addOutputs("drawings",jobs.filter(j=>drawn.includes(j.index)).map(j=>j.output));
 await context.log("Your drawings are in "+drawn.length+" panel(s).");
}
