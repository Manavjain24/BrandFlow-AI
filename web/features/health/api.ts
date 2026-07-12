import { getJson } from "@/lib/api-client";

export interface HealthResponse {
  status: "ok";
  service: string;
  version: string;
}

export function fetchHealth(): Promise<HealthResponse> {
  return getJson<HealthResponse>("/health");
}
