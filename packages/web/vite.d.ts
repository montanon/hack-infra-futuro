import type { UserConfig } from "vite";

/** The Vite and Vitest config both apps share (ADR-0020). */
export function webAppConfig(options: { root: string; port: number; apiPort: number }): UserConfig;
