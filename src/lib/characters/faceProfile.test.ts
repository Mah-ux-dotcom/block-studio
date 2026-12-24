import test from "node:test";
import assert from "node:assert/strict";
import { faceProfile, faceTags, FACE_TRAITS } from "./faceProfile";
import { parseCharacterSpec } from "./characterSpec";

const person=(id:string,description:string)=>({...parseCharacterSpec(description),id});

test("a character keeps one face, and two characters get different ones",()=>{
 const a=person("id-a","a tall man with short black hair"),b=person("id-b","a tall man with short black hair");
 assert.deepEqual(faceProfile(a),faceProfile(a));
 const pa=faceProfile(a).traits,pb=faceProfile(b).traits;
 assert.ok(FACE_TRAITS.filter(t=>Math.abs(pa[t]-pb[t])>0.4).length>=4);
 assert.ok(FACE_TRAITS.every(t=>Math.abs(pa[t])<=1));
});
test("the description decides traits and haircut; a saved face wins over both",()=>{
 const p=person("x","a man with short black hair, a buzz cut, a square jaw, narrow eyes and a hooked nose");
 const f=faceProfile(p);assert.equal(f.hairCut,"crop");assert.ok(f.traits.jaw>0.8&&f.traits.eyeSize<-0.8&&f.traits.noseBridge>0.8);
 assert.match(faceTags(p),/square jaw/);assert.match(faceTags(p),/buzz cut/);
 const saved={...p,face:{traits:{...f.traits,jaw:-1},hairCut:"slick"}};assert.equal(faceProfile(saved).traits.jaw,-1);
});
test("cuts that bare the forehead or hide an eye are never picked by chance",()=>{
 for(let i=0;i<60;i++)assert.ok(!["slick","crop","side"].includes(faceProfile(person("p"+i,"a tall man with short black hair")).hairCut!));
 assert.equal(faceProfile(person("p","a man with short slicked-back black hair")).hairCut,"slick");
});
test("tank tops are understood",()=>assert.ok(parseCharacterSpec("a man in a white tank top").clothing.includes("white tank top")));
