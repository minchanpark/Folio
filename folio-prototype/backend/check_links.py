"""Read-only corpus audit. Counts are directional and do not measure semantic accuracy."""

from .concepts import page_links, upload_links
from .library import checked, files


def main():
    docs = files()
    scope = [doc["id"] for doc in docs]
    for key in scope:
        checked(key)
    pages = {
        (doc["id"], page): {
            item["id"]: item for item in page_links(doc["id"], page, scope)
        }
        for doc in docs
        for page in range(1, doc["count"] + 1)
    }
    links = 0
    for (doc, page), items in pages.items():
        for key, item in items.items():
            assert (item["source"]["doc"], item["source"]["page"]) == (doc, page)
            targets = item["targets"]
            assert len(targets) == item["count"] == len({t["doc"] for t in targets})
            for hit in [item["source"], *targets]:
                assert any(
                    " ".join(term.casefold().split()) in hit["excerpt"].casefold()
                    for term in item["terms"]
                ), (key, hit)
            for hit in targets:
                assert hit["doc"] != doc
                assert key in pages[hit["doc"], hit["page"]], (key, hit)
                links += 1
    for doc in scope:
        for item in upload_links(doc, scope)["concepts"]:
            assert item["id"] in pages[doc, item["source"]["page"]]
    print(
        f"{len(docs)} PDFs, {len(pages)} pages, {sum(bool(row) for row in pages.values())} linked pages"
    )
    print(
        f"{len(set().union(*pages.values()))} distinct concepts, {sum(map(len, pages.values()))} page-concept pairs, {links} directional links"
    )


if __name__ == "__main__":
    main()
