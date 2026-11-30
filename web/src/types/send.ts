export type SendAudience = "church_group" | "email_list";

export type SendStatus =
  | "scheduled"
  | "sending"
  | "sent"
  | "partly_failed"
  | "failed"
  | "canceled";

export interface FollowUpSend {
  id: string;
  createdByUserId: string;
  sermonId: string;
  sermonTitle: string;
  audience: SendAudience;
  recipients: string[];
  recipientCount: number;
  subject: string;
  body: string;
  sendAt: string;
  status: SendStatus;
  sentAt: string | null;
  error: string | null;
  failedRecipients: string[];
  createdAt: string;
  updatedAt: string;
}

export interface CreateSendInput {
  sermonId: string;
  audience: SendAudience;
  emails?: string;
  sendAt?: string;
}
