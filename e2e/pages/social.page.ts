import type { Page, Locator } from "@playwright/test";

export class SocialPage {
  readonly page: Page;
  readonly momentsTab: Locator;
  readonly diaryTab: Locator;
  readonly characterAvatars: Locator;
  readonly momentCards: Locator;
  readonly diaryCalendar: Locator;
  readonly diaryEntry: Locator;

  constructor(page: Page) {
    this.page = page;
    this.momentsTab = page.getByRole("button", { name: /moments|朋友圈/i }).first();
    this.diaryTab = page.getByRole("button", { name: /diary|日记/i }).first();
    this.characterAvatars = page.locator(".character-avatar, [data-testid='character-avatars']");
    this.momentCards = page.locator("[data-testid='moment-card'], .moment-card");
    this.diaryCalendar = page.locator("[data-testid='diary-calendar'], .diary-calendar");
    this.diaryEntry = page.locator("[data-testid='diary-entry'], .diary-entry");
  }

  async goto() {
    await this.page.goto("/social");
  }

  async switchToMoments() {
    await this.momentsTab.click();
  }

  async switchToDiary() {
    await this.diaryTab.click();
  }

  async selectCharacter(index: number) {
    const avatar = this.characterAvatars.locator("button, img").nth(index);
    await avatar.click();
  }

  async likeMoment(index: number) {
    const card = this.momentCards.nth(index);
    const likeBtn = card.getByRole("button", { name: /like|赞/i }).first();
    await likeBtn.click();
  }

  async commentOnMoment(index: number, text: string) {
    const card = this.momentCards.nth(index);
    const commentBtn = card.getByRole("button", { name: /comment|评论/i }).first();
    await commentBtn.click();
    const input = card.locator("input, textarea").last();
    await input.fill(text);
    await input.press("Enter");
  }
}
