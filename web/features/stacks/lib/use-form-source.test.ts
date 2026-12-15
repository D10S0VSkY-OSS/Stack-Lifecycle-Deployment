// @vitest-environment jsdom
import { act, renderHook } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { EMPTY_FORM, type StackForm } from "./stack-payload";
import { useFormSource } from "./use-form-source";

const answered = (data: unknown) => ({ data, isError: false, isFetching: false });
vi.mock("./queries", () => ({
  useStacks: () => ({ data: [] }),
  useRepoSource: () => ({
    refs: answered({ default: "dev", branches: ["dev", "main"], tags: [] }),
    stacks: answered({ ref: "dev", stacks: [] }),
  }),
  useEngineVersions: () => answered({ default: "9.9.9", versions: ["9.9.9"] }),
}));

const STORED: StackForm = { ...EMPTY_FORM, stack_name: "aws-x", git_repo: "git://h/r.git", branch: "main", tf_version: "1.6.5" };

function useHarness(initial: StackForm, creating: boolean) {
  const [form, setForm] = useState(initial);
  return { form, source: useFormSource(form, setForm, creating) };
}

describe("useFormSource", () => {
  it("changes nothing when an edit opens", () => {
    const { result } = renderHook(() => useHarness(STORED, false));
    expect(result.current.form).toEqual(STORED);
  });

  it("follows the user: a new repo takes its default branch, a new engine its version", () => {
    const { result } = renderHook(() => useHarness(EMPTY_FORM, true));
    act(() => result.current.source.onRepo("git://h/r.git"));
    expect(result.current.form.branch).toBe("main"); // half typed: nothing read yet
    act(() => result.current.source.commitRepo());
    expect(result.current.form.branch).toBe("dev");
    act(() => result.current.source.onEngine("pulumi"));
    expect(result.current.form).toMatchObject({ iac_type: "pulumi", tf_version: "9.9.9", engine_options: "{}" });
  });
});
