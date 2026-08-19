import type { Locator, Page } from "@playwright/test";

export class SocialPage {
  readonly page: Page;
  readonly heading: Locator;
  readonly discoverySubnav: Locator;
  readonly momentsNavigation: Locator;
  readonly diaryNavigation: Locator;
  readonly actionsButtons: Locator;
  readonly momentsFeed: Locator;
  readonly momentCards: Locator;
  readonly emptyMomentsText: Locator;
  readonly journalTimeline: Locator;

  constructor(page: Page) {
    this.page = page;
    this.heading = page.getByRole("heading", { level: 1 });
    this.discoverySubnav = page.getByRole("complementary", {
      name: /discovery navigation|发现导航/i,
    });
    this.momentsNavigation = page.getByRole("button", { name: /^(moments|动态)$/i });
    this.diaryNavigation = page.getByRole("button", { name: /^(diary|日记)$/i });
    this.actionsButtons = page.getByRole("button", {
      name: /discovery actions|发现页操作/i,
    });
    this.momentsFeed = page.locator(".social-discovery-page");
    this.momentCards = this.momentsFeed.locator("article");
    this.emptyMomentsText = page.getByText(
      /no moments|暂无动态|no journals|还没有日记|等待新记录|动态广场/i,
    ).first();
    this.journalTimeline = page.locator(".journal-timeline");
  }

  async goto() {
    await this.page.goto("/social", { waitUntil: "domcontentloaded" });
    await this.heading.waitFor({ state: "visible", timeout: 15_000 });
  }

  async clickFirstVisible(locator: Locator) {
    const count = await locator.count();
    for (let index = 0; index < count; index += 1) {
      const candidate = locator.nth(index);
      if (await candidate.isVisible().catch(() => false)) {
        await candidate.click({ timeout: 10_000 });
        return;
      }
    }
    throw new Error("No visible discovery control was found");
  }

  async openActions() {
    await this.clickFirstVisible(this.actionsButtons);
  }

  async openDiary() {
    await this.clickFirstVisible(this.diaryNavigation);
  }

  async openCalendar() {
    await this.openActions();
    await this.page.getByRole("menuitem", { name: /calendar|纪念日历/i }).click();
  }

  async selectFirstCharacter() {
    await this.openActions();
    const characterOptions = this.page.getByRole("menuitemradio").filter({
      hasNotText: /^(all|全部)$/i,
    });
    await characterOptions.first().click();
  }

  async hasMoments() {
    const emptyVisible = await this.emptyMomentsText.isVisible().catch(() => false);
    if (emptyVisible) return false;
    return (await this.momentCards.count()) > 0;
  }

  async likeMoment(index: number) {
    await this.momentCards.nth(index).getByRole("button").first().click({ timeout: 10_000 });
  }
}
