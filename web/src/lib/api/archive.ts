import { apiFetch } from "@/lib/api/client";
import type { ArchiveHistoryTurn, AskResponse } from "@/types/archive";

export function askArchive(
  question: string,
  history?: ArchiveHistoryTurn[]
): Promise<AskResponse> {
  return apiFetch<AskResponse>("/archive/ask", {
    method: "POST",
    body: JSON.stringify({ question, history: history ?? [] }),
  });
}
