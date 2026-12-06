import { NodeEditor } from "@/components/admin/NodeEditor";

export default async function NodePage({ params }: PageProps<"/[locale]/admin/content/nodes/[id]">) {
  const { id } = await params;
  return <NodeEditor nodeId={id} />;
}
