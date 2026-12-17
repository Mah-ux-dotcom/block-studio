import { NextResponse } from "next/server";
import { listSets } from "@/lib/sets/library";
export const runtime="nodejs";
/** Installed backgrounds (sets) for the Backgrounds page and the director. Importing is a set.import job. */
export async function GET(){return NextResponse.json({sets:await listSets()});}
