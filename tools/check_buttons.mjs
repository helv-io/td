import { chromium } from "playwright";

const url = process.argv[2] || "http://127.0.0.1:8090/?map=0";
const browser = await chromium.launch({ headless: true, args: ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
await page.addInitScript(() => localStorage.setItem("td.hint.v1", "1"));
await page.goto(url, { waitUntil: "networkidle" });
await page.waitForFunction(() => window.__tdBoard?.impl?.plots?.length, null, { timeout: 60000 });
await page.waitForTimeout(1600);
await page.locator('.dock .tower-card[data-kind="0"]').click();
const spot = await page.evaluate(() => {
  const plot = window.__tdBoard.impl?.plots?.[4];
  return window.__tdBoard.screenOf(plot.col, plot.row);
});
await page.mouse.click(spot.x, spot.y);
await page.waitForTimeout(200);
await page.waitForTimeout(300);
await page.mouse.click(spot.x, spot.y);
await page.waitForTimeout(400);
await page.locator("#btn-pause").click();
await page.waitForTimeout(200);
const pause = await page.evaluate(() => ({
  label: document.getElementById("btn-pause").querySelector(".btn-label").textContent,
  icon: document.getElementById("btn-pause").querySelector(".btn-icon").getAttribute("src"),
}));
if (pause.label !== "Play" || !/icon-play\.webp$/.test(pause.icon)) {
  console.error("pause button did not switch to Play", pause);
  process.exit(1);
}
await page.locator("#btn-speed").click();
await page.waitForTimeout(200);
const speed = await page.locator("#btn-speed .btn-label").textContent();
if (speed !== "2x") {
  console.error("speed button did not switch to 2x", speed);
  process.exit(1);
}

const bad = await page.evaluate(() => {
  const missing = [];
  for (const btn of document.querySelectorAll("button")) {
    const style = getComputedStyle(btn);
    if (style.display === "none" || style.visibility === "hidden" || btn.closest("[hidden]")) continue;
    const img = btn.querySelector("img");
    const text = (btn.innerText || "").trim();
    if (img && (!img.complete || img.naturalWidth < 2)) missing.push(`${btn.id || btn.className}: icon failed`);
    else if (!img && !text && !btn.getAttribute("aria-label")) missing.push(`${btn.id || btn.className}: no icon or label`);
  }
  return missing;
});
await browser.close();
if (bad.length) {
  console.error(bad.join("\n"));
  process.exit(1);
}
console.log("buttons ok");
