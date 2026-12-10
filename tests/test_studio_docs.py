"""The Studio "Hướng dẫn" screen serves docs/*.md, docs/image/* and the HTML reports in docs/html/*."""

from sim_engine.studio.api import docs_list, handle_docs


class FakeHandler:
    def __init__(self):
        self.sent, self.error = None, None

    def _send(self, body, ctype="application/json"):
        self.sent = (body, ctype)

    def send_error(self, code):
        self.error = code


def test_lists_guide_with_title():
    docs = {d["name"]: d["title"] for d in docs_list()}
    assert docs["guide_vi"].startswith("Hiểu SimEngine")


def test_hides_upstream_readme():
    assert "upstream_README" not in {d["name"] for d in docs_list()}
    h = FakeHandler()
    handle_docs(h, "/studio/docs/upstream_README.md")
    assert h.error == 404 and h.sent is None


def test_serves_markdown_and_images():
    h = FakeHandler()
    handle_docs(h, "/studio/docs/guide_vi.md")
    assert h.sent[1] == "text/markdown" and h.sent[0].startswith("# ")
    h = FakeHandler()
    handle_docs(h, "/studio/docs/image/guide_vi_1.svg")
    assert h.sent[1] == "image/svg+xml" and h.sent[0].startswith(b"<svg")


def test_rejects_paths_outside_docs():
    for path in ("/studio/docs/../config.py", "/studio/docs/image/../../config.py", "/studio/docs/missing.md"):
        h = FakeHandler()
        handle_docs(h, path)
        assert h.error == 404 and h.sent is None, path


def test_train_stats_served_and_wellformed():
    import json

    from sim_engine.studio.api import handle_train_stats

    h = FakeHandler()
    handle_train_stats(h)
    data = json.loads(h.sent[0])
    ids = {e["id"] for e in data["experiments"]}
    assert data["baseline_id"] in ids and data["n_seeds"] == 774
    for e in data["experiments"]:
        for kind in ("ball", "box"):
            assert e[kind] is None or 0 <= e[kind] <= data["n_seeds"], e
            for part in ("near", "far"):
                v = e[f"{kind}_{part}"]
                assert v is None or 0 <= v <= data[f"{part}_total"], e


def test_reports_with_html_version_are_listed_and_served():
    kinds = {d["name"]: d["kind"] for d in docs_list()}
    assert kinds["so_tay_lerobot_tay_that"] == "html" and kinds["guide_vi"] == "md"
    h = FakeHandler()
    handle_docs(h, "/studio/docs/html/so_tay_lerobot_tay_that.html")
    assert h.sent[1] == "text/html" and b"<html" in h.sent[0]
    h = FakeHandler()
    handle_docs(h, "/studio/docs/html/../../config.py")
    assert h.error == 404 and h.sent is None


def test_doc_svgs_are_valid_xml():
    # SVG sai cú pháp (thẻ tự đóng rồi lại có thẻ đóng) thì trình duyệt không vẽ: đã gặp ở guide_vi_1/2.svg
    import xml.dom.minidom
    from sim_engine import paths
    for svg in (paths.DOCS / "image").glob("*.svg"):
        xml.dom.minidom.parseString(svg.read_bytes())
