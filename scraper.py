import asyncio
import csv
import random
from playwright.async_api import async_playwright
from bs4 import BeautifulSoup

# --- PGL MASTER STATE REGISTRY ---
STATE_CONFIGS = {
    "alabama": {"url": "https://www.doc.alabama.gov/DeathRow.aspx", "marker": "Inmate Name", "cols": {"name": 1, "id": 0, "race_sex": 3, "county": 8}},
    "arizona": {"url": "https://corrections.az.gov/death-row", "marker": "Inmate #", "cols": {"last": 4, "first": 5, "id": 1, "ethnic": 7, "county": 3}},
    "arkansas": {"url": "https://doc.arkansas.gov/correction/inmates/death-row/", "marker": "ADC Number", "cols": {"name": 1, "id": 0, "race_sex": 3, "county": 5}},
    "california": {"url": "https://www.cdcr.ca.gov/capital-punishment/condemned-inmate-list-secure-request/", "marker": "Last Name", "cols": {"name": 0, "id": 1, "race_sex": 2, "county": 7}},
    "florida": {"url": "https://pubapps.fdc.myflorida.com/OffenderSearch/deathrowroster.aspx", "marker": "Inmate Name", "cols": {"name": 0, "id": 1, "race_sex": 2, "county": 8}},
    "georgia": {"url": "https://gdc.georgia.gov/gdc-reports/death-row-roster", "marker": "Last Name", "cols": {"name": 0, "id": 1, "race_sex": 4, "county": 5}},
    "kentucky": {"url": "https://corrections.ky.gov/Pages/DeathRowInmates.aspx", "marker": "Inmate Name", "cols": {"name": 0, "id": 1, "race_sex": 2, "county": 3}},
    "mississippi": {"url": "https://www.mdoc.ms.gov/general-public/death-row-inmates", "marker": "MDOC #", "cols": {"name": 1, "id": 0, "race_sex": 2, "county": 3}},
    "missouri": {"url": "https://doc.mo.gov/rehabilitation/institutional-services/death-row", "marker": "Name", "cols": {"name": 0, "id": 1, "race_sex": 2, "county": 3}},
    "nevada": {"url": "https://doc.nv.gov/Inmates/Death_Row/Roster/", "marker": "Name", "cols": {"name": 0, "id": 1, "race_sex": 2, "county": 3}},
    "north_carolina": {"url": "https://www.dac.nc.gov/divisions-and-sections/institutions/death-penalty/death-row-roster", "marker": "DOC #", "cols": {"name": 2, "id": 1, "race_sex": 4, "county": 6}},
    "ohio": {"url": "https://drc.ohio.gov/death-row", "marker": "Inmate Name", "cols": {"name": 0, "id": 1, "race_sex": 2, "county": 4}},
    "oklahoma": {"url": "https://oklahoma.gov/doc/offender-info/death-row.html", "marker": "Last Name", "cols": {"name": 0, "id": 1, "race_sex": 2, "county": 4}},
    "south_dakota": {"url": "https://doc.sd.gov/about/faq/deathrow.aspx", "marker": "Name", "cols": {"name": 0, "id": 1, "race_sex": 2, "county": 3}},
    "texas": {"url": "https://www.tdcj.texas.gov/death_row/dr_offenders_on_dr.html", "marker": "TDCJ Number", "cols": {"name": 2, "id": 0, "race_sex": 4, "county": 6}}
}

async def scrape_state(browser, state_name, config):
    print(f"[*] PGL TARGETING: {state_name.upper()}...")
    context = await browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/123.0.0.0")
    page = await context.new_page()
    
    try:
        # Increase timeout to 90s for slow government networks
        await page.goto(config["url"], wait_until="networkidle", timeout=90000)
        
        # KEY FIX: Wait for the specific marker to appear in the text before scraping
        # This prevents the "Marker not found" error on Arizona and Georgia
        try:
            await page.wait_for_function(f"() => document.body.innerText.includes('{config['marker']}')", timeout=20000)
        except:
            print(f"[!] Warning: Marker '{config['marker']}' not detected in text for {state_name}. Attempting blind scrape.")

        content = await page.content()
        soup = BeautifulSoup(content, "lxml")
        
        # Find the table that actually contains the marker
        target_table = None
        for t in soup.find_all("table"):
            if config["marker"].lower() in t.get_text().lower():
                target_table = t
                break

        if not target_table:
            print(f"[!] Shield active on {state_name}: Marker not found.")
            return []

        results = []
        for row in target_table.find_all("tr")[1:]: 
            cols = row.find_all("td")
            if len(cols) > max(config["cols"].values()):
                if state_name == "arizona":
                    # Mapped to the table on your screen: Last (4), First (5)
                    name = f"{cols[4].get_text(strip=True)}, {cols[5].get_text(strip=True)}"
                    race_sex = cols[7].get_text(strip=True)
                else:
                    name = cols[config['cols']['name']].get_text(strip=True)
                    race_sex = cols[config['cols']['race_sex']].get_text(strip=True)
                
                results.append({
                    "state": state_name.capitalize(),
                    "inmate_name": name,
                    "dc_number": cols[config["cols"]["id"]].get_text(strip=True),
                    "race_sex": race_sex,
                    "county": cols[config["cols"]["county"]].get_text(strip=True) if "county" in config["cols"] else "N/A"
                })
        print(f"[+] Secured {len(results)} records for {state_name}")
        return results
    except Exception as e:
        print(f"[!] {state_name} Error: {str(e)[:70]}")
        return []
    finally:
        await page.close()

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        master_list = []
        for state, config in STATE_CONFIGS.items():
            data = await scrape_state(browser, state, config)
            master_list.extend(data)
            await asyncio.sleep(random.uniform(3, 6))
            
        if master_list:
            with open("pgl_master_roster.csv", "w", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=master_list[0].keys())
                writer.writeheader()
                writer.writerows(master_list)
            print(f"\n[DONE] PGL Database Updated: {len(master_list)} total inmates.")
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())