export type ArchiveMessageRole = "user" | "assistant";

export interface ArchiveHistoryTurn {
  role: ArchiveMessageRole;
  content: string;
}

export interface ArchiveStatus {
  indexed: number;
  total: number;
}

export interface ArchiveCitation {
  sermonId: string;
  chunkIndex: number;
  title: string | null;
  preacher: string | null;
  preachedAt: string | null;
  scriptureReference: string | null;
  excerpt: string;
  score: number;
}

export type ArchiveStreamEvent =
  | { type: "sources"; retrieved: number; sources: ArchiveCitation[] }
  | { type: "delta"; text: string }
  | { type: "done"; aiProvider: string | null; aiModel: string | null }
  | { type: "error"; message: string };

/** Where an assistant turn is in its life, so the UI never shows an impossible mix. */
export type AnswerPhase = "searching" | "writing" | "done" | "error";

export interface ArchiveAssistantMessage {
  role: "assistant";
  phase: AnswerPhase;
  content: string;
  /** Retrieved excerpts; an inline [n] in the answer points at sources[n - 1]. */
  sources: ArchiveCitation[];
  errorMessage?: string;
}

export interface ArchiveUserMessage {
  role: "user";
  content: string;
}

export type ArchiveChatMessage = ArchiveUserMessage | ArchiveAssistantMessage;
