import { FirstSteps } from "@/features/onboarding/ui/first-steps";
import { WorkspaceGate } from "@/features/workspaces/ui/workspace-gate";
import { ProjectTermSource } from "@/features/workspaces/ui/project-term-source";

export default function FirstStepsPage() {
  return (
    <ProjectTermSource>
      <WorkspaceGate />
      <FirstSteps />
    </ProjectTermSource>
  );
}
