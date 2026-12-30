import { NextResponse } from "next/server";
import fs from "node:fs/promises";
import path from "node:path";
import { applyBuild, isBodyBuild, parseCharacterSpec, reviseCharacterSpec, type CharacterSpec } from "@/lib/characters/characterSpec";
export const runtime="nodejs";
const DIR=path.resolve(process.env.BLOCKTALES_DATA_DIR||path.join(process.cwd(),"data"),"characters");
async function ensure(){await fs.mkdir(DIR,{recursive:true});}
export async function GET(){await ensure();const names=await fs.readdir(DIR);const characters:CharacterSpec[]=[];for(const n of names.filter(x=>x.endsWith(".json"))){try{characters.push(JSON.parse(await fs.readFile(path.join(DIR,n),"utf8")));}catch{/* ignore invalid record */}}return NextResponse.json({characters});}
export async function POST(req:Request){try{const body=await req.json();const description=String(body.description??"").trim();if(!description)return NextResponse.json({error:"Character description is required."},{status:400});await ensure();let spec:CharacterSpec;if(body.base&&typeof body.base==="object")spec=reviseCharacterSpec(body.base as CharacterSpec,description);else spec=parseCharacterSpec(description);if(body.name)spec.name=String(body.name).slice(0,80);if(isBodyBuild(body.build))applyBuild(spec,body.build);const target=path.join(DIR,spec.id+".json");const temp=target+".tmp";await fs.writeFile(temp,JSON.stringify(spec,null,2),"utf8");await fs.rename(temp,target);return NextResponse.json({character:spec},{status:201});}catch(e){return NextResponse.json({error:e instanceof Error?e.message:"Character spec could not be saved."},{status:500});}}
