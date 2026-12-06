import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import NotFound from "@/app/not-found";

describe("NotFound", () => {
  it("renders Chinese missing-page notice aligned with the admin panel CTA", () => {
    render(<NotFound />);

    expect(screen.getByText("页面提示")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "这页内容暂时找不到了" })).toBeInTheDocument();
    expect(
      screen.getByText("你访问的地址可能已移动、失效或暂不可用，请返回管理面板继续操作。"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("若这是站内链接跳转结果，建议稍后刷新或从导航重新进入。"),
    ).toBeInTheDocument();

    const adminLink = screen.getByRole("link", { name: "返回管理面板" });
    expect(adminLink).toHaveAttribute("href", "/admin");
  });
});
