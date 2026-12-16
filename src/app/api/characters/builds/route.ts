import { NextResponse } from "next/server";
import fs from "node:fs/promises";
import path from "node:path";
import { buildsDir } from "@/lib/integrations/blenderDriver";
export const runtime="nodejs";

/** Builds of one character, newest first, with stage statuses and output files. */
export async function GET(req:Request){
 const id=new URL(req.url).searchParams.get("characterId")||"";
 let dir:string;try{dir=buildsDir(id);}catch{return NextResponse.json({error:"Invalid character id."},{status:400});}
 let runs:string[]=[];try{runs=await fs.readdir(dir);}catch{return NextResponse.json({builds:[]});}
 const builds=[];
 for(const run of runs){
  const file=path.join(dir,run,"character-stage-report.json");
  try{const report=JSON.parse(await fs.readFile(file,"utf8"));const stat=await fs.stat(file);
   builds.push({jobId:run,at:stat.mtime.toISOString(),status:report.status,reportPath:file,
    stages:(report.stages||[]).map((s:{name:string;status:string;missing?:string[];error?:string})=>({name:s.name,status:s.status,missing:s.missing||[],error:s.error})),
    renders:report.outputs?.renders||{},exports:report.outputs?.exports||{}});}catch{/* running or failed before a report */}
 }
 builds.sort((a,b)=>b.at.localeCompare(a.at));
 return NextResponse.json({builds});
}
