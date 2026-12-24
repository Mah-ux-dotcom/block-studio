/** The artist's own front-view face drawing of a character: <data>/characters/<id>.face.png or .jpg. */
import fs from "node:fs/promises";
import path from "node:path";

const UUID=/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
export const MAX_FACE_BYTES=30*1024*1024;
const charactersDir=()=>path.resolve(process.env.BLOCKTALES_DATA_DIR||path.join(process.cwd(),"data"),"characters");
const candidates=(id:string)=>{if(!UUID.test(id))throw new Error("Invalid character id.");return [".png",".jpg"].map(e=>path.join(charactersDir(),id+".face"+e));};

/** What the file really is, from its first bytes; the name it was uploaded under is not trusted. */
export function imageKind(data:Uint8Array):".png"|".jpg"|null{
 if([0x89,0x50,0x4e,0x47].every((b,i)=>data[i]===b))return ".png";
 if([0xff,0xd8,0xff].every((b,i)=>data[i]===b))return ".jpg";
 return null;
}
export async function faceFile(id:string):Promise<string|null>{
 for(const f of candidates(id))try{await fs.access(f);return f;}catch{/* not this type */}
 return null;
}
export async function removeFace(id:string){for(const f of candidates(id))await fs.rm(f,{force:true});}
export async function saveFace(id:string,data:Uint8Array):Promise<string>{
 const [png]=candidates(id);
 if(data.length>MAX_FACE_BYTES)throw new Error("The picture is larger than 30 MB.");
 const kind=imageKind(data);
 if(!kind)throw new Error("Use a PNG or JPEG picture.");
 try{await fs.access(path.join(charactersDir(),id+".json"));}catch{throw new Error("Save the character first.");}
 const target=png.replace(/\.png$/,kind),temp=target+".tmp";
 await fs.writeFile(temp,data);await removeFace(id);await fs.rename(temp,target);
 return target;
}
