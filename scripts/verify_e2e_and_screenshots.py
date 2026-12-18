r"""End-to-end Playwright browser verification and screenshot capture for all 4 DBES apps.

Uses the locally installed Google Chrome / Microsoft Edge binary without external downloads.
Reads local demo credentials from D:\DBES\.runtime\LOCAL_DEMO_CREDENTIALS.txt.
"""

import argparse
from pathlib import Path
import re
import sys

from playwright.sync_api import sync_playwright
import pyotp

ROOT = Path(r"D:\DBES")
SHOTS = ROOT / "screenshots"
CRED_FILE = ROOT / ".runtime" / "LOCAL_DEMO_CREDENTIALS.txt"
CHROME_EXE = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
EDGE_EXE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")


def load_demo_creds() -> dict:
    txt = CRED_FILE.read_text(encoding="utf-8")
    voter_pw = re.search(r"Advocate Accounts Password\s*:\s*(\S+)", txt).group(1)
    officer_pw = re.search(r"Scrutiny Officers Password\s*:\s*(\S+)", txt).group(1)
    admin_pw = re.search(r"Admins & Auditors Password\s*:\s*(\S+)", txt).group(1)
    scr_totp = re.search(r"scrutiny\.gba@dbes\.demo\s*\|\s*TOTP Secret:\s*(\S+)", txt).group(1)
    adm_totp = re.search(r"admin\.gba@dbes\.demo\s*\|\s*TOTP Secret:\s*(\S+)", txt).group(1)
    return {
        "voter_pw": voter_pw,
        "officer_pw": officer_pw,
        "admin_pw": admin_pw,
        "scr_totp": scr_totp,
        "adm_totp": adm_totp,
    }


