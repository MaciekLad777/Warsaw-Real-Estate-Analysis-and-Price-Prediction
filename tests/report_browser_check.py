"""Browser acceptance checks for the actual frozen report, updated and legacy views."""
import argparse
import csv
import json
from pathlib import Path
from playwright.sync_api import sync_playwright


def verify(url, output, browser_path=None):
    output.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,executable_path=browser_path)
        desktop=browser.new_context(viewport={'width':1440,'height':1000},accept_downloads=True,permissions=['clipboard-read','clipboard-write'])
        page=desktop.new_page()
        errors=[]
        page.on('pageerror',lambda error: errors.append(str(error)))
        page.goto(url+'/demo/2026-12-20/',wait_until='networkidle')
        page.wait_for_selector('.offer')
        page.wait_for_function("!document.getElementById('asking-chart').hidden && !document.getElementById('deed-chart').hidden")
        assert 'frozen product demonstration' in page.locator('#edition-label').inner_text().lower()
        assert page.locator('[data-mode=peer]').get_attribute('aria-pressed')=='true'
        rows=page.evaluate("async () => { const response=await fetch('candidates.json'); if (!response.ok) throw new Error('Candidate data unavailable'); return response.json(); }")
        expected=[x for x in rows if x.get('peer_signal')=='concordant']
        assert len(expected)==62
        assert '62 matching observations' in page.locator('#result-count').inner_text()
        assert page.locator('.offer').count()==7
        page.screenshot(path=str(output/'desktop-overview.png'))
        page.locator('#opportunities').scroll_into_view_if_needed()
        page.screenshot(path=str(output/'desktop-finder.png'))
        page.locator('#example-search').click()
        expected=[x for x in expected if x['total_price_reference']<=800000 and 40<=x['area_m2']<=80]
        assert expected
        assert f'{len(expected)} matching observations' in page.locator('#result-count').inner_text()
        example_diversified=page.locator('.offer').count()
        page.locator('#diversify-filter').uncheck()
        page.locator('#sort-filter').select_option('price')
        assert page.locator('.offer').count()==min(len(expected),12)
        first=int(page.locator('.offer').first.get_attribute('data-row'))
        assert rows[first]['total_price_reference']==min(x['total_price_reference'] for x in expected)
        with page.expect_download() as downloaded:
            page.locator('#download').click()
        with open(downloaded.value.path(),encoding='utf-8-sig',newline='') as f:
            exported=list(csv.DictReader(f))
        assert len(exported)==len(expected)
        assert all(float(row['total_price_reference'])<=800000 and 40<=float(row['area_m2'])<=80 and row['peer_signal']=='concordant' for row in exported)
        assert [float(row['total_price_reference']) for row in exported]==sorted(float(row['total_price_reference']) for row in exported)
        page.locator('#share-search').click()
        page.wait_for_function("document.getElementById('search-feedback').textContent.length > 0")
        link=page.evaluate('navigator.clipboard.readText()')
        assert 'view=peer' in link and 'budget=800000' in link
        page.locator('.compare-toggle').nth(0).check();page.locator('.compare-toggle').nth(11).check()
        assert page.locator('#comparison-tray').is_visible()
        assert page.locator('#compare-count').inner_text()=='2 / 3'
        assert page.locator('.compare-table thead th').count()==3
        page.locator('#comparison-tray').scroll_into_view_if_needed()
        page.screenshot(path=str(output/'desktop-comparison.png'))
        page.locator('.compare-toggle').nth(5).check()
        assert page.locator('#compare-count').inner_text()=='3 / 3'
        assert page.locator('.compare-toggle').nth(1).is_disabled()
        page.locator('#clear-compare').click()
        assert not page.locator('#comparison-tray').is_visible()
        page.locator('#area-min').fill('85'); page.locator('#area-max').fill('40')
        assert page.locator('#filter-error').is_visible() and page.locator('#download').is_disabled()
        page.locator('#reset-filters').click()
        assert page.locator('#budget-filter').input_value()=='' and not page.locator('#filter-error').is_visible()
        page.locator('[data-mode=priority]').click()
        assert '0 matching observations' in page.locator('#result-count').inner_text()
        assert page.locator('#download').is_disabled() and page.locator('.empty-state').is_visible()
        page.locator('[data-mode=context]').click()
        assert '2,125 matching observations' in page.locator('#result-count').inner_text()
        initial=page.locator('.offer').count()
        page.locator('#show-more').click()
        assert page.locator('.offer').count()>initial
        page.locator('[data-mode=peer]').click()
        page.locator('#asking-ranges button[data-range="13"]').click()
        assert page.locator('#asking-ranges button[data-range="13"]').get_attribute('aria-pressed')=='true'
        page.locator('#asking-chart').focus();page.keyboard.press('Home')
        assert '2026-09-27' in page.locator('#asking-detail').inner_text()
        page.keyboard.press('End')
        assert '2026-12-20' in page.locator('#asking-detail').inner_text()
        page.locator('#asking-legend button[data-series="raw_index"]').click()
        assert page.locator('#asking-legend button[data-series="raw_index"]').get_attribute('aria-pressed')=='false'
        page.locator('#deed-ranges button[data-range="12"]').click()
        assert page.locator('#deed-ranges button[data-range="12"]').get_attribute('aria-pressed')=='true'
        page.locator('#market').evaluate("element => element.scrollIntoView({block:'start'})")
        page.screenshot(path=str(output/'desktop-market.png'))
        page.locator('#district-sort').select_option('name')
        page.locator('.district-link').first.click()
        district=page.locator('#district-filter').input_value()
        assert district and all(rows[int(card.get_attribute('data-row'))]['district']==district for card in page.locator('.offer').all())
        page.goto(url+'/demo/2026-12-20/?view=peer&budget=800000&min=40&max=80&sort=price#opportunities',wait_until='networkidle')
        assert page.locator('#budget-filter').input_value()=='800000' and page.locator('#sort-filter').input_value()=='price'
        assert f'{len(expected)} matching observations' in page.locator('#result-count').inner_text()
        assert not errors,errors

        mobile=browser.new_context(viewport={'width':390,'height':844},device_scale_factor=1,is_mobile=True,has_touch=True)
        mp=mobile.new_page();mp.on('pageerror',lambda error:errors.append(str(error)))
        mp.goto(url+'/demo/2026-12-20/',wait_until='networkidle')
        mp.wait_for_selector('.offer')
        assert mp.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        mp.screenshot(path=str(output/'mobile-overview.png'),full_page=False)
        mp.locator('#opportunities').scroll_into_view_if_needed()
        mp.screenshot(path=str(output/'mobile-finder.png'),full_page=False)
        mp.locator('.offer').first.scroll_into_view_if_needed()
        mp.screenshot(path=str(output/'mobile-offer.png'),full_page=False)
        mp.locator('.compare-toggle').first.check()
        assert mp.locator('#comparison-tray').is_visible()
        assert mp.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        mp.locator('#clear-compare').click()
        assert not errors,errors
        mp.set_viewport_size({'width':320,'height':750})
        assert mp.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
        mp.close();mobile.close()

        page.goto(url+'/weeks/2026-12-20/',wait_until='networkidle')
        page.wait_for_selector('.offer')
        assert page.locator('[data-mode=legacy]').is_visible() and not page.locator('[data-mode=peer]').count()
        assert page.locator('#demo-link').is_visible()
        assert page.locator('#valuation-health-panel').is_hidden()
        page.locator('[data-mode=legacy]').click()
        assert '2,093 matching observations' in page.locator('#result-count').inner_text()
        page.goto(url+'/archive.html',wait_until='networkidle')
        assert page.get_by_role('link',name='Interactive product demo ↗').is_visible()
        assert page.get_by_role('link',name='Latest weekly report →').is_visible()
        page.screenshot(path=str(output/'archive.png'))
        page.route('**/candidates.json',lambda route:route.abort())
        page.route('**/weekly_offer_index.csv',lambda route:route.abort())
        page.goto(url+'/demo/2026-12-20/',wait_until='networkidle')
        assert 'Comparison data unavailable' in page.locator('#result-count').inner_text()
        assert page.locator('#asking-fallback').is_visible()
        assert page.locator('#download').is_disabled()
        assert not errors,errors
        browser.close()
    result={'frozen_concordant_units':62,'initial_diversified_count':7,'example_matched_units':len(expected),'example_diversified_count':example_diversified,
            'verified':['peer view','legacy view','budget/area filters','invalid and empty states','sort','CSV row equivalence',
                         'comparison selection and three-unit cap','show more','copied link and shareable query restoration','chart keyboard and toggles',
                         'district navigation','mobile overflow','archive navigation','fetch failure fallback']}
    (output/'ui-validation.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--browser-path')
    args=parser.parse_args()
    verify(args.url.rstrip('/'),args.output,args.browser_path)
