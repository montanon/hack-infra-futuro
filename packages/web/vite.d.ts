import type { PluginOption, UserConfig } from "vite";

/** The Vite and Vitest config both apps share (ADR-0021). */
export function webAppConfig(options: {
  root: string;
  port: number;
  apiPort: number;
  /** App-specific plugins, after React's. */
  plugins?: PluginOption[];
}): UserConfig;
