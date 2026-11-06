export interface AppConfig {
  apiBaseUrl: string;
  marketApiUrl: string;
  cognitoDomain: string;
  cognitoClientId: string;
  cognitoPoolId: string;
  region: string;
}

let cfg: AppConfig | null = null;

export async function loadConfig(): Promise<AppConfig> {
  if (cfg) return cfg;
  const r = await fetch("/config.json", { cache: "no-store" });
  if (!r.ok) throw new Error("Could not load /config.json");
  cfg = await r.json();
  return cfg as AppConfig;
}

export const config = () => {
  if (!cfg) throw new Error("config not loaded");
  return cfg;
};
