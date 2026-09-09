import { describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({
  redirect: vi.fn(),
}));

import RegisterPage from "@/app/auth/register/page";
import { redirect } from "next/navigation";

describe("RegisterPage", () => {
  it("redirects the retired web registration route to login", () => {
    RegisterPage();
    expect(redirect).toHaveBeenCalledWith("/auth/login");
  });
});
