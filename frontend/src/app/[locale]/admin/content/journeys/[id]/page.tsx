import { JourneyEditor } from "@/components/admin/JourneyEditor";

export default async function JourneyPage({ params }: PageProps<"/[locale]/admin/content/journeys/[id]">) {
  const { id } = await params;
  return <JourneyEditor journeyId={id} />;
}
