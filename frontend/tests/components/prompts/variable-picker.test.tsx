import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { VariablePicker } from "@/components/prompts/variable-picker";
import { server } from "../../mocks/server";

vi.mock("next-intl", () => ({
  useTranslations: () => {
    const t = (key: string, values?: Record<string, unknown>) => {
      if (
        typeof values?.key === "string" &&
        typeof values?.param === "string" &&
        typeof values?.title === "string"
      ) {
        return `${key}:${values.key}:${values.param}:${values.title}`;
      }
      if (
        typeof values?.key === "string" &&
        typeof values?.preview === "string" &&
        typeof values?.title === "string"
      ) {
        return `${key}:${values.key}:${values.preview}:${values.title}`;
      }
      if (typeof values?.key === "string" && typeof values?.preview === "string") {
        return `${key}:${values.key}:${values.preview}`;
      }
      if (typeof values?.key === "string" && typeof values?.param === "string") {
        return `${key}:${values.key}:${values.param}`;
      }
      if (typeof values?.query === "string" && typeof values?.title === "string") {
        return `${key}:${values.query}:${values.title}`;
      }
      if (typeof values?.query === "string") {
        return `${key}:${values.query}`;
      }
      if (
        typeof values?.namespace === "string" &&
        typeof values?.count === "number" &&
        typeof values?.title === "string"
      ) {
        return `${key}:${values.namespace}:${values.count}:${values.title}`;
      }
      if (
        typeof values?.namespace === "string" &&
        typeof values?.count === "number"
      ) {
        return `${key}:${values.namespace}:${values.count}`;
      }
      if (typeof values?.count === "number") {
        return `${key}:${values.count}`;
      }
      if (typeof values?.key === "string" && typeof values?.title === "string") {
        return `${key}:${values.key}:${values.title}`;
      }
      if (typeof values?.title === "string") {
        return `${key}:${values.title}`;
      }
      if (typeof values?.key === "string") {
        return `${key}:${values.key}`;
      }
      return key;
    };
    t.rich = (key: string) => key;
    t.raw = (key: string) => key;
    return t;
  },
  useLocale: () => "zh-CN",
}));

