from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
    for width in [390,1280]:
        page=browser.new_page(viewport={'width':width,'height':900})
        page.goto(Path('docs/index.html').resolve().as_uri())
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        page.click('#toggle')
        page.wait_for_function("document.querySelector('#dash').naturalWidth>0")
        page.click('#toggle')
        page.wait_for_function("document.querySelector('#dash').naturalWidth>0")
        page.wait_for_function("document.querySelector('video').readyState>=2")
        page.close()
    browser.close()
