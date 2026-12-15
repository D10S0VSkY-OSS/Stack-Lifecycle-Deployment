import { useQuery } from "@tanstack/react-query";
import { platformApi } from "./platform-api";

export const ROLES_KEY = ["roles"] as const;

/** Every role (built-in and custom); user forms offer these instead of a fixed list. */
export function useRoles() {
  return useQuery({ queryKey: ROLES_KEY, queryFn: platformApi.roles });
}

export function useCapabilities() {
  return useQuery({ queryKey: ["roles", "capabilities"], queryFn: platformApi.capabilities });
}
