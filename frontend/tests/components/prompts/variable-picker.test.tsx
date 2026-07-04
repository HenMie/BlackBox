import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { VariablePicker } from "@/components/prompts/variable-picker";
import { server } from "../../mocks/server";

describe("VariablePicker", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("shows a retryable variable load error instead of an empty search state", async () => {
    const user = userEvent.setup();
    let failLoad = true;
    server.use(
      http.get("/api/v1/prompts/variables", () => {
        if (failLoad) {
          return HttpResponse.json(
            { detail: "variable catalog unavailable" },
            { status: 503 },
          );
        }
        return HttpResponse.json({
          namespaces: [
            {
              namespace: "system",
              description_key: "variables.ns.system",
              variables: [
                {
                  key: "date",
                  full_key: "system.date",
                  description_key: "variables.system.date",
                  scopes: ["chat"],
                  parameters: null,
                },
              ],
            },
          ],
        });
      }),
    );

    render(<VariablePicker scope="chat" onInsert={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "variables.insert" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("variable catalog unavailable");
    });
    expect(screen.queryByText("variables.noResults")).not.toBeInTheDocument();

    failLoad = false;
    await user.click(screen.getByRole("button", { name: "variables.retryLoad" }));

    expect(await screen.findByText("variables.ns.system")).toBeInTheDocument();
  });
});
