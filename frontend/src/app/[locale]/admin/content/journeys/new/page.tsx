import { Suspense } from "react";

import { NewJourney } from "@/components/admin/JourneyEditor";

export default function NewJourneyPage() {
  return (
    <Suspense fallback={null}>
      <NewJourney />
    </Suspense>
  );
}
