import { NextResponse } from "next/server";
import fs from "node:fs/promises";
import path from "node:path";
import { figuresDir } from "@/lib/integrations/blenderDriver";
export const runtime="nodejs";

/** The newest finished figure drawing of a character: view -> its picture files. */
export async function GET(req:Request){
 let dir:string;try{dir=figuresDir(new URL(req.url).searchParams.get("characterId")||"");}catch{return NextResponse.json({error:"Invalid character id."},{status:400});}
 let runs:string[]=[];try{runs=await fs.readdir(dir);}catch{/* none yet */}
 let newest:{at:number;views:unknown}|null=null;
 for(const run of runs){
  const file=path.join(dir,run,"figure-report.json");
  try{const report=JSON.parse(await fs.readFile(file,"utf8"));const at=(await fs.stat(file)).mtimeMs;
   if(report.status==="succeeded"&&(!newest||at>newest.at))newest={at,views:report.views};}catch{/* running or failed */}
 }
 return NextResponse.json({views:newest?.views||null});
}
