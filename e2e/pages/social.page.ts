import type { Locator, Page } from "@playwright/test";

export class SocialPage {
  readonly page: Page;
  readonly heading: Locator;
  readonly storiesBar: Locator;
  readonly allCharactersButton: Locator;
  readonly diaryEntryButton: Locator;
  readonly calendarEntryButton: Locator;
  readonly composeButton: Locator;
  readonly generateMomentButton: Locator;
  readonly momentsFeed: Locator;
  readonly momentCards: Locator;
  readonly emptyMomentsText: Locator;
  readonly characterAvatarButtons: Locator;

  constructor(page: Page) {
    this.page = page;
    this.heading = page.getByRole("heading", { level: 1 });
    this.storiesBar = page.locator('[data-module="social"] header');
    this.allCharactersButton = page.getByRole("button", { name: /all characters|全部角色|全部/i });
    this.diaryEntryButton = page.getByRole("button", { name: /diary|日记/i });
    this.calendarEntryButton = page.getByRole("button", { name: /calendar|日历/i });
    this.composeButton = page.getByRole("button", { name: /compose|创建|发布/i });
    this.generateMomentButton = page.getByRole("button", { name: /generate|生成/i });
    this.momentsFeed = page.locator('[data-module="social"] main, [data-module="social"] > div').last();
    this.momentCards = page.locator("article");
    this.emptyMomentsText = page.getByText(/no moments|暂无动态|empty|等待新记录|动态广场/i).first();
    this.characterAvatarButtons = page
      .locator('[data-module="social"] .social-stories-surface button[aria-pressed]')
      .filter({ hasNotText: /^全部$/ });
  }

  async goto() {
    await this.page.goto("/social", { waitUntil: "domcontentloaded" });
    await this.heading.waitFor({ state: "visible", timeout: 15_000 });
  }

  async openDiary() {
    await this.diaryEntryButton.click({ timeout: 10_000 });
  }

  async openCalendar() {
    await this.calendarEntryButton.click({ timeout: 10_000 });
  }

  async hasMoments() {
    const emptyVisible = await this.emptyMomentsText.isVisible().catch(() => false);
    if (emptyVisible) return false;
    return (await this.momentCards.count()) > 0;
  }

  async likeMoment(index: number) {
    const card = this.momentCards.nth(index);
    await card.getByRole("button").first().click({ timeout: 10_000 });
  }
}
