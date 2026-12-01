import { Suspense } from "react";

import { JourneyStudio } from "./JourneyStudio";

// S-STU-01 · AI Learning Studio (focus mode: no primary nav).
export default async function Page({ params }: PageProps<"/[locale]/app/journey/[id]">) {
  const { id } = await params;
  return (
    <Suspense>
      <JourneyStudio id={id} />
    </Suspense>
  );
}
