import { NextResponse } from "next/server";
import fs from "node:fs/promises";
import path from "node:path";
import { latestProbeCatalog, checkSpecAgainstCatalog } from "@/lib/characters/probeCatalog";
import type { CharacterSpec } from "@/lib/characters/characterSpec";
export const runtime="nodejs";
const DIR=path.resolve(process.env.BLOCKTALES_DATA_DIR||path.join(process.cwd(),"data"),"characters");

/** Latest MPFB2 probe catalog; with ?characterId=<uuid> also the asset check for that spec. */
export async function GET(req:Request){
 const catalog=await latestProbeCatalog();
 if(!catalog)return NextResponse.json({catalog:null,requirements:[],message:"No MPFB2 probe report found. Queue and approve a probe first."});
 const id=new URL(req.url).searchParams.get("characterId");
 if(!id)return NextResponse.json({catalog,requirements:[]});
 if(!/^[a-f0-9-]{36}$/i.test(id))return NextResponse.json({error:"Invalid character id."},{status:400});
 let spec:CharacterSpec;
 try{spec=JSON.parse(await fs.readFile(path.join(DIR,id+".json"),"utf8"));}catch{return NextResponse.json({error:"Character not found."},{status:404});}
 return NextResponse.json({catalog,requirements:checkSpecAgainstCatalog(spec,catalog)});
}
