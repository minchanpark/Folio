"""Check real text clicks, page changes, two originals and a new import in Chrome."""

from pathlib import Path
import json
import re
import subprocess
import sqlite3
import tempfile
import uuid

from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:5173/"
with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    tab = browser.new_page(viewport={"width": 1440, "height": 900})
    tab.set_default_timeout(8000)
    errors = []
    tab.on("pageerror", lambda e: errors.append(str(e)))
    q = tab.locator

    def shot(name):
        tab.wait_for_timeout(400)
        tab.screenshot(path=ROOT / "data" / (name + ".png"))

    def concept_selector(key):
        return "[data-concept-id=" + json.dumps(key, ensure_ascii=False) + "]"

    def click_concept(key):
        mark = concept_selector(key)
        box = q(mark + " .fr-concept-line").first.bounding_box()
        tab.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        tab.mouse.move(10, 10)
        expect(q(".fr-concept-active" + mark)).to_have_count(1)

    def concepts(doc, page, docs):
        response = tab.request.get(
            URL + f"api/concepts/{doc}/{page}",
            params={"scope": ",".join(docs)},
        )
        assert response.ok
        return response.json()["concepts"]

    def lru_link(items, target_doc=None):
        candidates = [
            c
            for c in items
            if any(t.casefold() in {"lru", "least recently used"} for t in c["terms"])
            and (
                target_doc is None or any(t["doc"] == target_doc for t in c["targets"])
            )
        ]
        assert candidates, "The fixture must link its replacement-policy term"
        return min(candidates, key=lambda c: (c["label"].casefold() != "lru", c["id"]))

    def set_page(field, page):
        field.fill(str(page))
        field.press("Enter")
        expect(field).to_have_value(str(page))

    name = "Folio-" + uuid.uuid4().hex[:10] + ".pdf"
    saved = ROOT / "data/uploads" / name
    try:
        tab.goto(URL)
        library = tab.request.get(URL + "api/library").json()
        docs = {d["id"]: d for d in library}
        ids = {d["name"]: d["id"] for d in library}
        source, target = ids["09-caches.pdf"], ids["replace.pdf"]
        q(".tree").get_by_role("button", name="09-caches.pdf", exact=True).click()
        set_page(q(".fr-pages input"), 50)
        q('[aria-label="50쪽 본문"] .fr-concept-line').first.wait_for()
        items = concepts(source, 50, docs)
        concept = lru_link(items, target)
        key, label = concept["id"], concept["label"]
        hit = next(t for t in concept["targets"] if t["doc"] == target)
        # Activate the intended concept explicitly even when additional imports alter ranking.
        chip = q(".linkChips button").filter(
            has_text=re.compile("^" + re.escape(label) + r"\d+$")
        )
        chip.click()
        q(".panelTabs:visible button").last.click()
        expect(q(".fc-composer")).to_be_visible()
        click_concept(key)
        expect(q(".branchMap b")).to_have_text(label)
        expect(q(".linkCard")).to_have_count(concept["count"])
        q(".askLink button").click()
        expect(q(".fc-quote")).to_contain_text(label)
        q(".panelTabs:visible button").first.click()
        target_file = docs[target]["name"]
        card = q(".linkCard").filter(has=tab.get_by_title(target_file, exact=True))
        card.locator(".openPair").click()
        expect(q(".bridgeChip span")).to_have_text(label)
        group = (docs[target]["course"] or "").strip()
        caption = (
            group if group and group not in {"미분류", "추가한 자료"} else target_file
        )
        expect(q(".bridgeSide small").last).to_have_text(f"{caption} · {hit['page']}쪽")
        q(".bridgeChip button").hover()
        expect(q(".threadLine path").first).to_be_visible()
        expect(q(".fr-concept-active" + concept_selector(key))).to_have_count(2)
        shot("links-pair")
        q(".bridgeChip button").click()
        tab.mouse.move(10, 10)
        expect(q(".bridgeChip button")).to_have_attribute("aria-pressed", "true")
        before = q(".threadLine path").first.get_attribute("d")
        q(".pane").first.get_by_role("button", name="확대", exact=True).click()
        expect(q(".threadLine path").first).not_to_have_attribute("d", before)
        expect(q(".threadLine g")).to_have_css("opacity", "1")
        q(".pane").first.get_by_role("button", name="페이지 맞춤", exact=True).click()
        set_page(q(".fr-pages input").last, 1)
        common = {c["id"] for c in items} & {c["id"] for c in concepts(target, 1, docs)}
        if common:
            expect(q(".bridgeChip span")).to_have_text(
                re.compile(
                    "^(?:"
                    + "|".join(
                        re.escape(c["label"]) for c in items if c["id"] in common
                    )
                    + ")$"
                )
            )
        else:
            expect(q(".bridge")).to_contain_text("공통 개념 미확인")
        q(".compareEnd").click()
        set_page(q(".fr-pages input"), 49)
        new_items = concepts(source, 49, docs)
        if new_items:
            expect(q(".linkChips button")).to_have_count(len(new_items))
        else:
            expect(q(".linkStatus")).to_contain_text("찾지 못했어요")
            expect(q(".fr-concept-line")).to_have_count(0)
        print("Inline links, AI, both sides and navigation passed.", flush=True)

        subprocess.run(
            [
                "pdfseparate",
                "-f",
                "50",
                "-l",
                "50",
                ROOT.parent / "sources/09-caches.pdf",
                Path(tmp) / "%d.pdf",
            ],
            check=True,
        )
        pdf = Path(tmp) / name
        pdf.write_bytes((Path(tmp) / "50.pdf").read_bytes() + f"\n% {name}\n".encode())
        q(".addPdf").click()
        with tab.expect_file_chooser() as chooser:
            q(".drop").click()
        with tab.expect_response(
            lambda response: response.url == URL + "api/upload", timeout=120000
        ) as uploaded:
            chooser.value.set_files(pdf)
        result = uploaded.value.json()["connections"]
        added = lru_link(result["concepts"], target)
        label, key = added["label"], added["id"]
        q(".discoverySummary").wait_for(timeout=90000)
        expect(q(".discoverySummary")).to_contain_text(
            f"기존 자료 {result['documents']}개"
        )
        if result["courses"]:
            expect(q(".discoverySummary")).to_contain_text(
                f"{result['courses']}개 과목"
            )
        else:
            expect(q(".discoverySummary")).not_to_contain_text("개 과목")
        shot("links-upload")
        q(".discoveryList>div").filter(
            has=q("b").filter(has_text=re.compile("^" + re.escape(label) + r"\s*\d+$"))
        ).locator(".openPair").click()
        expect(q(".bridgeChip span")).to_have_text(label)
        expect(q(".fr-concept-active" + concept_selector(key))).to_have_count(2)
        expect(q(".fr-docname").first).to_have_text(name)
        q(".compareEnd").click()
        tab.set_viewport_size({"width": 390, "height": 844})
        expect(q(".linksPane")).not_to_be_visible()
        tab.wait_for_timeout(350)
        click_concept(key)
        expect(q(".linkCard").first).to_be_visible()
        q(".linkCard").filter(has=tab.get_by_title(target_file, exact=True)).locator(
            ".openPair"
        ).click()
        expect(q(".fr-concept-active" + concept_selector(key))).to_have_count(2)
        shot("links-phone")
        assert not errors, errors
        print("New PDF upload discovery, direct comparison and mobile passed.")
    except Exception:
        print(errors)
        shot("links-failed")
        raise
    finally:
        browser.close()
        with sqlite3.connect(ROOT / "data/folio.db") as db:
            db.execute(
                "DELETE FROM pages WHERE doc IN (SELECT id FROM docs WHERE path=?)",
                (str(saved),),
            )
            db.execute("DELETE FROM docs WHERE path=?", (str(saved),))
        saved.unlink(missing_ok=True)