function createDeferred<T>() {
  let resolve!: (value: T | PromiseLike<T>) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

describe("VariablePicker", () => {
  beforeEach(() => {
    localStorage.clear();
    localStorage.setItem("blackbox_access_token", "test-token");
  });

  it("names the initial variable loading state", async () => {
    const user = userEvent.setup();
    const variablesRequest = createDeferred<{
      namespaces: Array<{
        namespace: string;
        description_key: string;
        variables: Array<{
          key: string;
          full_key: string;
          description_key: string;
          scopes: string[];
          parameters: null;
        }>;
      }>;
    }>();
    server.use(
      http.get("/api/v1/prompts/variables", async () =>
        HttpResponse.json(await variablesRequest.promise),
      ),
    );

    render(<VariablePicker scope="chat" onInsert={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "variables.insert" }));

    expect(screen.getByRole("textbox", { name: "variables.search" })).toHaveFocus();

    const loadingStatus = screen.getByRole("status", { name: "variables.loading" });
    expect(loadingStatus).toHaveAccessibleDescription("variables.loadingDescription");
    expect(loadingStatus).toHaveAttribute("aria-busy", "true");

    variablesRequest.resolve({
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

    expect(await screen.findByText("variables.ns.system")).toBeInTheDocument();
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

    const trigger = screen.getByRole("button", { name: "variables.insert" });
    expect(trigger).toHaveAttribute("title", "variables.insert");
    await user.click(trigger);

    expect(screen.getByRole("textbox", { name: "variables.search" })).toBeInTheDocument();

    await waitFor(() => {
      expect(
        screen.getByRole("alert", { name: "variables.loadFailed" }),
      ).toHaveAccessibleDescription("variable catalog unavailable");
    });
    expect(
      screen.getByRole("alert", { name: "variables.loadFailed" }),
    ).toHaveTextContent("variable catalog unavailable");
    expect(screen.queryByText("variables.noResults")).not.toBeInTheDocument();

    failLoad = false;
    const retryButton = screen.getByRole("button", { name: "variables.retryLoad" });
    expect(retryButton).toHaveAttribute("title", "variables.retryLoad");
    await user.click(retryButton);

    expect(await screen.findByText("variables.ns.system")).toBeInTheDocument();
  });

  it("explains search misses without implying an empty variable catalog", async () => {
    const user = userEvent.setup();
    server.use(
      http.get("/api/v1/prompts/variables", () =>
        HttpResponse.json({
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
        }),
      ),
    );

    render(<VariablePicker scope="chat" onInsert={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "variables.insert" }));
    expect(await screen.findByText("variables.ns.system")).toBeInTheDocument();

    const searchInput = screen.getByRole("textbox", { name: "variables.search" });
    await user.type(searchInput, "missing");

    const noResultsStatus = screen.getByRole("status", { name: "variables.noResults" });
    expect(noResultsStatus).toHaveAccessibleDescription("variables.noResultsFor:missing");
    expect(screen.queryByText("variables.ns.system")).not.toBeInTheDocument();

    const clearButton = screen.getByRole("button", {
      name: "variables.clearSearchForQuery:missing",
    });
    expect(clearButton).toHaveAttribute("title", "variables.clearSearchForQuery:missing");
    await user.click(clearButton);

    expect(searchInput).toHaveValue("");
    expect(searchInput).toHaveFocus();
    expect(screen.queryByRole("status", { name: "variables.noResults" })).not.toBeInTheDocument();
    expect(screen.getByText("variables.ns.system")).toBeInTheDocument();
  });

  it("clears a matching search from the search field control", async () => {
    const user = userEvent.setup();
    server.use(
      http.get("/api/v1/prompts/variables", () =>
        HttpResponse.json({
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
        }),
      ),
    );

    render(<VariablePicker scope="chat" onInsert={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "variables.insert" }));
    expect(await screen.findByText("variables.ns.system")).toBeInTheDocument();

    const searchInput = screen.getByRole("textbox", { name: "variables.search" });
    await user.type(searchInput, "date");

    expect(
      screen.getByRole("button", { name: "variables.insertVariableFor:system.date" }),
    ).toBeInTheDocument();

    const clearButton = screen.getByRole("button", {
      name: "variables.clearSearchForQuery:date",
    });
    expect(clearButton).toHaveAttribute("title", "variables.clearSearchForQuery:date");
    expect(clearButton).toHaveAttribute("data-variant", "ghost");
    expect(clearButton).toHaveAttribute("data-size", "icon-xs");

    await user.click(clearButton);

    expect(searchInput).toHaveValue("");
    expect(searchInput).toHaveFocus();
    expect(screen.queryByRole("button", { name: /variables.clearSearch/ })).not.toBeInTheDocument();
  });

  it("clears whitespace-only search text from the search field control", async () => {
    const user = userEvent.setup();
    server.use(
      http.get("/api/v1/prompts/variables", () =>
        HttpResponse.json({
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
        }),
      ),
    );

    render(<VariablePicker scope="chat" onInsert={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "variables.insert" }));
    expect(await screen.findByText("variables.ns.system")).toBeInTheDocument();

    const searchInput = screen.getByRole("textbox", { name: "variables.search" });
    await user.type(searchInput, "   ");

    const clearButton = screen.getByRole("button", { name: "variables.clearSearch" });
    expect(clearButton).toHaveAttribute("title", "variables.clearSearch");
    expect(screen.queryByRole("status", { name: "variables.noResults" })).not.toBeInTheDocument();

    await user.click(clearButton);

    expect(searchInput).toHaveValue("");
    expect(searchInput).toHaveFocus();
    expect(screen.queryByRole("button", { name: "variables.clearSearch" })).not.toBeInTheDocument();
  });

  it("shows search result namespace headers as read-only groups", async () => {
    const user = userEvent.setup();
    server.use(
      http.get("/api/v1/prompts/variables", () =>
        HttpResponse.json({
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
        }),
      ),
    );

    render(<VariablePicker scope="chat" onInsert={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "variables.insert" }));
    const namespaceButton = await screen.findByRole("button", {
      name: "variables.expandNamespace:variables.ns.system:1",
    });
    expect(namespaceButton).toHaveAttribute("aria-expanded", "false");

    const searchInput = screen.getByRole("textbox", { name: "variables.search" });
    await user.type(searchInput, "date");

    const searchNamespaceHeader = screen.getByRole("heading", {
      name: "variables.searchNamespaceResults:variables.ns.system:1",
    });
    expect(searchNamespaceHeader).toHaveAttribute(
      "title",
      "variables.searchNamespaceResults:variables.ns.system:1",
    );
    expect(
      screen.queryByRole("button", {
        name: "variables.collapseNamespace:variables.ns.system:1",
      }),
    ).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "variables.insertVariableFor:system.date" }),
    ).toBeInTheDocument();
  });

  it("keeps the target block in search miss descriptions", async () => {
    const user = userEvent.setup();
    server.use(
      http.get("/api/v1/prompts/variables", () =>
        HttpResponse.json({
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
        }),
      ),
    );

    render(<VariablePicker scope="chat" targetTitle="Opening" onInsert={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "variables.insertForBlock:Opening" }));
    expect(await screen.findByText("variables.ns.system")).toBeInTheDocument();

    const searchInput = screen.getByRole("textbox", {
      name: "variables.searchForBlock:Opening",
    });
    await user.type(searchInput, "missing");

    const noResultsStatus = screen.getByRole("status", { name: "variables.noResults" });
    expect(noResultsStatus).toHaveAccessibleDescription(
      "variables.noResultsForBlock:missing:Opening",
    );
    expect(screen.queryByText("variables.ns.system")).not.toBeInTheDocument();

    const clearButton = screen.getByRole("button", {
      name: "variables.clearSearchForBlock:missing:Opening",
    });
    expect(clearButton).toHaveAttribute(
      "title",
      "variables.clearSearchForBlock:missing:Opening",
    );
    await user.click(clearButton);

    expect(searchInput).toHaveValue("");
    expect(searchInput).toHaveFocus();
    expect(screen.queryByRole("status", { name: "variables.noResults" })).not.toBeInTheDocument();
    expect(screen.getByText("variables.ns.system")).toBeInTheDocument();
  });

  it("does not offer search clearing for an empty variable catalog", async () => {
    const user = userEvent.setup();
    server.use(
      http.get("/api/v1/prompts/variables", () =>
        HttpResponse.json({
          namespaces: [],
        }),
      ),
    );

    render(<VariablePicker scope="chat" onInsert={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "variables.insert" }));

    const noResultsStatus = await screen.findByRole("status", {
      name: "variables.noResults",
    });
    expect(noResultsStatus).toHaveAccessibleDescription("variables.emptyCatalog");
    expect(screen.queryByRole("button", { name: /variables.clearSearch/ })).not.toBeInTheDocument();
  });

  it("names the parameter panel back action", async () => {
    const user = userEvent.setup();
    server.use(
      http.get("/api/v1/prompts/variables", () =>
        HttpResponse.json({
          namespaces: [
            {
              namespace: "chat",
              description_key: "variables.ns.chat",
              variables: [
                {
                  key: "recent",
                  full_key: "chat.recent",
                  description_key: "variables.chat.recent",
                  scopes: ["chat"],
                  parameters: [
                    {
                      name: "turns",
                      type: "int",
                      default: "3",
                      min_value: 1,
                      max_value: 20,
                      description_key: "variables.chat.recent.turns",
                    },
                  ],
                },
              ],
            },
          ],
        }),
      ),
    );

    render(<VariablePicker scope="chat" targetTitle="Opening" onInsert={vi.fn()} />);

    const trigger = screen.getByRole("button", { name: "variables.insertForBlock:Opening" });
    expect(trigger).toHaveAttribute("title", "variables.insertForBlock:Opening");
    expect(trigger).toHaveTextContent("variables.insertIntoBlockShort:Opening");
    await user.click(trigger);
    const searchInput = screen.getByRole("textbox", {
      name: "variables.searchForBlock:Opening",
    });
    expect(searchInput).toHaveAttribute("title", "variables.searchForBlock:Opening");
    expect(searchInput).toHaveFocus();

    const namespaceButton = await screen.findByRole("button", {
      name: "variables.expandNamespaceForBlock:variables.ns.chat:1:Opening",
    });
    expect(namespaceButton).toHaveAttribute("aria-expanded", "false");
    expect(namespaceButton).toHaveAttribute(
      "title",
      "variables.expandNamespaceForBlock:variables.ns.chat:1:Opening",
    );
    await user.click(namespaceButton);
    expect(namespaceButton).toHaveAttribute("aria-expanded", "true");
    expect(namespaceButton).toHaveAccessibleName(
      "variables.collapseNamespaceForBlock:variables.ns.chat:1:Opening",
    );
    expect(namespaceButton).toHaveAttribute(
      "title",
      "variables.collapseNamespaceForBlock:variables.ns.chat:1:Opening",
    );

    const variableButton = screen.getByRole("button", {
      name: "variables.configureVariableForBlock:chat.recent:Opening",
    });
    expect(variableButton).toHaveAttribute(
      "title",
      "variables.configureVariableForBlock:chat.recent:Opening",
    );
    const parameterCountBadge = screen.getByText("variables.parameterCountOne:1");
    expect(parameterCountBadge).toHaveAttribute("title", "variables.parameterCountOne:1");
    await user.click(variableButton);

    const backButton = screen.getByRole("button", {
      name: "variables.backToVariablesForBlock:chat.recent:Opening",
    });
    expect(backButton).toHaveAttribute(
      "title",
      "variables.backToVariablesForBlock:chat.recent:Opening",
    );
    expect(backButton).toHaveAttribute("data-variant", "ghost");
    expect(backButton).toHaveAttribute("data-size", "icon-xs");
    const headerToken = screen.getByText("{{chat.recent}}");
    expect(headerToken).toHaveAttribute("title", "{{chat.recent}}");
    expect(headerToken).toHaveClass("truncate");
    const firstParameterInput = screen.getByRole("spinbutton", {
      name: "variables.parameterForBlock:chat.recent:turns:Opening",
    });
    expect(firstParameterInput).toHaveFocus();
    expect(firstParameterInput).toHaveValue(3);
    expect(firstParameterInput).toHaveAttribute(
      "title",
      "variables.parameterForBlock:chat.recent:turns:Opening",
    );
    expect(
      screen.getByRole("button", {
        name: "variables.insertConfiguredVariableForBlock:chat.recent:Opening",
      }),
    ).toHaveAttribute(
      "title",
      "variables.insertConfiguredVariableForBlock:chat.recent:Opening",
    );
    const configuredPreview = screen.getByText("{{chat.recent(turns=3)}}");
    expect(configuredPreview).toHaveAttribute(
      "title",
      "variables.configuredPreviewForBlock:chat.recent:{{chat.recent(turns=3)}}:Opening",
    );
    expect(configuredPreview).toHaveAccessibleName(
      "variables.configuredPreviewForBlock:chat.recent:{{chat.recent(turns=3)}}:Opening",
    );
    const insertConfiguredButton = screen.getByRole("button", {
      name: "variables.insertConfiguredVariableForBlock:chat.recent:Opening",
    });
    expect(insertConfiguredButton).toHaveAccessibleDescription("{{chat.recent(turns=3)}}");

    await user.clear(firstParameterInput);
    await user.type(firstParameterInput, "7");

    expect(insertConfiguredButton).toHaveAccessibleDescription("{{chat.recent(turns=7)}}");

    await user.click(backButton);

    const restoredSearchInput = screen.getByRole("textbox", {
      name: "variables.searchForBlock:Opening",
    });
    expect(restoredSearchInput).toHaveFocus();
    expect(
      screen.getByRole("button", {
        name: "variables.collapseNamespaceForBlock:variables.ns.chat:1:Opening",
      }),
    ).toHaveAttribute("aria-expanded", "true");
  });

  it("clears parameter configuration when the variable scope changes", async () => {
    const user = userEvent.setup();
    const onInsert = vi.fn();
    server.use(
      http.get("/api/v1/prompts/variables", ({ request }) => {
        const scope = new URL(request.url).searchParams.get("scope");

        if (scope === "social") {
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
                    scopes: ["social"],
                    parameters: null,
                  },
                ],
              },
            ],
          });
        }

        return HttpResponse.json({
          namespaces: [
            {
              namespace: "chat",
              description_key: "variables.ns.chat",
              variables: [
                {
                  key: "recent",
                  full_key: "chat.recent",
                  description_key: "variables.chat.recent",
                  scopes: ["chat"],
                  parameters: [
                    {
                      name: "turns",
                      type: "int",
                      default: "3",
                      min_value: 1,
                      max_value: 20,
                      description_key: "variables.chat.recent.turns",
                    },
                  ],
                },
              ],
            },
          ],
        });
      }),
    );

    const { rerender } = render(<VariablePicker scope="chat" onInsert={onInsert} />);

    await user.click(screen.getByRole("button", { name: "variables.insert" }));
    const namespaceButton = await screen.findByRole("button", {
      name: "variables.expandNamespace:variables.ns.chat:1",
    });
    await user.click(namespaceButton);
    await user.click(
      screen.getByRole("button", {
        name: "variables.configureVariableFor:chat.recent",
      }),
    );

    expect(
      screen.getByRole("button", {
        name: "variables.insertConfiguredVariableFor:chat.recent",
      }),
    ).toBeInTheDocument();

    rerender(<VariablePicker scope="social" onInsert={onInsert} />);

    await waitFor(() => {
      expect(
        screen.queryByRole("button", {
          name: "variables.insertConfiguredVariableFor:chat.recent",
        }),
      ).not.toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: "variables.insert" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    await user.click(screen.getByRole("button", { name: "variables.insert" }));

    expect(await screen.findByText("variables.ns.system")).toBeInTheDocument();
    expect(screen.queryByText("{{chat.recent}}")).not.toBeInTheDocument();
    expect(onInsert).not.toHaveBeenCalled();
  });

  it("keeps long block-target trigger labels compact without losing the full action", () => {
    const longTitle = "Opening instructions for a very long relationship continuity prompt";
    const visibleLabel = `variables.insertIntoBlockShort:${longTitle}`;
    render(<VariablePicker scope="chat" targetTitle={longTitle} onInsert={vi.fn()} />);

    const trigger = screen.getByRole("button", {
      name: `variables.insertForBlock:${longTitle}`,
    });
    const visibleLabelNode = within(trigger).getByText(visibleLabel);

    expect(trigger).toHaveAttribute("title", `variables.insertForBlock:${longTitle}`);
    expect(trigger).toHaveClass("max-w-[12rem]", "min-w-0");
    expect(visibleLabelNode).toHaveClass("min-w-0", "truncate");
  });

  it("localizes multi-parameter variable count badges", async () => {
    const user = userEvent.setup();
    server.use(
      http.get("/api/v1/prompts/variables", () =>
        HttpResponse.json({
          namespaces: [
            {
              namespace: "chat",
              description_key: "variables.ns.chat",
              variables: [
                {
                  key: "recent",
                  full_key: "chat.recent",
                  description_key: "variables.chat.recent",
                  scopes: ["chat"],
                  parameters: [
                    {
                      name: "turns",
                      type: "int",
                      default: "3",
                      min_value: 1,
                      max_value: 20,
                      description_key: "variables.chat.recent.turns",
                    },
                    {
                      name: "format",
                      type: "string",
                      default: "compact",
                      min_value: null,
                      max_value: null,
                      description_key: "variables.chat.recent.format",
                    },
                  ],
                },
              ],
            },
          ],
        }),
      ),
    );

    render(<VariablePicker scope="chat" onInsert={vi.fn()} />);

    await user.click(screen.getByRole("button", { name: "variables.insert" }));
    const namespaceButton = await screen.findByRole("button", {
      name: "variables.expandNamespace:variables.ns.chat:1",
    });
    await user.click(namespaceButton);

    const parameterCountBadge = screen.getByText("variables.parameterCountMany:2");
    expect(parameterCountBadge).toHaveAttribute("title", "variables.parameterCountMany:2");
  });

  it("names direct variable insertion actions with the variable key", async () => {
    const user = userEvent.setup();
    const onInsert = vi.fn();
    server.use(
      http.get("/api/v1/prompts/variables", () =>
        HttpResponse.json({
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
        }),
      ),
    );

    render(<VariablePicker scope="chat" targetTitle="Opening" onInsert={onInsert} />);

    await user.click(screen.getByRole("button", { name: "variables.insertForBlock:Opening" }));
    const namespaceButton = await screen.findByRole("button", {
      name: "variables.expandNamespaceForBlock:variables.ns.system:1:Opening",
    });
    expect(namespaceButton).toHaveAttribute(
      "title",
      "variables.expandNamespaceForBlock:variables.ns.system:1:Opening",
    );
    await user.click(namespaceButton);

    const variableButton = screen.getByRole("button", {
      name: "variables.insertVariableForBlock:system.date:Opening",
    });
    expect(variableButton).toHaveAttribute(
      "title",
      "variables.insertVariableForBlock:system.date:Opening",
    );
    const variableToken = screen.getByText("{{system.date}}");
    expect(variableToken).toHaveAttribute("title", "{{system.date}}");
    expect(variableToken).toHaveClass("truncate");
    const variableDescription = screen.getByText("variables.system.date");
    expect(variableDescription).toHaveAttribute("title", "variables.system.date");
    expect(variableDescription).toHaveClass("truncate");

    await user.click(variableButton);

    expect(onInsert).toHaveBeenCalledWith("system.date");
  });
});
