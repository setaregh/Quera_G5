import { useSection } from "@/app/hooks/useSection";
import { PassengerPage } from "@/features/trips/components/PassengerPage";
import { WorkspaceLayout } from "./WorkspaceLayout";

const sections = ["cases", "trips"] as const;

export default function PassengerWorkspace({
  onSignOut,
}: {
  onSignOut: () => void;
}) {
  useSection(sections);
  return (
    <WorkspaceLayout onSignOut={onSignOut}>
      <PassengerPage />
    </WorkspaceLayout>
  );
}
