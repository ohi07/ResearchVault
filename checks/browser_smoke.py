"""Run only on the disposable CI library after Compose starts."""
import io

from playwright.sync_api import sync_playwright, expect
from reportlab.pdfgen.canvas import Canvas

buf = io.BytesIO()
canvas = Canvas(buf)
canvas.drawString(50, 700, "Methods use citrus images. Results show high accuracy.")
canvas.save()

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.goto("http://127.0.0.1:8000")
    expect(page.locator("input[type=file]")).to_be_enabled()
    page.locator("input[type=file]").set_input_files(
        {"name": "fixture.pdf", "mimeType": "application/pdf", "buffer": buf.getvalue()})
    page.locator(".list button").filter(has_text="fixture.pdf").first.click()
    page.get_by_label("Notes", exact=True).fill("Reading test")
    page.get_by_text("Save notes and organization").click()
    expect(page.get_by_role("status")).to_have_text("Saved")
    page.locator("nav").get_by_text("Search").click()
    page.get_by_placeholder("Methods, datasets or outcomes…").fill("citrus")
    page.get_by_label("Hybrid").uncheck()
    page.locator("form").get_by_text("Search").click()
    page.locator("summary").first.click()
    page.get_by_text("Highlight page").click()
    expect(page.locator("dialog img")).to_be_visible()
    page.keyboard.press("Escape")
    page.locator("nav").get_by_text("Citations").click()
    expect(page.locator("svg rect").first).to_be_visible()
    page.locator("nav").get_by_text("Chat").click()
    expect(page.get_by_placeholder("Ask a question or follow up…")).to_be_enabled()
    assert not errors, errors
    browser.close()
