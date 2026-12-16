import { Landing } from "@/features/landing/ui/landing";

// Public and static: no session is read here, guests reach it from "/".
export const metadata = {
  title: "Stack Lifecycle Deployment · kiboUp",
  description: "The agentic platform for your infrastructure's lifecycle.",
};

export default function WelcomePage() {
  return <Landing />;
}
