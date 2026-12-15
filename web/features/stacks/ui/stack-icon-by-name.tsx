"use client";

import { useStacks } from "../lib/queries";
import { StackIcon } from "./stack-icon";

/** The icon of the stack called `name`, from the cached stack list (deployments name
 *  their stack); before it loads, or for an unknown stack, the name still infers a cloud. */
export function StackIconByName({ name, size }: { name: string; size?: number }) {
  const stack = useStacks().data?.find((s) => s.stack_name === name);
  return <StackIcon size={size} stack={stack ?? { stack_name: name }} />;
}

/** Icon and stack name side by side, for tables and summaries. */
export function StackLabel({ name }: { name: string }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <StackIconByName name={name} size={16} />
      {name}
    </span>
  );
}
