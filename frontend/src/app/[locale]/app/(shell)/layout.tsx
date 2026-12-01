import { AppShell } from "@/components/shell/AppShell";

export default function LearnerLayout({ children }: { children: React.ReactNode }) {
  return <AppShell>{children}</AppShell>;
}
