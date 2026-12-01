import { ChildDetail } from "./ChildDetail";

// S-PAR-02 · Child detail: Progress · Activity · Conversations · Controls.
export default async function Page({ params }: PageProps<"/[locale]/parent/child/[id]">) {
  const { id } = await params;
  return <ChildDetail id={id} />;
}
