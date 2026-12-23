import test from "node:test";
import assert from "node:assert/strict";
import catalogue from "../characters/acting.json";
import { comicShot, cueIn, cuesByName } from "./acting";

test("every cue names something Blender can stage",()=>{
 const said=["he smirks","she laughs","she smiles","he glares","he shouts","stunned","annoyed","she sighs","exhausted","fights back tears","she cries","stoic",
  "takes a fighting stance","throws a punch","crosses her arms","hands in his pockets","hand on her hip","points at him","walks","slumps","glances back","turns away"];
 for(const s of said){const c=cueIn(s);assert.ok(c.expression||c.pose,s);
  if(c.expression)assert.ok(c.expression in catalogue.expressions,c.expression);if(c.pose)assert.ok(c.pose in catalogue.poses,c.pose);}
 assert.deepEqual(cueIn("the cafe is quiet"),{});
});
test("a clause belongs to the name before it",()=>{
 const c=cuesByName("Ren smirks while Mia crosses her arms",["Ren","Mia"]);
 assert.deepEqual(c,{Ren:{expression:"smirk"},Mia:{pose:"arms_crossed"}});
});
test("framing follows feeling, and no over-the-shoulder shot without a listener",()=>{
 assert.equal(comicShot(0,"intimidating",2).angle,"low");assert.equal(comicShot(0,"sadness",2).angle,"high");
 for(let k=0;k<12;k++)assert.notEqual(comicShot(k,"speaking",1).shot,"over");
});
