import { AskArchive } from "@/components/archive/AskArchive";
import { PageHeader } from "@/components/ui/PageHeader";

export default function AskPage() {
  return (
    <>
      <PageHeader
        title="Ask the archive"
        description="Search every sermon your church has recorded. Answers are drafts with sources for staff to check."
      />
      <AskArchive />
    </>
  );
}
