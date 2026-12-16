import fs from "node:fs/promises";
import path from "node:path";
import type { CharacterSpec } from "./characterSpec";

/**
 * Converts an MPFB2 probe report (blender/character_engine.py, probe mode) into an
 * asset catalog, and checks a CharacterSpec against it so missing assets are
 * reported rather than silently substituted.
 *
 * Asset-name matching is keyword based. It has only been tested against a fixture
 * report, NOT a real MakeHuman system-assets install.
 */
export interface ProbeCatalog {
 jobId: string; reportPath: string; probedAt: string; blenderVersion: string;
 mpfbEnabled: boolean; enabledModules: string[]; counts: Record<string, number>;
 categories: Record<string, string[]>; truncated: string[]; warnings: string[];
}
export type RequirementStatus = "available" | "approximate" | "missing" | "not_needed";
export interface AssetRequirement { need: string; category: string; status: RequirementStatus; candidates: string[]; note?: string; }

const DATA_ROOT=()=>path.resolve(process.env.BLOCKTALES_DATA_DIR||path.join(process.cwd(),"data"));
export const probesDir=()=>path.join(DATA_ROOT(),"characters","probes");

type RawReport={stages?:Array<{name?:string;status?:string;details?:Record<string,unknown>}>};
export function catalogFromReport(report:RawReport,meta:{jobId:string;reportPath:string;probedAt:string}):ProbeCatalog|null{
 const details=report.stages?.find(s=>s.name==="probe")?.details as Record<string,any>|undefined;
 if(!details)return null;
 const raw=(details.asset_scan?.categories??{}) as Record<string,Array<{name?:string}>>;
 const categories:Record<string,string[]>={};
 for(const [cat,items] of Object.entries(raw)){if(Array.isArray(items))categories[cat]=Array.from(new Set(items.map(i=>String(i?.name??"")).filter(Boolean)));}
 const counts=Object.fromEntries(Object.entries(categories).map(([k,v])=>[k,v.length]));
 return {...meta,blenderVersion:String(details.blender_version??"unknown"),mpfbEnabled:details.ok===true,
  enabledModules:Array.isArray(details.enabled_modules)?details.enabled_modules.map(String):[],counts,categories,
  truncated:Array.isArray(details.asset_scan?.truncated)?details.asset_scan.truncated.map(String):[],
  warnings:Array.isArray(details.warnings)?details.warnings.map(String):[]};
}

/** Newest probe report on disk, or null if no probe has been run. */
export async function latestProbeCatalog():Promise<ProbeCatalog|null>{
 let names:string[];try{names=await fs.readdir(probesDir());}catch{return null;}
 const found:{jobId:string;file:string;mtime:number}[]=[];
 for(const jobId of names){const file=path.join(probesDir(),jobId,"character-stage-report.json");try{found.push({jobId,file,mtime:(await fs.stat(file)).mtimeMs});}catch{/* no report */}}
 found.sort((a,b)=>b.mtime-a.mtime);
 for(const f of found){try{const c=catalogFromReport(JSON.parse(await fs.readFile(f.file,"utf8")),{jobId:f.jobId,reportPath:f.file,probedAt:new Date(f.mtime).toISOString()});if(c)return c;}catch{/* skip corrupt report */}}
 return null;
}

const matches=(names:string[],words:string[])=>names.filter(n=>{const l=n.toLowerCase();return words.some(w=>l.includes(w));});
function requirement(need:string,category:string,catalog:ProbeCatalog,keywords:string[]|null,note?:string):AssetRequirement{
 const pool=catalog.categories[category]??[];
 if(!pool.length)return {need,category,status:"missing",candidates:[],note:note??("No "+category+" assets were found by the probe.")};
 if(!keywords)return {need,category,status:"available",candidates:pool.slice(0,8)};
 const hit=matches(pool,keywords);
 return hit.length?{need,category,status:"available",candidates:hit.slice(0,8)}:{need,category,status:"approximate",candidates:pool.slice(0,8),note:"No asset name matched "+keywords.join("/")+"; the closest available asset must be chosen manually."};
}

export function checkSpecAgainstCatalog(spec:CharacterSpec,catalog:ProbeCatalog):AssetRequirement[]{
 const out:AssetRequirement[]=[];
 out.push(requirement("Rig (applied before assets)","rigs",catalog,["default","game"]));
 out.push(requirement("Skin material","skins",catalog,null));
 for(const c of ["eyes","eyebrows","eyelashes","teeth"])out.push(requirement(c[0].toUpperCase()+c.slice(1),c,catalog,null));
 if(spec.hair.length==="bald")out.push({need:"Hair",category:"hair",status:"not_needed",candidates:[]});
 else{
  const words=[spec.hair.length,spec.hair.style].filter(w=>w&&w!=="straight");
  if(spec.hair.style==="braided")words.push("braid");
  if(spec.hair.length==="medium")words.push("bob");
  out.push(requirement("Hair: "+spec.hair.length+" "+spec.hair.style+" ("+spec.hair.color+" via material)","hair",catalog,words));
 }
 if(spec.facialHair!=="none"){
  const pool=[...(catalog.categories.hair??[]),...(catalog.categories.clothes??[]),...(catalog.categories.proxymeshes??[])];
  const hit=matches(pool,[spec.facialHair,spec.facialHair==="moustache"?"mustache":spec.facialHair]);
  out.push(hit.length?{need:"Facial hair: "+spec.facialHair,category:"hair",status:"available",candidates:hit.slice(0,8)}
   :{need:"Facial hair: "+spec.facialHair,category:"hair",status:"missing",candidates:[],note:"MakeHuman system assets may not ship facial hair; install a community beard asset or skip."});
 }
 for(const item of spec.clothing){const garment=item.split(" ").pop()!;const syn:Record<string,string[]>={trousers:["trouser","pants"],pants:["pants","trouser","jeans"],hoodie:["hoodie","sweater"],jacket:["jacket","coat"],coat:["coat","jacket"]};
  out.push(requirement("Clothing: "+item,"clothes",catalog,syn[garment]??[garment]));}
 return out;
}
