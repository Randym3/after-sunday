import { apiFetch, apiRequest } from "@/lib/api/client";
import type {
  ArchiveHistoryTurn,
  ArchiveStatus,
  ArchiveStreamEvent,
} from "@/types/archive";

export function getArchiveStatus(): Promise<ArchiveStatus> {
  return apiFetch<ArchiveStatus>("/archive/status");
}

/**
 * Ask the archive and receive the answer as it is written.
 * The API streams newline-delimited JSON: sources, delta (many), then done or error.
 */
export async function* streamArchiveAnswer(
  question: string,
  history: ArchiveHistoryTurn[],
  signal?: AbortSignal
): AsyncGenerator<ArchiveStreamEvent> {
  const response = await apiRequest("/archive/ask", {
    method: "POST",
    body: JSON.stringify({ question, history }),
    signal,
  });
  if (!response.body) throw new Error("This browser can't read streamed answers.");

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffered = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffered += value;
    const lines = buffered.split("\n");
    buffered = lines.pop() ?? "";
    for (const line of lines) {
      if (line.trim()) yield JSON.parse(line) as ArchiveStreamEvent;
    }
  }
  if (buffered.trim()) yield JSON.parse(buffered) as ArchiveStreamEvent;
}
