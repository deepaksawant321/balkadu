import { Suspense } from "react";

import { LearnerHome } from "./LearnerHome";

// S-LRN-01 · Learner home.
export default function Page() {
  return (
    <Suspense>
      <LearnerHome />
    </Suspense>
  );
}
