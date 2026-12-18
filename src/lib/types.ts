export type WorkspaceMode = "roblox" | "manga" | "manhwa" | "custom";
export type QualityLevel = "draft" | "standard" | "high" | "maximum";
export type IntegrationId = "blender" | "robloxStudio" | "clipStudioPaint" | "krita" | "piper" | "ffmpeg";
export type JobStatus = "queued" | "awaiting_approval" | "awaiting_step_approval" | "running" | "succeeded" | "failed" | "cancelled";

export interface IntegrationConfig { id: IntegrationId; enabled: boolean; executablePath: string; notes?: string; options?: Record<string, string>; }
export interface WorkspaceConfig { mode: WorkspaceMode; quality: QualityLevel; integrations: Record<IntegrationId, IntegrationConfig>; }
/** action names a registered driver operation (see src/lib/integrations/actions.ts); params are validated by the driver. */
export interface PlanStep { id: string; title: string; studio: IntegrationId; description: string; requiresApproval: boolean; destructive: boolean; action?: string; params?: Record<string, unknown>; }
export interface ProductionPlan { id: string; prompt: string; mode: WorkspaceMode; quality: QualityLevel; summary: string; steps: PlanStep[]; createdAt: string; }
export interface JobRecord {
  id: string; plan: ProductionPlan; status: JobStatus; currentStep: number; approvedSteps: number[]; progress: number;
  logs: { at: string; level: "info" | "warn" | "error"; message: string }[];
  createdAt: string; updatedAt: string; error?: string;
 outputs?: Record<string, string[]>;
  /** Seconds each step took the last time it ran (index = step), not counting waits for approval. */
  stepSeconds?: Record<number, number>;
}
