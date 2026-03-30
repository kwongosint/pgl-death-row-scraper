import asyncio
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import pandas as pd
import datetime
import os

async def run_scraper():
    async with async_playwright() as p:
        # 1. Launch a 'Headless' browser (no visible window)
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent="PebbleGooseBot/1.0 (Public Interest Research)")
        page = await context.new_page()

        # 2. The Target URL (Example: Florida DOC or a News Roster)
        target_url = "https://www.dc.state.fl.us/offenderinfo/deathrow.aspx" # Replace with your current target
        print(f"[*] Navigating to {target_url}...")
        
        try:
            # Navigate and wait until the network is idle (JS has finished loading)
            await page.goto(target_url, wait_until="networkidle", timeout=60000)
            
            # 3. Handle 'Adversarial' UI (Pop-ups/Disclaimers)
            # If a site has an 'I Agree' button, you'd uncomment the line below:
            # await page.click("button:has-text('Agree')")
            
            # Get the rendered HTML source
            content = await page.content()
            
            # 4. Hand off to BeautifulSoup
            soup = BeautifulSoup(content, "lxml")
            
            # 5. The Forensic Extraction
            # We look for the <table> tag. You'll need to inspect the site to find the right class.
            table = soup.find("table") 
            
            records = []
            if table:
                rows = table.find_all("tr")
                for row in rows[1:]:  # Skip the header row
                    cols = row.find_all("td")
                    if len(cols) > 0:
                        # Map the columns to your Data Schema
                        data = {
                            "inmate_name": cols[0].text.strip(),
                            "id_number": cols[1].text.strip() if len(cols) > 1 else "N/A",
                            "race_sex": cols[2].text.strip() if len(cols) > 2 else "N/A",
                            "county": cols[4].text.strip() if len(cols) > 4 else "N/A",
                            "scraped_at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            "source": target_url
                        }
                        records.append(data)
            
            # 6. Save the Data
            if records:
                df = pd.DataFrame(records)
                # If file exists, append; otherwise, create new
                output_file = "death_row_master.csv"
                df.to_csv(output_file, index=False)
                print(f"[+] Successfully scraped {len(records)} inmates.")
            else:
                print("[!] No records found. Check if the CSS selectors have changed.")

        except Exception as e:
            print(f"[!] Error during scraping: {e}")
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(run_scraper())