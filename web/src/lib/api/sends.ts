import { apiFetch } from "@/lib/api/client";
import type { CreateSendInput, FollowUpSend } from "@/types/send";

export function listSends(): Promise<FollowUpSend[]> {
  return apiFetch<FollowUpSend[]>("/sends");
}

export function getSend(sendId: string): Promise<FollowUpSend> {
  return apiFetch<FollowUpSend>(`/sends/${sendId}`);
}

export function createSend(input: CreateSendInput): Promise<FollowUpSend> {
  return apiFetch<FollowUpSend>("/sends", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function cancelSend(sendId: string): Promise<FollowUpSend> {
  return apiFetch<FollowUpSend>(`/sends/${sendId}/cancel`, {
    method: "POST",
  });
}
