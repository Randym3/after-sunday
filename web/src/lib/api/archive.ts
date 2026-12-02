import { apiFetch } from "@/lib/api/client";
import type {
  ArchiveHistoryTurn,
  ArchiveStatus,
  AskResponse,
} from "@/types/archive";

export function getArchiveStatus(): Promise<ArchiveStatus> {
  return apiFetch<ArchiveStatus>("/archive/status");
}

export function askArchive(
  question: string,
  history?: ArchiveHistoryTurn[]
): Promise<AskResponse> {
  return apiFetch<AskResponse>("/archive/ask", {
    method: "POST",
    body: JSON.stringify({ question, history: history ?? [] }),
  });
}
