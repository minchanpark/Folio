"""Use an isolated browser profile; remove only this test's generated chat."""

from playwright.sync_api import expect, sync_playwright
from pathlib import Path
import uuid, sqlite3, os

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:5173/"
tag = uuid.uuid4().hex[:6]
turns = set()


def event(req):
    if req.url == URL + "api/ask":
        turns.add(req.post_data_json["thread"])


with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    # Exercise first use without touching the live library or sending a file.
    empty_tab = browser.new_page()
    empty_tab.route("**/api/library", lambda route: route.fulfill(json=[]))
    empty_tab.goto(URL)
    expect(empty_tab.get_by_role("heading", name="첫 PDF를 추가하세요")).to_be_visible()
    with empty_tab.expect_file_chooser():
        empty_tab.locator(".drop").click()
    empty_tab.close()

    tab = browser.new_page(viewport={"width": 1440, "height": 900})
    tab.set_default_timeout(15000)
    errors = []
    tab.on("pageerror", lambda e: errors.append(str(e)))
    tab.on("request", event)

    def shot(name):
        tab.screenshot(path=str(ROOT / "data" / (name + ".png")))

    def b(name):
        return tab.get_by_role("button", name=name, exact=True).first

    try:
        tab.goto(URL)
        tab.locator(".tree").get_by_role(
            "button", name="09-caches.pdf", exact=True
        ).click()
        page_number = tab.get_by_role("textbox", name="현재 페이지")
        page_number.fill("50")
        page_number.press("Enter")
        tab.wait_for_selector('.fr-sheet[aria-label="50쪽 본문"] .fr-text-layer span')
        tab.wait_for_selector(".linkCard")
        tab.wait_for_timeout(420)
        shot("home")
        print("home", tab.locator(".fr-pages input").input_value(), flush=True)
        if os.getenv("ONLYHOME"):
            quit()
        b("페이지 북마크").click()
        tab.locator(".library nav button").nth(1).click()
        assert "50쪽" in tab.locator(".dialog").inner_text()
        tab.keyboard.press("Escape")
        tab.keyboard.press("Meta+k")
        tab.locator(".deskSearch input").fill("LRU")
        tab.wait_for_selector(".searchHit")
        tab.keyboard.press("Escape")
        # Choose the exact fixture document and page via the compare picker.
        b("문서 비교").click()
        tab.locator(".dialog .deskResult").filter(has_text="replace.pdf").click()
        other_page = tab.locator(".pane").last.get_by_role(
            "textbox", name="현재 페이지"
        )
        other_page.fill("12")
        other_page.press("Enter")
        expect(other_page).to_have_value("12")
        tab.wait_for_selector(".pane:nth-child(2) .fr-concept-active .fr-concept-line")
        tab.wait_for_timeout(450)
        print(
            "split",
            tab.locator(".fr-pages input").evaluate_all("(els)=>els.map(e=>e.value)"),
            flush=True,
        )
        shot("compare")
        b("비교 종료").click()
        tab.wait_for_timeout(550)

        def drag():
            span = tab.locator(".fr-text-layer span").filter(has_text="LRU").first
            rect = span.bounding_box()
            tab.mouse.move(rect["x"] + 1, rect["y"] + rect["height"] * 0.55)
            tab.mouse.down()
            tab.mouse.move(
                rect["x"] + rect["width"] - 2,
                rect["y"] + rect["height"] * 0.55,
                steps=9,
            )
            tab.mouse.up()
            tab.wait_for_selector(".fr-actions")

        drag()
        shot("select")
        tab.locator(".fr-actions").get_by_text("질문", exact=True).click()
        assert "LRU" in tab.locator(".fc-quote").inner_text()
        tab.locator(".fc-composer textarea").fill("선택한 부분에서 어떤 대상을 교체해?")
        b("질문 보내기").click()
        tab.wait_for_selector(".fc-tools", timeout=90000)
        print("answer", tab.locator(".fc-answer").inner_text()[:240], flush=True)
        shot("answer")
        b("노트에 저장").click()
        b("검색 과정").click()
        tab.locator(".fc-source button").first.click()
        b("새 대화").click()
        b("대화 기록").click()
        tab.get_by_text("선택한 부분에서 어떤 대상을 교체해?", exact=True).first.click()
        tab.wait_for_selector(".fc-tools")
        tab.locator(".library nav button").nth(2).click()
        assert "LRU" in tab.locator(".dialog").inner_text()
        tab.keyboard.press("Escape")
        tab.reload()
        tab.wait_for_selector(".fr-sheet canvas")
        assert (
            tab.locator(".library nav button").nth(2).locator("small").inner_text()
            == "1"
        )
        for w, h in [(1280, 760), (1024, 768), (390, 844)]:
            tab.set_viewport_size({"width": w, "height": h})
            tab.wait_for_timeout(400)
            shot("view" + str(w))
        assert not errors, errors
        print("Browser checks passed")
    except Exception:
        print("errors", errors)
        shot("failed")
        raise
    finally:
        browser.close()
        with sqlite3.connect(ROOT / "data/folio.db") as db:
            for thread in turns:
                db.execute("delete from turns where thread=?", (thread,))