def main(include_voter: bool) -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    creds = load_demo_creds()
    browser_exe = str(CHROME_EXE if CHROME_EXE.exists() else EDGE_EXE)

    errors: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=browser_exe, headless=True)
        context = browser.new_context(viewport={"width": 1366, "height": 900})
        page = context.new_page()
        page.on("pageerror", lambda err: errors.append(f"pageerror: {err}"))

        # 1. DBES Public Portal (:3001)
        page.goto("http://127.0.0.1:3001", wait_until="networkidle")
        page.wait_for_selector("text=Ghaziabad Bar Association")
        page.screenshot(path=str(SHOTS / "01_public_home_en.png"), full_page=True)

        # Toggle Hindi
        page.get_by_role("button", name="हिन्दी").click()
        page.wait_for_selector("text=गाज़ियाबाद बार एसोसिएशन")
        page.screenshot(path=str(SHOTS / "02_public_home_hi.png"), full_page=True)
        page.get_by_role("button", name="English").click()
        page.wait_for_selector("text=Ghaziabad Bar Association")

        # Candidate Directory
        page.get_by_role("button", name="Candidate Directory").click()
        page.wait_for_selector("text=Adv. Arjun Dev Chaudhary")
        page.screenshot(path=str(SHOTS / "03_public_candidates.png"), full_page=True)

        # Authorized Voter Roll
        page.get_by_role("button", name="Authorized Voter Roll").click()
        page.wait_for_selector("text=Authorized Public Roll Extract")
        page.screenshot(path=str(SHOTS / "04_public_voter_roll.png"), full_page=True)

        # Results & Archive
        page.get_by_role("button", name="Results & Archive").click()
        page.wait_for_selector("text=Simulated Turnout")
        page.screenshot(path=str(SHOTS / "05_public_results.png"), full_page=True)

        # Mobile responsive screenshot
        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_role("button", name="Public Home").click()
        page.wait_for_selector("text=Ghaziabad Bar Association")
        page.screenshot(path=str(SHOTS / "06_public_mobile_responsive.png"), full_page=True)
        page.set_viewport_size({"width": 1366, "height": 900})

        # 2. DBES Scrutiny Portal (:3002)
        page.goto("http://127.0.0.1:3002", wait_until="networkidle")
        page.fill('input[type="email"]', "scrutiny.gba@dbes.demo")
        page.fill('input[type="password"]', creds["officer_pw"])
        page.fill('input[placeholder="6-digit code"]', pyotp.TOTP(creds["scr_totp"]).now())
        page.get_by_role("button", name="Sign In").click()
        page.wait_for_selector("text=Verified Advocates")
        page.screenshot(path=str(SHOTS / "07_scrutiny_dashboard.png"), full_page=True)

        page.get_by_role("button", name="Advocate Scrutiny").click()
        page.wait_for_selector("text=Authorized Human Eligibility Decision")
        page.get_by_role("button", name="Run Advisory Discrepancy Check").click()
        page.wait_for_selector("text=Advisory discrepancy check completed")
        page.screenshot(path=str(SHOTS / "08_scrutiny_advocate_review.png"), full_page=True)

        page.get_by_role("button", name="Appeals").click()
        page.wait_for_selector("text=Preserved Prior Decision Snapshot")
        page.screenshot(path=str(SHOTS / "09_scrutiny_appeals.png"), full_page=True)

        # 3. DBES Audit & Admin Portal (:3003)
        page.goto("http://127.0.0.1:3003", wait_until="networkidle")
        page.fill('input[type="email"]', "admin.gba@dbes.demo")
        page.fill('input[type="password"]', creds["admin_pw"])
        page.fill('input[placeholder="6-digit code"]', pyotp.TOTP(creds["adm_totp"]).now())
        page.get_by_role("button", name="Sign In", exact=True).click()
        page.wait_for_selector("text=PostgreSQL Health")
        page.screenshot(path=str(SHOTS / "10_admin_health_backups.png"), full_page=True)

        page.get_by_role("button", name="Dual Corrections").click()
        page.wait_for_selector("text=Request Non-Destructive Correction")
        page.screenshot(path=str(SHOTS / "11_admin_dual_corrections.png"), full_page=True)

        page.get_by_role("button", name="Audit & Security").click()
        page.get_by_role("button", name="Verify SHA-256 Audit Chain").click()
        page.wait_for_selector("text=Audit Chain VERIFIED")
        page.screenshot(path=str(SHOTS / "12_admin_audit_chain.png"), full_page=True)

        # 4. DBES Voter Flutter Web (:3004)
        if include_voter:
            page.set_viewport_size({"width": 430, "height": 900})
            page.goto("http://127.0.0.1:3004", wait_until="networkidle")
            page.wait_for_timeout(4000)
            # Activate Flutter web semantics if needed for accessible automation
            sem_btn = page.locator("flt-semantics-placeholder")
            if sem_btn.count() > 0:
                sem_btn.first.dispatch_event("click")
                page.wait_for_timeout(1200)
            page.screenshot(path=str(SHOTS / "13_voter_signin_mobile.png"))

            # Click Email TextField, type email, Tab to Password field, type password, submit
            page.mouse.click(215, 250)
            page.wait_for_timeout(300)
            page.keyboard.type("advocate.arjun@dbes.demo")
            page.keyboard.press("Tab")
            page.wait_for_timeout(300)
            page.keyboard.type(creds["voter_pw"])
            page.wait_for_timeout(300)
            page.keyboard.press("Tab")
            page.wait_for_timeout(200)
            page.keyboard.press("Enter")
            page.wait_for_timeout(3500)
            page.screenshot(path=str(SHOTS / "14_voter_profile_mobile.png"))

            # Navigate to Elections tab in bottom bar
            page.mouse.click(160, 868)
            page.wait_for_timeout(1500)
            page.screenshot(path=str(SHOTS / "15_voter_elections_mobile.png"))

        browser.close()

    if errors:
        print("E2E ERRORS:", errors)
        sys.exit(1)
    print(f"E2E verification and screenshots completed cleanly in {SHOTS}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--include-voter", action="store_true")
    args = parser.parse_args()
    main(include_voter=args.include_voter)
