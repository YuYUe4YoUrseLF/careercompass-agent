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

/** Answer whatever the current screen asks, picking deterministic options. Returns the screen kind. */
async function answerCurrent(page: Page, step: number): Promise<string> {
  const proceed = page.getByRole("button", { name: "继续前进" });
  if (await proceed.isVisible().catch(() => false)) {
    await proceed.click();
    return "interlude";
  }
  const chests = page.getByRole("button", { name: "打开这三个宝箱" });
  if (await chests.isVisible().catch(() => false)) {
    for (const name of ["会思考的水晶", "彩绘画布", "数据矿石"]) {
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
  // condition / scenario / clarify: the option buttons inside the question card
  const options = page.locator(".sticker button.btn");
  const n = await options.count();
  await options.nth(step % Math.max(n, 1)).click();
  return "choice";
}

async function settle(page: Page) {
  await page.waitForLoadState("networkidle");
  await page.waitForTimeout(350); // let the screen transition settle
}

test("standard quest on a phone: no overflow, refresh keeps progress, result, poster download", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /码途转职所/ })).toBeVisible();
  await expectNoHorizontalOverflow(page, "home");
  await page.getByRole("link", { name: /标准试炼/ }).click();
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
      await expect(page).toHaveURL(/\/quest\?s=/);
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
  await expect(page.getByText("转职宣言")).toBeVisible({ timeout: 20_000 });
  await expect(page.getByText("结果仅供参考，不构成职业建议。").first()).toBeVisible();
  await expectNoHorizontalOverflow(page, "result");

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
  await expect(page.getByRole("button", { name: "继续上次的试炼" })).toBeVisible();
  await page.getByRole("button", { name: "继续上次的试炼" }).click();
  await settle(page);
  expect(await answeredCount(page)).toBe(before);
});

test("class codex lists 22 classes with full knowledge cards", async ({ page }) => {
  await page.goto("/classes");
  await expect(page.locator("main li button.sticker")).toHaveCount(22);
  await expectNoHorizontalOverflow(page, "codex");
  await page.locator("main li button.sticker").first().click();
  for (const title of ["日常工作", "核心技能", "成长路径", "新手任务"]) {
    await expect(page.getByRole("heading", { name: title, exact: true })).toBeVisible();
  }
});
