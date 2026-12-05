from pathlib import Path

from gxp.api.app import app, templates


def test_template_and_offline_assets():
    assert app.docs_url is None
    template = templates.get_template("desk.html")
    html = template.render(view="intake", user=(5,"demo"), csrf="test")
    assert 'action="/intake"' in html
    for path in Path("src/gxp/api/templates").glob("*.html"):
        assert "https://" not in path.read_text("utf-8") and "http://" not in path.read_text("utf-8")
