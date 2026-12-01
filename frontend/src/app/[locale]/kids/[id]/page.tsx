import { SproutMode } from "./SproutMode";

// S-KID-01/02 · Sprout child mode (5–8): full screen, no nav, parent-PIN exit.
export default async function Page({ params }: PageProps<"/[locale]/kids/[id]">) {
  const { id } = await params;
  return <SproutMode id={id} />;
}
