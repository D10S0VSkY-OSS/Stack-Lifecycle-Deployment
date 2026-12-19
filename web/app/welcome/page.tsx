import { SetupGate } from "@/features/onboarding/ui/setup-gate";
import { Landing } from "@/features/landing/ui/landing";

// Public and static: no session is read here, guests reach it from "/".
export const metadata = {
  title: "kiboUp Cloudstack AI",
  description: "The agentic platform for your infrastructure's lifecycle.",
};

export default function WelcomePage() {
  return (
    <>
      <SetupGate />
      <Landing />
    </>
  );
}
