import { apiFetch } from "@/lib/api/client";
import type { AskResponse } from "@/types/archive";

export function askArchive(question: string): Promise<AskResponse> {
  return apiFetch<AskResponse>("/archive/ask", {
    method: "POST",
    body: JSON.stringify({ question }),
  });
}
