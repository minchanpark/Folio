from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser=p.chromium.launch(channel='chrome',headless=True)
    page=browser.new_page(viewport={'width':1240,'height':960})
    page.on('pageerror',lambda x:print('ERROR',x))
    page.goto('http://127.0.0.1:8765/',timeout=20000)
    page.wait_for_selector('#slide img')
    assert page.locator('#slide img').evaluate('el=>el.naturalWidth')>0
    page.click('[data-mode="B"]')
    page.select_option('#wide','1')
    page.select_option('#case','10')
    page.fill('#query','캐시와 운영체제의 LRU 교체 대상은 각각 뭐야?')
    page.select_option('#scope','CR')
    page.click('button.primary')
    page.wait_for_function('document.querySelector("#msg").textContent.includes("완료")')
    print(page.locator('#results').inner_text()[:230])
    page.locator('#results [data-id="C50"]').click()
    page.locator('#links [data-id="R12"]').click()
    assert page.locator('#page').input_value()=='R12'
    page.set_viewport_size({'width':390,'height':850})
    print('mobile width',page.evaluate('document.documentElement.scrollWidth'))
    browser.close()
