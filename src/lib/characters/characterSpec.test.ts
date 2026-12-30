import test from "node:test";
import assert from "node:assert/strict";
import { parseCharacterSpec, reviseCharacterSpec } from "./characterSpec";

test("recognises long red hair (reported regression)",()=>{
 const spec=parseCharacterSpec("A tall athletic male character with long red hair and a black jacket");
 assert.equal(spec.hair.length,"long");
 assert.equal(spec.hair.color,"red");
 assert.equal(spec.clothing.includes("black jacket"),true);
});
test("revision preserves existing spec and changes hair length",()=>{
 const base=parseCharacterSpec("A female character with long black hair");
 const revised=reviseCharacterSpec(base,"short hair and a blue jacket");
 assert.equal(revised.hair.length,"short");
 assert.equal(revised.hair.color,"black");
 assert.equal(revised.revision,base.revision+1);
 assert.equal(revised.clothing.includes("blue jacket"),true);
});

test("parses macro descriptors for race, height, weight and proportions",()=>{
 const spec=parseCharacterSpec("A 24 years old East Asian woman, 1.72m tall, 62kg, broad shoulders and long legs");
 assert.equal(spec.race,"East Asian");
 assert.equal(spec.height,1.72);
 assert.ok(spec.weight>0.2&&spec.weight<0.3);
 assert.equal(spec.proportions.shoulderWidth,0.8);
 assert.equal(spec.proportions.legLength,0.8);
});

test("hair, leg and sleeve length words do not change body height",()=>{
 assert.equal(parseCharacterSpec("A woman with short hair").height,1.7);
 assert.equal(parseCharacterSpec("A man with short red hair").height,1.7);
 assert.equal(parseCharacterSpec("A boy with short legs").height,1.7);
 assert.equal(parseCharacterSpec("A short man").height,1.58);
 assert.equal(parseCharacterSpec("A short woman with long hair").height,1.58);
 const base=parseCharacterSpec("A very tall man with long black hair");
 assert.equal(reviseCharacterSpec(base,"short hair").height,1.95);
});
test("relative revisions adjust the existing spec instead of resetting it",()=>{
 const base=parseCharacterSpec("A very tall man, athletic, 30 years old");
 assert.equal(base.height,1.95);
 const taller=reviseCharacterSpec(base,"make him taller");
 assert.ok(Math.abs(taller.height-2.02)<1e-9);
 const shorter=reviseCharacterSpec(base,"a bit shorter");
 assert.ok(Math.abs(shorter.height-1.92)<1e-9);
 const older=reviseCharacterSpec(base,"older and more muscular");
 assert.equal(older.age,40);
 assert.ok(older.muscle>base.muscle);
 // Without a base spec "taller" is an absolute descriptor.
 assert.equal(parseCharacterSpec("a taller woman").height,1.85);
});
test("revising a garment colour replaces the garment instead of duplicating it",()=>{
 const base=parseCharacterSpec("A man in a black jacket and blue jeans, with glasses and a beard");
 const revised=reviseCharacterSpec(base,"red jacket");
 assert.deepEqual(revised.clothing.filter(x=>x.endsWith("jacket")),["red jacket"]);
 const stripped=reviseCharacterSpec(revised,"no glasses, remove the beard, without jacket");
 assert.equal(stripped.details.includes("glasses"),false);
 assert.equal(stripped.facialHair,"none");
 assert.equal(stripped.clothing.some(x=>x.endsWith("jacket")),false);
});

test("hair length is read when colour or style words sit between length and 'hair'",()=>{
 assert.equal(parseCharacterSpec("a man with short black hair").hair.length,"short");
 assert.equal(parseCharacterSpec("a woman with medium brown wavy hair").hair.length,"medium");
 assert.equal(parseCharacterSpec("long silver hair").hair.length,"long");
 const bald=parseCharacterSpec("a bald man");
 assert.equal(bald.hair.length,"bald");
 assert.equal(reviseCharacterSpec(bald,"short black hair, black jacket").hair.length,"short");
});

test("more garments are recognised, with or without a colour",()=>{
 assert.deepEqual(parseCharacterSpec("a girl with a white t-shirt and blue jeans").clothing.sort(),["blue jeans","white t-shirt"]);
 assert.deepEqual(parseCharacterSpec("a man wearing a grey sweater and shorts").clothing.sort(),["grey sweater","shorts"]);
});

test("body builds come from description words and step with revisions", () => {
 const cases:[string,string][]=[["a skinny teenage boy","skinny"],["a lean wiry fighter, male","lean"],["a bulky bodybuilder man","bulky"],
  ["a heavyset stocky man","heavy"],["a curvy woman","curvy"],["a ripped man","muscular"],["a slim girl","slim"],["an athletic man","athletic"]];
 for(const [text,build] of cases)assert.equal(parseCharacterSpec(text).build,build,text);
 const bulky=parseCharacterSpec("a bulky man");assert.ok(bulky.muscle>=0.95&&bulky.weight>0.8);
 const heavy=parseCharacterSpec("a fat man");assert.equal(heavy.weight,1);
 const lean=parseCharacterSpec("a lean man");
 assert.equal(reviseCharacterSpec(lean,"make him bulkier").build,"athletic");
 assert.equal(reviseCharacterSpec(lean,"make him skinnier").build,"slim");
 assert.equal(parseCharacterSpec("a man with long hair").build,undefined);
});
