import test from "node:test";
import assert from "node:assert/strict";
import { parseCharacterSpec, reviseCharacterSpec } from "./characterSpec";
import { notUnderstood } from "./characterLook";

test("the description that used to be ignored is now understood",()=>{
 const s=parseCharacterSpec("Kai is a very handsome tall muscular man, 24 years old, with a sharp jawline, narrow piercing blue eyes, a symmetrical face, high cheekbones, broad shoulders and messy silver hair, wearing a long black coat");
 assert.equal(s.look?.jaw,1);assert.ok(s.look!.eyeOpen!<0);assert.equal(s.look?.eyeColor,"blue");assert.equal(s.look?.cheekbones,.9);
 assert.deepEqual([s.hair.style,s.hair.color,s.hair.length],["messy","silver","short"]);assert.deepEqual(s.clothing,["black coat"]);assert.equal(s.height,1.85);
});
test("every adjective goes to its own part of the face",()=>{
 const s=parseCharacterSpec("A woman with a soft round jaw, a small upturned nose, full lips, big green eyes and thin eyebrows. She has long wavy pink hair with bangs and wears a cream turtleneck, a navy skirt and brown boots.").look!;
 assert.ok(s.jaw!<0);assert.equal(s.noseTip,1);assert.ok(s.noseLength!<0);assert.equal(s.lipFullness,.9);assert.equal(s.eyeSize,.9);assert.equal(s.browThickness,-.8);assert.equal(s.eyeColor,"green");assert.equal(s.bangs,"normal");
 const c=parseCharacterSpec("A woman with long wavy pink hair in a cream turtleneck, a navy skirt and brown boots");
 assert.deepEqual([c.hair.length,c.hair.style,c.hair.color],["long","wavy","pink"]);assert.deepEqual([...c.clothing].sort(),["brown boots","cream turtleneck","navy skirt"]);
});
test("other sentences and words: strength, 'is', abs, shirtless",()=>{
 const s=parseCharacterSpec("A shirtless man, his nose is wide, his jaw is very sharp, slightly pointed chin, ripped abs, amber eyes, a red mohawk").look!;
 assert.equal(s.noseWidth,.9);assert.equal(s.jaw,1.2);assert.equal(s.chinPoint,.45);assert.equal(s.abs,1.1);assert.equal(s.shirtless,true);assert.equal(s.eyeColor,"amber");
});
test("a revision changes what it names and keeps the rest of the face",()=>{
 const a=parseCharacterSpec("A man with a sharp jaw, green eyes and a long nose");
 const b=reviseCharacterSpec(a,"give him a round face and purple eyes");
 assert.equal(b.look?.eyeColor,"purple");assert.equal(b.look?.noseLength,.9);assert.ok(b.look!.jaw!<0);
 assert.equal(parseCharacterSpec("a person").look?.jaw,undefined);
});
test("what it cannot make yet is reported",()=>{assert.deepEqual(notUnderstood("a man with a dragon tattoo, an eyepatch and black armor"),["tattoo","eyepatch","armor"]);});
test("the hair colour is found before a hairstyle too",()=>{
 for(const [text,color,style] of [["a high pink ponytail with bangs","pink","ponytail"],["a black buzz cut","black","buzz"],["short black locs","black","locs"],["a silver bun","silver","bun"]])assert.deepEqual([parseCharacterSpec("A woman with "+text+" and a red shirt").hair.color,parseCharacterSpec("A woman with "+text).hair.style],[color,style]);
});
test("goatee and tan skin",()=>{const s=parseCharacterSpec("A tanned man with tan skin and a goatee");assert.deepEqual([s.skinTone,s.facialHair],["olive","goatee"]);});
