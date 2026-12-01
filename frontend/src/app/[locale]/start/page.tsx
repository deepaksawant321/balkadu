import { Suspense } from "react";

import { StartFlow } from "./StartFlow";

// S-PUB-02 age gate & signup + S-PUB-03 onboarding (J1, J2).
export default function StartPage() {
  return (
    <Suspense>
      <StartFlow />
    </Suspense>
  );
}
