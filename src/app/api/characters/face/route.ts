import { NextResponse } from "next/server";
import { faceFile, MAX_FACE_BYTES, removeFace, saveFace } from "@/lib/characters/faceFile";
export const runtime="nodejs";
const idOf=(req:Request)=>new URL(req.url).searchParams.get("characterId")||"";
async function answer(work:()=>Promise<string|null>){
 try{return NextResponse.json({file:await work()});}
 catch(e){return NextResponse.json({error:e instanceof Error?e.message:"The face drawing could not be saved."},{status:400});}
}
export async function GET(req:Request){return answer(()=>faceFile(idOf(req)));}
export async function DELETE(req:Request){return answer(async()=>{await removeFace(idOf(req));return null;});}
/** The body is the picture itself (PNG or JPEG). */
export async function POST(req:Request){return answer(async()=>{
 if(Number(req.headers.get("content-length")||0)>MAX_FACE_BYTES)throw new Error("The picture is larger than 30 MB.");
 return saveFace(idOf(req),new Uint8Array(await req.arrayBuffer()));
});}
