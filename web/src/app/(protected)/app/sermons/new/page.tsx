import { AddSermon } from "@/components/sermons/AddSermon";
import { PageHeader } from "@/components/ui/PageHeader";

export default function NewSermonPage() {
  return (
    <>
      <PageHeader
        title="Add a sermon"
        description="Paste a YouTube link or a transcript. You'll review the transcript and the follow-up draft before anything is sent."
      />
      <AddSermon />
    </>
  );
}
