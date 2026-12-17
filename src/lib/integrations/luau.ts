/** Luau string literal using a long bracket that cannot be closed by the content. */
export function luauString(text:string){let eq="";while(text.includes("]"+eq+"]"))eq+="=";return "["+eq+"["+text+"]"+eq+"]";}
