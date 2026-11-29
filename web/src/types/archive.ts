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
