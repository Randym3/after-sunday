"use client";

import { useEffect, useMemo, useState } from "react";

import { createSend } from "@/lib/api/sends";
import { getEmailSettings } from "@/lib/api/settings";
import type { SendAudience } from "@/types/send";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Modal } from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";

const DEFAULT_GROUP_EMAIL = "TESTCHURCH123@googlegroups.com";
const EMAIL_PATTERN = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const inputClass =
  "mt-2 w-full rounded-2xl border border-edge bg-panel-2 px-4 py-3 text-sm text-ink outline-none transition focus:border-primary disabled:opacity-60";

function parseEmailList(value: string) {
  const tokens = value.split(/[\s,]+/).filter(Boolean);
  const valid: string[] = [];
  const invalid: string[] = [];
  const seen = new Set<string>();
  for (const token of tokens) {
    const email = token.toLowerCase();
    if (EMAIL_PATTERN.test(email) && !seen.has(email)) {
      seen.add(email);
      valid.push(email);
    } else if (!EMAIL_PATTERN.test(email)) {
      invalid.push(token);
    }
  }
  return { valid, invalid, total: tokens.length };
}

export function FollowUpSendSection({ sermonId }: { sermonId: string }) {
  const { toast } = useToast();
  const [audience, setAudience] = useState<SendAudience>("church_group");
  const [groupEmail, setGroupEmail] = useState(DEFAULT_GROUP_EMAIL);
  const [emails, setEmails] = useState("");
  const [when, setWhen] = useState<"now" | "schedule">("now");
  const [sendAt, setSendAt] = useState("");
  const [minimumScheduleAt] = useState(() =>
    new Date(Date.now() + 60_000).toISOString().slice(0, 16),
  );
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getEmailSettings()
      .then((settings) => {
        if (!cancelled) setGroupEmail(settings.churchGroupEmail);
      })
      .catch(() => {
        // Keep the documented default if Settings is temporarily unavailable.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const parsedEmails = useMemo(() => parseEmailList(emails), [emails]);
  const recipientCount = audience === "church_group" ? 1 : parsedEmails.valid.length;

  async function sendFollowUp() {
    if (audience === "email_list" && parsedEmails.valid.length === 0) {
      toast("Enter at least one valid email address.", "error");
      return;
    }
    if (audience === "email_list" && parsedEmails.invalid.length > 0) {
      toast("Remove invalid email addresses before sending.", "error");
      return;
    }
    if (when === "schedule" && !sendAt) {
      toast("Choose a future date and time.", "error");
      return;
    }

    setSending(true);
    try {
      const result = await createSend({
        sermonId,
        audience,
        emails: audience === "email_list" ? parsedEmails.valid.join(",") : undefined,
        sendAt: when === "schedule" ? new Date(sendAt).toISOString() : undefined,
      });
      if (result.status === "sent") {
        toast("Follow-up sent.", "success");
      } else if (result.status === "scheduled") {
        toast("Follow-up scheduled.", "success");
      } else if (result.status === "partly_failed") {
        toast("The follow-up was sent to some recipients, but not all.", "error");
      } else {
        toast(result.error || "The follow-up could not be sent.", "error");
      }
      setConfirmOpen(false);
    } catch (error) {
      toast(
        error instanceof Error ? error.message : "Could not create the send.",
        "error",
      );
    } finally {
      setSending(false);
    }
  }

  return (
    <Card>
      <div>
        <p className="text-xs font-medium uppercase tracking-[0.16em] text-ink-soft">
          Send follow-up
        </p>
        <h2 className="mt-2 text-xl font-semibold text-ink">Share the approved message</h2>
        <p className="mt-2 text-sm leading-6 text-ink-soft">
          The approved subject and body will be sent exactly as reviewed.
        </p>
      </div>

      <fieldset className="mt-6 space-y-3">
        <legend className="text-sm font-semibold text-ink">Audience</legend>
        <label className="flex items-start gap-3 text-sm text-ink">
          <input
            type="radio"
            name="send-audience"
            checked={audience === "church_group"}
            onChange={() => setAudience("church_group")}
            className="mt-1 accent-primary"
          />
          <span>
            Church group <span className="text-ink-soft">({groupEmail})</span>
          </span>
        </label>
        <label className="flex items-start gap-3 text-sm text-ink">
          <input
            type="radio"
            name="send-audience"
            checked={audience === "email_list"}
            onChange={() => setAudience("email_list")}
            className="mt-1 accent-primary"
          />
          <span>Email list</span>
        </label>
        {audience === "email_list" ? (
          <div className="pl-7">
            <label htmlFor="follow-up-emails" className="sr-only">Email addresses</label>
            <textarea
              id="follow-up-emails"
              rows={4}
              value={emails}
              onChange={(event) => setEmails(event.target.value)}
              className={`${inputClass} resize-y leading-6`}
              placeholder="person@example.com, another@example.com"
            />
            <p className="mt-2 text-xs text-ink-soft" aria-live="polite">
              {parsedEmails.valid.length} valid {parsedEmails.valid.length === 1 ? "address" : "addresses"}
              {parsedEmails.total > parsedEmails.valid.length ? " · Some entries need attention" : ""}
            </p>
          </div>
        ) : null}
      </fieldset>

      <fieldset className="mt-6 space-y-3">
        <legend className="text-sm font-semibold text-ink">When</legend>
        <div className="flex flex-wrap gap-5 text-sm text-ink">
          <label className="flex items-center gap-2">
            <input type="radio" checked={when === "now"} onChange={() => setWhen("now")} className="accent-primary" />
            Send now
          </label>
          <label className="flex items-center gap-2">
            <input type="radio" checked={when === "schedule"} onChange={() => setWhen("schedule")} className="accent-primary" />
            Schedule
          </label>
        </div>
        {when === "schedule" ? (
          <div>
            <label htmlFor="follow-up-send-at" className="sr-only">Send date and time</label>
            <input
              id="follow-up-send-at"
              type="datetime-local"
              value={sendAt}
              onChange={(event) => setSendAt(event.target.value)}
              className={inputClass}
              min={minimumScheduleAt}
            />
          </div>
        ) : null}
      </fieldset>

      <div className="mt-6 flex items-center gap-3">
        <Button
          type="button"
          disabled={sending || (audience === "email_list" && recipientCount === 0)}
          onClick={() => (when === "now" ? setConfirmOpen(true) : sendFollowUp())}
        >
          {sending ? "Sending…" : when === "now" ? "Send follow-up" : "Schedule send"}
        </Button>
      </div>

      <Modal
        open={confirmOpen}
        onClose={() => {
          if (!sending) setConfirmOpen(false);
        }}
        widthClass="max-w-sm"
        labelledBy="send-follow-up-title"
      >
        <h2 id="send-follow-up-title" className="text-lg font-semibold text-ink">
          Send follow-up now?
        </h2>
        <p className="mt-2 text-sm leading-6 text-ink-soft">
          Send to {recipientCount} {recipientCount === 1 ? "person" : "people"} now?
        </p>
        <div className="mt-6 flex justify-end gap-3">
          <Button type="button" variant="secondary" onClick={() => setConfirmOpen(false)} disabled={sending}>
            Cancel
          </Button>
          <Button type="button" onClick={sendFollowUp} disabled={sending}>
            {sending ? "Sending…" : "Send now"}
          </Button>
        </div>
      </Modal>
    </Card>
  );
}
