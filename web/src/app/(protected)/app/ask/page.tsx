import { AskArchive } from "@/components/archive/AskArchive";
import { PageHeader } from "@/components/ui/PageHeader";

export default function AskPage() {
  return (
    <>
      <PageHeader
        title="Ask the archive"
        description="Search every sermon your church has recorded and get a draft answer with citations — always reviewed by staff before use."
      />
      <AskArchive />
    </>
  );
}
