/** Body builds, thinnest to heaviest. The Blender side has the same list (blender/mannequin_logic.py BUILDS);
 * a man's shoulders stay twice his hip width in every build. */
export const BODY_BUILDS=["skinny","slim","lean","average","athletic","muscular","bulky","heavy","curvy"] as const;
export type BodyBuild=typeof BODY_BUILDS[number];
export const BUILD_LABELS:Record<BodyBuild,string>={skinny:"Skinny (thin limbs, narrow frame)",slim:"Slim",lean:"Lean (defined, little fat)",average:"Average",
 athletic:"Athletic",muscular:"Muscular (manhwa V shape)",bulky:"Bulky (heavyweight muscle)",heavy:"Heavy (big, soft body)",curvy:"Curvy (hourglass)"};
/** MPFB muscle and weight (0..1) for each build, used by full character builds */
export const BUILD_MACROS:Record<BodyBuild,{muscle:number;weight:number}>={skinny:{muscle:0.3,weight:0.12},slim:{muscle:0.45,weight:0.33},
 lean:{muscle:0.8,weight:0.3},average:{muscle:0.45,weight:0.5},athletic:{muscle:0.7,weight:0.45},muscular:{muscle:0.9,weight:0.55},
 bulky:{muscle:1,weight:0.85},heavy:{muscle:0.5,weight:1},curvy:{muscle:0.5,weight:0.6}};
