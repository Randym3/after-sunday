import Link from "next/link";

import { AddMemberButton } from "@/components/dashboard/AddMemberButton";
import { DashboardMetrics } from "@/components/dashboard/DashboardMetrics";
import { UserGreeting } from "@/components/dashboard/UserGreeting";
import { YoutubeChannelSyncCard } from "@/components/dashboard/YoutubeChannelSyncCard";
import { Button } from "@/components/ui/Button";
import { PageHeader } from "@/components/ui/PageHeader";

export default function DashboardPage() {
  return (
    <>
      <PageHeader
        title="Continue the care that started on Sunday."
        description="Track sermon follow-ups, review AI-assisted drafts, and prepare encouragement for the people who could not attend."
        action={
          <div className="flex items-center gap-3">
            <AddMemberButton />
            <Link href="/app/sermons/new">
              <Button>Add sermon</Button>
            </Link>
          </div>
        }
      />

      <div className="mb-4">
        <UserGreeting />
      </div>

      <DashboardMetrics />

      <div className="mt-4">
        <YoutubeChannelSyncCard />
      </div>

    </>
  );
}