import type { Messages } from "../types";

/** English copy of the blueprints gallery. `creates` holds one item per line. */
export const blueprints: Messages["blueprints"] = {
  title: "Blueprints",
  description: "Start from pieces that are ready to deploy, from the platform and from your team.",
  search: "Search blueprints",
  filters: "Filters",
  clearFilters: "Clear filters",
  emptyTitle: "No blueprint matches",
  emptyText: "Try other text or clear the filters.",
  notFound: "This blueprint does not exist or you cannot see it.",
  viewCode: "View code",
  viewStack: "View stack",
  adding: "Adding…",
  addFailed: "It could not be added. Check that the platform can reach github.com.",
  creates: "What it creates",
  bills: "It is created in your account, and your provider bills for it. You will see the plan before applying.",
  facets: { source: "Source", provider: "Provider", engine: "Engine" },
  sources: { app: "New application", team: "From your team", starter: "From the platform", workflow: "Workflow" },
  appCreates: "A private repository in your GitHub, with the code, the infrastructure and automatic deployment\nA Cloud Run service that goes down to zero without traffic\nA registry for its images\nThat repository's access to Google, with no stored keys",
  newApp: {
    notConnected: "No GitHub is connected here. Add it in Integrations.",
    title: "Create an application",
    create: "Create application",
    creating: "Creating the repository…",
    name: "Name",
    nameHelp: "It names the repository. Lowercase letters, digits and dashes; starts with a letter.",
    owner: "GitHub organization",
    ownerHelp: "Empty: the account of the token.",
    project: "{Term}",
    everyProject: "All {terms}",
    token: "It uses the GitHub token of your integrations. The token needs permission to create repositories and workflows.",
    integrations: "See integrations",
  },
  apps: {
    nextjs: { name: "Next.js website", text: "A React website, ready to grow." },
    fastapi: { name: "Python API", text: "An API with FastAPI and its documentation." },
    node_api: { name: "Node API", text: "A small API without dependencies." },
    static_site: { name: "Static pages", text: "HTML served by nginx." },
  },
  starters: {
    aws_static_site: {
      name: "Static site",
      text: "Pages in a private bucket, served over HTTPS by CloudFront.",
      creates: "A private, encrypted S3 bucket with a first page\nA CloudFront distribution with HTTPS\nThe permission for only that distribution to read the bucket",
    },
    gcp_web_service: {
      name: "Web service",
      text: "Your container on Cloud Run; it goes down to zero without traffic.",
      creates: "A Cloud Run service with the image you choose\nScaling from zero to the limit you set\nPublic access only if you turn it on",
    },
    k8s_web_app: {
      name: "Web application",
      text: "A container with several copies behind a Service.",
      creates: "A Deployment with several copies, without administrator rights\nA Service inside the cluster, on port 80",
    },
    aws_private_bucket: {
      name: "Private bucket",
      text: "An encrypted S3 bucket with versions and no public access.",
      creates: "An S3 bucket with encryption and versions\nThe block on all public access",
    },
    azure_storage: {
      name: "Storage",
      text: "A closed storage account with a private container.",
      creates: "A resource group\nA storage account with versions, open only to the addresses you list\nA private container",
    },
  },
};
