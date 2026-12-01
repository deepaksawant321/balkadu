import { Suspense } from "react";

import { LearnCatalogue } from "./LearnCatalogue";

// S-LRN-02 · Learn: catalogue, search, Learn anything.
export default function Page() {
  return (
    <Suspense>
      <LearnCatalogue />
    </Suspense>
  );
}
