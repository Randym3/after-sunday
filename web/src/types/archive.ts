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

export interface AskResponse {
  answer: string;
  citations: ArchiveCitation[];
  retrieved: number;
  aiProvider: string | null;
  aiModel: string | null;
}

export interface ArchiveAssistantMessage {
  role: "assistant";
  content: string;
  citations: ArchiveCitation[];
  retrieved: number;
  aiProvider: string | null;
  aiModel: string | null;
  error?: boolean;
}

export interface ArchiveUserMessage {
  role: "user";
  content: string;
}

export type ArchiveChatMessage =
  | ArchiveUserMessage
  | ArchiveAssistantMessage;
