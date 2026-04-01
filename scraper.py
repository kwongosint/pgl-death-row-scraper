import asyncio
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup
import pandas as pd
import datetime
import os

async def run_scraper():
    async with async_playwright() as p:
        # 1. Launch a 'Headless' browser
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent="PebbleGooseBot/1.0 (Public Interest Research)")
        page = await context.new_page()

        # 2. The Target URL
        target_url = "https://pubapps.fdc.myflorida.com/OffenderSearch/deathrowroster.aspx"
        print(f"[*] Navigating to {target_url}...")
        
        try:
            # 3. Navigate and wait until the network is idle
            await page.goto(target_url, wait_until="networkidle", timeout=60000)
            await page.wait_for_selector ("table") # Wait for one table to load 
            
            # Get the rendered HTML source
            content = await page.content()
            
            # 4. Hand off to BeautifulSoup
            soup = BeautifulSoup(content, "lxml")
            
            # 5. Forensic Extraction: Find the table that actually contains 'Inmate Name'
            table = None
            for t in soup.find_all("table"):
                if "Inmate Name" in t.get_text():
                    table = t
                    break
            
            records = []
            if table:
                rows = table.find_all("tr")
                print(f"[*] Found table with {len(rows)} rows.")
                for row in rows:
                    cols = row.find_all("td")
                    # Florida's row usually has at least 5-9 columns
                    if len(cols) >= 5:
                        name_cell = cols[0].get_text(strip=True)
                        # Skip the header row
                        if "Inmate Name" in name_cell or not name_cell:
                            continue
                            
                        data = {
                            "inmate_name": name_cell,
                            "dc_number": cols[1].get_text(strip=True),
                            "race_sex": cols[2].get_text(strip=True),
                            "county": cols[8].get_text(strip=True) if len(cols) > 8 else "Unknown",
                            "scraped_at": datetime.datetime.now().strftime("%Y-%m-%d")
                        }
                        records.append(data)
                
                # 6. Save the Data
                if records:
                    df = pd.DataFrame(records)
                    output_file = "death_row_master.csv"
                    df.to_csv(output_file, index=False)
                    print(f"[+] Successfully scraped {len(records)} inmates.")
                else:
                    print("[!] No records found. Check if the CSS selectors have changed.")
            else:
                print("[!] Could not find the data table on the page.")

        except Exception as e:
            print(f"[!] Error during scraping: {e}")
        
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(run_scraper())