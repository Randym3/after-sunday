import { SendList } from "@/components/sends/SendList";
import { PageHeader } from "@/components/ui/PageHeader";

export default function SendsPage() {
  return (
    <>
      <PageHeader
        title="Sends"
        description="Review follow-up emails that were sent or are scheduled to go out."
      />
      <SendList />
    </>
  );
}
