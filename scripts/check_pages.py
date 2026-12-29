"""Use the site by keyboard at phone width in headless Chrome, and save screenshots.

CI runs this. It needs the app serving tests/fixtures/ibtracs_excerpt.csv on port 8000 and
chromedriver on port 9515, and speaks the WebDriver protocol (https://www.w3.org/TR/webdriver2/).
"""

import base64
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen

APP = "http://127.0.0.1:8000"
DRIVER = "http://127.0.0.1:9515/session"
WIDTH = 375
TAB, ENTER = "\ue004", "\ue007"

FOCUSED = """
const element = document.activeElement;
const style = getComputedStyle(element);
return {
  tag: element.tagName,
  name: element.getAttribute("name") || element.id,
  href: element.getAttribute("href") || "",
  outlined: style.outlineStyle !== "none" && parseFloat(style.outlineWidth) >= 2,
};
"""


def call(method, url, body=None):
    data = None if body is None else json.dumps(body).encode()
    request = Request(url, data, {"Content-Type": "application/json"}, method=method)
    with urlopen(request, timeout=30) as response:
        return json.load(response)["value"]


def main():
    options = {
        "args": ["--headless=new"],
        "mobileEmulation": {"deviceMetrics": {"width": WIDTH, "height": 667, "pixelRatio": 2}},
    }
    capabilities = {"alwaysMatch": {"browserName": "chrome", "goog:chromeOptions": options}}
    session = f"{DRIVER}/{call('POST', DRIVER, {'capabilities': capabilities})['sessionId']}"

    def script(source):
        return call("POST", f"{session}/execute/sync", {"script": source, "args": []})

    def press(keys):
        actions = [{"type": kind, "value": key} for key in keys for kind in ("keyDown", "keyUp")]
        keyboard = {"type": "key", "id": "keyboard", "actions": actions}
        call("POST", f"{session}/actions", {"actions": [keyboard]})

    def wait_for_status(text):
        status = None
        for _ in range(40):
            status = script("return document.getElementById('status')?.textContent")
            if status and text in status:
                return
            time.sleep(0.25)
        raise SystemExit(f"Expected status {text!r}, got {status!r}")

    def tab_to(matches):
        """Press Tab until the focused element matches, checking that focus is always visible."""
        for _ in range(30):
            press(TAB)
            focused = script(FOCUSED)
            print("focus:", focused)
            if not focused["outlined"]:
                raise SystemExit(f"Focus is not visible on {focused}")
            if matches(focused):
                return
        raise SystemExit("Could not reach the element by keyboard")

    def check_page(name):
        width = script("return document.documentElement.scrollWidth")
        if width > WIDTH:
            raise SystemExit(f"{name} is {width} px wide on a {WIDTH} px screen")
        time.sleep(2)  # let map tiles arrive
        image = call("GET", f"{session}/screenshot")
        Path(f"{name}.png").write_bytes(base64.b64decode(image))

    try:
        call("POST", f"{session}/url", {"url": f"{APP}/?min_year=&max_year="})
        wait_for_status("3 storms")
        check_page("phone-map")

        for field in ("min_year", "max_year", "name"):
            tab_to(lambda focused, field=field: focused["name"] == field)
        press("fani" + ENTER)
        wait_for_status("1 storm")
        for field in ("min_wind", "country", "default-view"):
            tab_to(lambda focused, field=field: focused["name"] == field)

        tab_to(lambda focused: focused["tag"] == "SUMMARY")
        press(ENTER)
        tab_to(lambda focused: focused["href"].startswith("storm.html"))
        check_page("phone-list")
        press(ENTER)
        wait_for_status("Peak wind: 150 kt")
        check_page("phone-storm")
        tab_to(lambda focused: focused["tag"] == "SUMMARY")
        press(ENTER)
        check_page("phone-table")
    finally:
        call("DELETE", session)


if __name__ == "__main__":
    main()
