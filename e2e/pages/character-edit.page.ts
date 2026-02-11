import type { Locator, Page } from "@playwright/test";

export class CharacterEditPage {
  readonly page: Page;
  readonly backButton: Locator;
  readonly breadcrumb: Locator;
  readonly nameInput: Locator;
  readonly saveButton: Locator;
  readonly saveSuccessMessage: Locator;
  readonly saveErrorMessage: Locator;
  readonly memoryRecallToggle: Locator;
  readonly memoryWriteToggle: Locator;
  readonly memoryRecallVisibleToggle: Locator;
  readonly memoryWriteVisibleToggle: Locator;
  readonly loadingIndicator: Locator;

  constructor(page: Page) {
    this.page = page;

    // Back button is the ghost icon button with an ArrowLeft icon in the header
    this.backButton = page.locator("button").filter({ has: page.locator("svg.lucide-arrow-left") }).first();

    // Breadcrumb text: "Settings / Edit Character" or "设置 / 编辑角色"
    this.breadcrumb = page.getByText(/设置 \/|Settings \//i).first();

    // Name input is inside a Card with a Label reading "名称" or "Name".
    // Use div.space-y-1 to scope within the label+input wrapper and avoid
    // matching the hidden file input from AvatarUploader.
    this.nameInput = page
      .locator("div.space-y-1")
      .filter({ has: page.getByText(/^(名称|Name)$/) })
      .locator("input")
      .first();

    // Save button
    this.saveButton = page.getByRole("button", { name: /^(保存|Save)$/i }).first();

    // Save feedback messages
    this.saveSuccessMessage = page.locator(".text-green-600").first();
    this.saveErrorMessage = page.locator(".text-destructive").first();

    // Loading state
    this.loadingIndicator = page.getByText(/加载中|Loading/i).first();

    // Memory toggle switches - locate by the label text adjacent to each switch.
    // Each toggle row is: div > (div with Label + desc) + Switch
    // We target the parent div containing the label, then find the switch role within it.
    this.memoryRecallToggle = page
      .locator("div.flex")
      .filter({ hasText: /^.*(记忆回忆|Memory Recall).*$/ })
      .filter({ hasNot: page.getByText(/记忆写入|Memory Write/i) })
      .getByRole("switch")
      .first();

    this.memoryWriteToggle = page
      .locator("div.flex")
      .filter({ hasText: /^.*(记忆写入|Memory Write).*$/ })
      .filter({ hasNot: page.getByText(/记忆回忆|Memory Recall/i) })
      .getByRole("switch")
      .first();

    this.memoryRecallVisibleToggle = page
      .locator("div.flex")
      .filter({ hasText: /召回状态可见|Recall status visible/i })
      .getByRole("switch")
      .first();

    this.memoryWriteVisibleToggle = page
      .locator("div.flex")
      .filter({ hasText: /写入状态可见|Write status visible/i })
      .getByRole("switch")
      .first();
  }

  async goto(characterId: string) {
    await this.page.goto(`/settings/characters/${characterId}`, {
      waitUntil: "domcontentloaded",
    });
    // Wait for loading to complete: either the name input appears or loading disappears
    await this.nameInput.waitFor({ state: "visible", timeout: 20_000 });
  }

  async getName(): Promise<string> {
    return await this.nameInput.inputValue();
  }

  async setName(name: string) {
    await this.nameInput.clear();
    await this.nameInput.fill(name);
  }

  async save() {
    await this.saveButton.click();
  }

  async waitForSaveSuccess(timeout = 10_000) {
    await this.saveSuccessMessage.waitFor({ state: "visible", timeout });
  }

  async getToggleState(toggle: Locator): Promise<boolean> {
    const state = await toggle.getAttribute("data-state");
    return state === "checked";
  }
}
