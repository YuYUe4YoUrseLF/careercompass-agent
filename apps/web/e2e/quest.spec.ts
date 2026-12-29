import { readFile } from "node:fs/promises";
import { expect, test, type Page } from "@playwright/test";

const PHONE_WIDTH = 390;

/** With mobile emulation the layout viewport grows to fit overflowing content, so compare with the
 *  device width itself rather than window.innerWidth. */
async function expectNoHorizontalOverflow(page: Page, where: string) {
  const width = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(width, `horizontal overflow on ${where}`).toBeLessThanOrEqual(PHONE_WIDTH);
}

async function answeredCount(page: Page): Promise<number> {
  const bar = page.getByRole("progressbar", { name: "答题进度" });
  await expect(bar).toBeVisible();
  return Number(await bar.getAttribute("aria-valuenow"));
}

/** Answer the settled screen and wait for the next one to finish replacing it. */
async function answerCurrent(page: Page, step: number): Promise<string> {
  const previous = await page.locator("[data-quest-current]").getAttribute("data-quest-current");
  const kind = await clickCurrentAnswer(page, step);
  await settle(page, previous);
  return kind;
}

async function clickCurrentAnswer(page: Page, step: number): Promise<string> {
  const proceed = page.getByRole("button", { name: "继续", exact: true });
  if (await proceed.isVisible().catch(() => false)) {
    await proceed.click();
    return "interlude";
  }
  const chests = page.getByRole("button", { name: "确认这三个领域" });
  if (await chests.isVisible().catch(() => false)) {
    for (const name of ["人工智能与大模型", "产品、交互与前端", "数据与分析"]) {
      await page.getByRole("button", { name, exact: true }).click();
    }
    await chests.click();
    return "rank";
  }
  const likert = page.getByRole("group").first();
  if (await likert.isVisible().catch(() => false)) {
    const labels = ["完全就是我", "像我", "有点像我", "有点不像我", "不像我"];
    await likert.getByRole("button", { name: labels[step % labels.length], exact: true }).click();
    return "likert";
  }
  // condition / scenario / clarify: the option rows
  const options = page.locator("button[data-option]");
  const n = await options.count();
  await options.nth(step % Math.max(n, 1)).click();
  return "choice";
}

async function settle(page: Page, previous?: string | null) {
  await page.waitForFunction((oldStep) => {
    if (window.location.pathname.startsWith("/result/")) return true;
    const quest = document.querySelector("[data-quest-current]");
    const rendered = quest?.querySelector("[data-quest-step]");
    const current = quest?.getAttribute("data-quest-current");
    return Boolean(
      current && current !== oldStep && quest?.getAttribute("aria-busy") === "false"
      && rendered?.getAttribute("data-quest-step") === current,
    );
  }, previous ?? null);
}

test("standard quest on a phone: no overflow, refresh keeps progress, result, poster download", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /找到适合你的\s*计算机职业方向/ })).toBeVisible();
  await expectNoHorizontalOverflow(page, "home");
  await page.getByRole("link", { name: "开始测评" }).click();
  await expect(page).toHaveURL(/\/quest/);

  const seen = new Set<string>();
  let refreshed = false;
  for (let step = 0; step < 90 && !/\/result\//.test(page.url()); step++) {
    await settle(page);
    if (/\/result\//.test(page.url())) break;
    await expectNoHorizontalOverflow(page, `quest step ${step}`);

    // once a likert question has been answered: reload and expect the same question count
    if (!refreshed && seen.has("likert") && step > 8) {
      const before = await answeredCount(page);
      expect(new URL(page.url()).searchParams.has("s")).toBe(false);
      await page.reload();
      await settle(page);
      expect(await answeredCount(page)).toBe(before);
      refreshed = true;
    }
    seen.add(await answerCurrent(page, step));
  }
  expect(refreshed).toBe(true);
  expect(seen.has("likert") && seen.has("rank") && seen.has("choice")).toBe(true);

  await expect(page).toHaveURL(/\/result\//, { timeout: 20_000 });
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByRole("heading", { level: 2, name: "你的方向" })).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("结果仅供参考，不构成职业建议。").first()).toBeVisible();
  await expectNoHorizontalOverflow(page, "result");

  const portrait = page.locator('img[src*="/assets/ip/full/"]');
  await expect(portrait).toHaveCount(1);
  await expect.poll(() => portrait.evaluate((image: HTMLImageElement) => image.naturalWidth)).toBe(1024);

  // the decision record is in Chinese and shows no raw trace keywords
  await page.getByText("Agent 的决策记录").click();
  const trace = await page.locator("details ol").innerText();
  expect(trace).toContain("开场：");
  expect(trace).not.toMatch(/\b(core|followup|resolve|intake):/);

  // clicking the button really downloads a PNG
  const [download] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "下载结果海报" }).click(),
  ]);
  expect(download.suggestedFilename()).toMatch(/^careercompass-.+\.png$/);
  const png = await readFile(await download.path());
  expect(png.subarray(0, 8).toString("hex")).toBe("89504e470d0a1a0a");
  expect([png.readUInt32BE(16), png.readUInt32BE(20)]).toEqual([1080, 1920]);
});

test("an unfinished quest is offered for resumption instead of being replaced", async ({ page }) => {
  await page.goto("/quest?mode=quick");
  for (let step = 0; step < 6; step++) {
    await settle(page);
    await answerCurrent(page, step);
  }
  await settle(page);
  const before = await answeredCount(page);
  expect(before).toBeGreaterThan(0);

  await page.goto("/quest?mode=quick");
  await expect(page.getByRole("button", { name: "继续上次的测评" })).toBeVisible();
  await page.getByRole("button", { name: "继续上次的测评" }).click();
  await settle(page);
  expect(await answeredCount(page)).toBe(before);
});

test("class codex lists 22 classes with full knowledge cards", async ({ page }) => {
  await page.goto("/classes");
  await expect(page.locator("main li button[data-card]")).toHaveCount(22);
  const avatars = page.locator('main img[src*="/assets/ip/avatar/"]');
  await expect(avatars).toHaveCount(22);
  await expect.poll(() => avatars.evaluateAll((images: HTMLImageElement[]) =>
    images.filter((image) => image.complete && image.naturalWidth === 256).length
  )).toBe(22);
  await expectNoHorizontalOverflow(page, "codex");
  await page.locator("main li button[data-card]").first().click();
  for (const title of ["日常工作", "核心技能", "成长路径", "入门任务"]) {
    await expect(page.getByRole("heading", { name: title, exact: true })).toBeVisible();
  }
});

test("shared quest URL cannot resume another browser's answers", async ({ page, browser }) => {
  await page.goto("/quest?mode=quick");
  await settle(page);
  if ((await answerCurrent(page, 1)) === "interlude") await answerCurrent(page, 1);
  expect(await answeredCount(page)).toBeGreaterThan(0);
  const shared = page.url();
  expect(new URL(shared).searchParams.has("s")).toBe(false);
  const other = await browser.newPage();
  try {
    await other.goto(shared);
    await settle(other);
    expect(await answeredCount(other)).toBe(0);
    if (await other.getByRole("button", { name: "继续", exact: true }).isVisible()) {
      await answerCurrent(other, 0);
    }
    await expect(other.locator("button[data-option]").first()).toBeVisible();
    expect(await answeredCount(other)).toBe(0);
    await expect(other.locator('button[aria-pressed="true"]')).toHaveCount(0);
  } finally {
    await other.close();
  }
});
