"""Capture actual dashboard screenshots from a running synthetic-data instance."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--url",default="http://127.0.0.1:8080")
    p.add_argument("--out",type=Path,default=Path("docs/screenshots"))
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch()
        page=browser.new_page(viewport={"width":1440,"height":960}, device_scale_factor=1)
        errors=[]
        page.on("pageerror",lambda err:errors.append(str(err)))
        page.goto(a.url)
        page.wait_for_function("document.getElementById('message').textContent === 'Report updated'")
        assert page.locator("#kpis .kpi").count()==4
        assert page.locator("#resourceRows tr").count()==6
        page.screenshot(path=str(a.out/"overview.png"))
        page.locator("#resources").scroll_into_view_if_needed()
        page.screenshot(path=str(a.out/"resources-and-insights.png"))
        page.select_option("#platform","Gemini")
        page.get_by_role("button",name="Apply filters").click()
        page.wait_for_function("document.querySelectorAll('#resourceRows tr').length===1")
        page.screenshot(path=str(a.out/"platform-filter.png"))
        page.select_option("#platform","")
        page.get_by_role("button",name="Apply filters").click()
        page.wait_for_function("document.querySelectorAll('#resourceRows tr').length===6")
        for category in ("Acquisition","Outcomes","Operations","Economics","Trends","Data quality"):
            page.select_option("#report-category",category)
            container=page.locator("#report-library")
            assert container.locator(".library-card").count()>0
            container.screenshot(path=str(a.out/("library-"+category.lower().replace(" ","-")+".png")))
        if errors:
            raise RuntimeError(errors)
        browser.close()
if __name__=="__main__":
    main()
