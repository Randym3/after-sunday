"use client";

import Link from "next/link";
import { useState } from "react";

import { cancelSend, listSends } from "@/lib/api/sends";
import type { FollowUpSend } from "@/types/send";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { DataTable } from "@/components/ui/DataTable";
import type { DataTableColumn } from "@/components/ui/DataTable";
import type { FilterColumn } from "@/components/ui/FilterMenu";
import { useToast } from "@/components/ui/Toast";

function formatDate(value: string) {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
}

function audienceLabel(audience: FollowUpSend["audience"]) {
  return audience === "church_group" ? "Church group" : "Email list";
}

function statusBadge(status: FollowUpSend["status"]) {
  if (status === "sent") return <Badge variant="success">Sent</Badge>;
  if (status === "scheduled") return <Badge variant="warning">Scheduled</Badge>;
  if (status === "partly_failed") return <Badge variant="warning">Partly failed</Badge>;
  if (status === "failed") return <Badge variant="danger">Failed</Badge>;
  if (status === "canceled") return <Badge variant="neutral">Canceled</Badge>;
  return <Badge variant="neutral">Sending</Badge>;
}

const FILTER_COLUMNS: FilterColumn[] = [
  { key: "sermonTitle", label: "Sermon", type: "entity" },
  {
    key: "audience",
    label: "Audience",
    type: "status",
    values: [
      { value: "church_group", label: "Church group" },
      { value: "email_list", label: "Email list" },
    ],
  },
  { key: "status", label: "Status", type: "entity" },
];

export function SendList() {
  const { toast } = useToast();
  const [reloadSignal, setReloadSignal] = useState(0);

  const columns: DataTableColumn<FollowUpSend>[] = [
    {
      key: "sermonTitle",
      label: "Sermon",
      render: (send) => (
        <Link
          href={`/app/sermons/${send.sermonId}`}
          className="font-medium text-ink transition hover:text-primary"
        >
          {send.sermonTitle}
        </Link>
      ),
    },
    {
      key: "audience",
      label: "Audience",
      render: (send) => <span>{audienceLabel(send.audience)}</span>,
    },
    {
      key: "recipientCount",
      label: "Recipients",
      render: (send) => <span>{send.recipientCount}</span>,
    },
    {
      key: "sendAt",
      label: "When",
      render: (send) => <span>{formatDate(send.sendAt)}</span>,
    },
    {
      key: "status",
      label: "Status",
      render: (send) => statusBadge(send.status),
    },
    {
      key: "error",
      label: "Error",
      render: (send) => (
        <span className="block max-w-xs truncate text-red-700" title={send.error ?? undefined}>
          {send.error || "—"}
        </span>
      ),
    },
    {
      key: "actions",
      label: "Actions",
      render: (send) =>
        send.status === "scheduled" ? (
          <Button
            type="button"
            variant="secondary"
            className="px-3 py-1.5 text-xs"
            onClick={async () => {
              try {
                await cancelSend(send.id);
                toast("Send canceled.", "success");
                setReloadSignal((value) => value + 1);
              } catch (error) {
                toast(
                  error instanceof Error ? error.message : "Could not cancel the send.",
                  "error",
                );
              }
            }}
          >
            Cancel
          </Button>
        ) : (
          <span>—</span>
        ),
    },
  ];

  return (
    <DataTable
      columns={columns}
      filterColumns={FILTER_COLUMNS}
      fetchRows={listSends}
      getRowId={(send) => send.id}
      defaultSort={{ key: "createdAt", dir: "desc" }}
      countLabel={(count) => `${count} ${count === 1 ? "send" : "sends"}`}
      errorMessage="Could not load sends."
      emptyTitle="No sends yet"
      emptyDescription="Approved sermon follow-ups will appear here after they are sent or scheduled."
      reloadSignal={reloadSignal}
    />
  );
}
