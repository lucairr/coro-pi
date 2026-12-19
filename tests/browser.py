"""Optional Chromium end-to-end test, run from project root with playwright."""
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

url="http://127.0.0.1:18787"
errors=[]
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    p=Path(tmp)
    music=p/"music"
    if os.getenv("TEST_MUSIC"):
        music=Path(os.environ["TEST_MUSIC"])
    else:
        subprocess.run([sys.executable,"demo.py",music],check=True)
    server=subprocess.Popen([sys.executable,"server.py","--ip","127.0.0.1","--port","18787",
                             "--data",p,"--music",music])
    try:
        browser=pw.chromium.launch(executable_path="/usr/bin/chromium",
                    args=["--autoplay-policy=no-user-gesture-required"])
        tv=browser.new_page(viewport={"width":1280,"height":720})
        phone=browser.new_page(viewport={"width":390,"height":844},is_mobile=True,has_touch=True)
        other=browser.new_page(viewport={"width":360,"height":740})
        for page in [tv,phone,other]:
            page.on("pageerror",lambda e: errors.append(str(e)))
            page.set_default_timeout(6500)
        def snap(page,name):
            if os.getenv("SHOTS"):
                page.screenshot(path=os.environ["SHOTS"]+"/"+name+".png")
        tv.goto(url+"/tv")
        expect(tv.locator("#digits")).not_to_be_empty()
        code=tv.locator("#digits").inner_text().replace(" ","")
        snap(tv,"tv")
        for client, name in [(phone,"Luca"),(other,"Giulia")]:
            client.goto(url+"/#"+code)
            client.fill("#name",name)
            client.click("#login button")
            client.wait_for_selector("#tracks .add")
            assert client.evaluate("document.documentElement.scrollWidth <= innerWidth")
        snap(phone,"phone")
        phone.locator("#tracks .add").first.click()
        phone.fill("#partner","Anna")
        phone.click("#booking .primary")
        phone.wait_for_selector("#list .row")
        other.locator("#tracks .add").nth(1).click()
        other.click("#booking .primary")
        expect(other.locator("#list .row")).to_have_count(2)
        expect(other.locator("#list .add")).to_have_count(1)
        phone.click("#profile")
        phone.fill("#pin",(p/"gestore.txt").read_text().strip())
        phone.click("#unlock .primary")
        phone.click("#toggle")
        tv.wait_for_selector("#words")
        tv.wait_for_function("document.querySelector('video').currentTime > 1")
        expect(tv.locator("#line")).to_contain_text("Luci")
        other.wait_for_selector("#clap:has-text('Applaudi')")
        other.click("#clap")
        tv.wait_for_selector("#heart")
        snap(tv,"lyrics")
        snap(phone,"regia")
        phone.click("#toggle")
        tv.wait_for_selector("#lobby")
        phone.click("#toggle")
        tv.wait_for_selector("#stage")
        tv.evaluate("document.querySelector('video').currentTime=35.4")
        expect(phone.locator("#now")).to_contain_text("Sottosopra",timeout=8500)
        phone.click('[data-command=skip]')
        tv.wait_for_selector("#lobby")
        phone.click('[data-tab=history]')
        expect(phone.locator("#history .row")).to_have_count(2)
        assert not errors, errors
        print("PASS Chromium: TV + 2 phones, join, duet, host, playback, lyrics, applause, pause/resume, auto-advance, skip, history")
        browser.close()
    finally:
        server.terminate()
        server.wait()
