/** Mannequin poses for comic panels, picked from the line by simple rules (IO-free; tested).
 * The names match blender/pose_logic.py. Change one on the Manga page or in the plan (shots[].poses). */
import { isNarrator } from "./script";
export const POSES=["relaxed","talk","point","crossed","pockets","hips","think","shocked","walk","run"] as const;
export type Pose=typeof POSES[number];
export function poseFor(line:{speaker:string;text:string}|undefined,name:string):Pose{
 if(!line||isNarrator(line.speaker)||line.speaker!==name)return "relaxed";
 const s=line.text.toLowerCase();
 if(/\b(run|hurry|chase)\b/.test(s))return "run";
 if(/\b(move|get out|out of my way|leave|go away|you there|look)\b/.test(s))return "point";
 if(/\b(what\?!|no way|oh no|impossible)/.test(s))return "shocked";
 if(/\b(hmm+|maybe|i wonder|i think)\b/.test(s))return "think";
 if(/\b(who i am|how dare|listen)\b/.test(s))return "hips";
 if(/\?/.test(s))return "crossed";
 if(/!/.test(s))return "talk";
 return "pockets";
}
