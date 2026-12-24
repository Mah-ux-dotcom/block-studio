import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { faceFile, removeFace, saveFace } from "./faceFile";
const ID="11111111-2222-4333-8444-555555555555";
const PNG=new Uint8Array([0x89,0x50,0x4e,0x47,1,2]),JPG=new Uint8Array([0xff,0xd8,0xff,9]);
test("a face drawing is kept per character, by what the file really is",async()=>{
 const dir=await fs.mkdtemp(path.join(os.tmpdir(),"face-"));process.env.BLOCKTALES_DATA_DIR=dir;
 try{
  await assert.rejects(saveFace(ID,PNG),/Save the character first/);
  await fs.mkdir(path.join(dir,"characters"));await fs.writeFile(path.join(dir,"characters",ID+".json"),"{}");
  assert.equal(await faceFile(ID),null);
  assert.ok((await saveFace(ID,PNG)).endsWith(".face.png"));
  assert.ok((await saveFace(ID,JPG)).endsWith(".face.jpg"));
  assert.ok((await faceFile(ID))?.endsWith(".face.jpg"),"the new picture replaces the old one");
  await assert.rejects(saveFace(ID,new Uint8Array([1,2,3])),/PNG or JPEG/);
  await assert.rejects(faceFile("../../etc/passwd"),/Invalid character id/);
  await removeFace(ID);assert.equal(await faceFile(ID),null);
 }finally{delete process.env.BLOCKTALES_DATA_DIR;await fs.rm(dir,{recursive:true,force:true});}
});
