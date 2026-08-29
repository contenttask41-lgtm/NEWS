from flask import Flask, request, jsonify
from playwright.sync_api import sync_playwright
import time

app = Flask(__name__)

CHROME_CDP = "http://127.0.0.1:9222"
VIBES_URL = "https://vibes.ai/media"


def _is_editor_page(page):
    """Return True only for a hydrated Vibes project editor page."""
    try:
        url = page.url or ""
        if "vibes.ai" not in url or "/media" in url:
            return False
        for selector in (
            "textarea[aria-label='Describe a video...']",
            "button[aria-label='Generate']",
        ):
            try:
                page.locator(selector).first.wait_for(
                    state="visible", timeout=1500
                )
                return True
            except Exception:
                pass
        return False
    except Exception:
        return False


def get_page():
    pw = sync_playwright().start()
    try:
        browser = pw.chromium.connect_over_cdp(CHROME_CDP)
        if not browser.contexts:
            raise Exception("Chrome browser context ??????")

        context = browser.contexts[0]
        vibes_pages = [
            page for page in context.pages
            if "vibes.ai" in (page.url or "")
        ]

        # Prefer the most recently opened hydrated project editor.
        for page in reversed(vibes_pages):
            if _is_editor_page(page):
                return pw, browser, page

        # Never create another tab when an existing Vibes page is available.
        if vibes_pages:
            return pw, browser, vibes_pages[-1]

        page = context.new_page()
        page.goto(VIBES_URL, wait_until="domcontentloaded")
        return pw, browser, page
    except Exception:
        pw.stop()
        raise
@app.route("/api/status", methods=["GET"])
def status():

    pw = None

    try:
        pw, browser, page = get_page()

        return jsonify({
            "status": "ok",
            "service": "VibesBridge",
            "browser": "connected",
            "url": page.url
        })

    except Exception as e:

        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

    finally:
        if pw:
            try:
                pw.stop()
            except:
                pass


@app.route("/api/open", methods=["GET"])
def open_page():

    url = request.args.get("url", VIBES_URL)

    pw = None

    try:
        pw, browser, page = get_page()

        page.goto(url, wait_until="domcontentloaded")

        return jsonify({
            "status": "ok",
            "url": page.url
        })

    except Exception as e:

        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

    finally:
        if pw:
            try:
                pw.stop()
            except:
                pass


@app.route("/api/inspect", methods=["GET"])
def inspect():

    pw = None

    try:
        pw, browser, page = get_page()

        locator = page.locator(
            "button, input, textarea, "
            "[contenteditable=true], "
            "[role=button], "
            "[role=textbox]"
        )

        count = locator.count()

        elements = []

        for i in range(count):

            try:
                el = locator.nth(i)

                if not el.is_visible():
                    continue

                try:
                    text = el.inner_text(timeout=1000)
                except:
                    text = ""

                elements.append({
                    "index": i,
                    "tag": el.evaluate("(e) => e.tagName"),
                    "text": text[:300],
                    "placeholder": el.get_attribute("placeholder"),
                    "aria_label": el.get_attribute("aria-label"),
                    "role": el.get_attribute("role")
                })

            except:
                pass

        return jsonify({
            "status": "ok",
            "url": page.url,
            "count": len(elements),
            "elements": elements
        })

    except Exception as e:

        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

    finally:
        if pw:
            try:
                pw.stop()
            except:
                pass


@app.route("/api/click", methods=["GET"])
def click():

    selector = request.args.get("selector")

    if not selector:
        return jsonify({
            "status": "error",
            "message": "selector required"
        }), 400

    pw = None

    try:
        pw, browser, page = get_page()

        locator = page.locator(selector).first

        locator.wait_for(
            state="visible",
            timeout=10000
        )

        locator.click()

        return jsonify({
            "status": "ok",
            "selector": selector
        })

    except Exception as e:

        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

    finally:
        if pw:
            try:
                pw.stop()
            except:
                pass


@app.route("/api/type", methods=["GET", "POST"])
def type_text():

    selector = request.args.get("selector")
    text = request.args.get("text")

    if request.method == "POST":

        data = request.get_json(
            silent=True
        ) or {}

        selector = selector or data.get("selector")
        text = text if text is not None else data.get("text")

    if not selector or text is None:

        return jsonify({
            "status": "error",
            "message": "selector and text required"
        }), 400

    pw = None

    try:

        pw, browser, page = get_page()

        locator = page.locator(selector).first

        locator.wait_for(
            state="visible",
            timeout=10000
        )

        locator.click()

        try:
            locator.fill(text)
        except:
            locator.press("Control+A")
            locator.press("Backspace")
            locator.type(text)

        return jsonify({
            "status": "ok",
            "selector": selector
        })

    except Exception as e:

        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

    finally:

        if pw:
            try:
                pw.stop()
            except:
                pass


@app.route("/api/click-text", methods=["GET"])
def click_text():

    text = request.args.get("text")

    if not text:

        return jsonify({
            "status": "error",
            "message": "text required"
        }), 400

    pw = None

    try:

        pw, browser, page = get_page()

        locator = page.get_by_text(
            text,
            exact=False
        ).first

        locator.wait_for(
            state="visible",
            timeout=10000
        )

        locator.click()

        return jsonify({
            "status": "ok",
            "text": text
        })

    except Exception as e:

        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

    finally:

        if pw:
            try:
                pw.stop()
            except:
                pass


@app.route("/api/press", methods=["GET"])
def press():

    key = request.args.get("key")

    if not key:

        return jsonify({
            "status": "error",
            "message": "key required"
        }), 400

    pw = None

    try:

        pw, browser, page = get_page()

        page.keyboard.press(key)

        return jsonify({
            "status": "ok",
            "key": key
        })

    except Exception as e:

        return jsonify({
            "status": "error",
            "message": str(e)
        }), 500

    finally:

        if pw:
            try:
                pw.stop()
            except:
                pass


@app.route("/api/wait", methods=["GET"])
def wait():

    seconds = float(
        request.args.get("seconds", 1)
    )

    time.sleep(seconds)

    return jsonify({
        "status": "ok",
        "waited": seconds
    })


if __name__ == "__main__":

    print("VibesBridge starting...")
    print("CDP:", CHROME_CDP)
    print("Server: http://127.0.0.1:8766")

    app.run(
        host="0.0.0.0",
        port=8766,
        debug=False,
        threaded=True
    )