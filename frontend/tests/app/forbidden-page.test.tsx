import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import ForbiddenPage from "@/app/forbidden/page";

describe("ForbiddenPage", () => {
  it("renders scrapbook-style Chinese access notice with home CTA", () => {
    render(<ForbiddenPage />);

    expect(screen.getByText("权限提示")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "当前页面仅限管理员访问" })).toBeInTheDocument();
    expect(
      screen.getByText("你的账号暂时没有查看此页所需的管理权限。若你认为这是误判，请联系管理员确认角色配置后再重试。"),
    ).toBeInTheDocument();

    const loginLink = screen.getByRole("link", { name: "返回管理员登录" });
    expect(loginLink).toHaveAttribute("href", "/auth/login");
  });
});
