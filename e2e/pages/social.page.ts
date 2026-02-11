import type { Locator, Page } from "@playwright/test";

export class SocialPage {
  readonly page: Page;
  readonly momentsTab: Locator;
  readonly diaryTab: Locator;
  readonly momentCards: Locator;
  readonly emptyMomentsText: Locator;
  /** Character avatar buttons inside the scrollable row */
  readonly characterAvatarButtons: Locator;

  constructor(page: Page) {
    this.page = page;
    this.momentsTab = page.getByRole("tab", { name: /moments|动态/i }).first();
    this.diaryTab = page.getByRole("tab", { name: /diary|日记/i }).first();
    this.momentCards = page.locator("article");
    this.emptyMomentsText = page.getByText(/暂无动态|no moments/i).first();
    // The character avatar row renders buttons with aria-label=<character name>
    // inside a flex container with scrollbar-none. Target buttons that contain
    // an avatar (span with role="img" from the Avatar component).
    this.characterAvatarButtons = page.locator(
      "button.flex.flex-col.items-center"
    );
  }

  async goto() {
    await this.page.goto("/social", { waitUntil: "domcontentloaded" });
    // Wait for the page heading to confirm the page has rendered
    await this.page
      .getByRole("heading", { level: 1 })
      .waitFor({ state: "visible", timeout: 15_000 });
  }

  async switchToDiary() {
    await this.diaryTab.waitFor({ state: "visible", timeout: 10_000 });
    await this.diaryTab.click({ timeout: 10_000 });
  }

  async hasMoments() {
    const emptyVisible = await this.emptyMomentsText.isVisible().catch(() => false);
    if (emptyVisible) return false;
    const count = await this.momentCards.count();
    return count > 0;
  }

  async likeMoment(index: number) {
    const card = this.momentCards.nth(index);
    const likeBtn = card.locator("button").first();
    await likeBtn.click({ timeout: 10_000 });
  }
}

