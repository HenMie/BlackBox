import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import NotFound from "@/app/not-found";

describe("NotFound", () => {
  it("renders scrapbook-style Chinese missing-page notice with home CTA", () => {
    render(<NotFound />);

    expect(screen.getByText("页面提示")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "这页内容暂时找不到了" })).toBeInTheDocument();
    expect(
      screen.getByText("你访问的地址可能已经移动、失效，或暂时不可用。返回首页后，可以继续从现有入口进入相关内容。"),
    ).toBeInTheDocument();
    expect(
      screen.getByText("若这是站内链接跳转结果，建议稍后刷新或从导航重新进入。"),
    ).toBeInTheDocument();

    const adminLink = screen.getByRole("link", { name: "返回管理面板" });
    expect(adminLink).toHaveAttribute("href", "/admin");
  });
});
