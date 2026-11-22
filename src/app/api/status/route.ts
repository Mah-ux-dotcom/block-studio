import { NextResponse } from "next/server";
import { listModels } from "@/lib/ollama";
export const runtime="nodejs";
export async function GET(){return NextResponse.json({ollama:await listModels(),runtime:{node:process.version,platform:process.platform},execution:"locked_until_real_adapters_are_verified"});}
