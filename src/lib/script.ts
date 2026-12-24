/** Off-screen voices: they are spoken and captioned, but never become a character on screen. */
export const isNarrator=(speaker:string)=>/^(narrator|narration|voice ?over)$/i.test(speaker.trim());
/** Client-safe copy of the "Speaker: line" script format (server copy lives in mediaDrivers). */
export function parseDialogue(script:string){
 return script.split(/\r?\n/).map(l=>l.trim()).filter(Boolean).map(l=>{const m=l.match(/^([^:]{1,40}):\s*(.+)$/);return m?{speaker:m[1].trim(),text:m[2].trim()}:{speaker:"Narrator",text:l};});
}
