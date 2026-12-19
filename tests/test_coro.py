import tempfile
import unittest
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from media import scan, lyrics, song_labels
from pikabase import normalize_name, position
from room import Room
from server import make_app


class MediaTest(unittest.TestCase):
    def test_local_song_labels(self):
        for stem, expected in [
            ("883 - GLI ANNI - Karaoke (Fair Use)", ("883", "GLI ANNI")),
            ("883 – Gli anni – KARAOKE (Fair Use) [0ab3cD56_Xz]", ("883", "Gli anni")),
            ("Gruppo - Brano (Karaoke - STRUMENTALE) [base karaoke]", ("Gruppo","Brano")),
            ("AC-DC - Rock - Live 2026", ("AC-DC","Rock - Live 2026")),
            ("ANNA - 30°C - BBE", ("ANNA","30°C - BBE")),
            ("Artista - Karaoke", ("Artista","Karaoke")),
            ("Senza artista [Base Karaoke]", ("Base locale","Senza artista")),
            ("Titolo (feat. Ada)", ("Base locale","Titolo (feat. Ada)")),
            ("Duo - Città---ab1Cd23EF45", ("Duo","Città")),
        ]:
            with self.subTest(stem=stem):
                self.assertEqual(song_labels(stem),expected)

    def test_singer(self):
        self.assertEqual(normalize_name(" A\u0300  B \u200b"), "À B")

    def test_fair(self):
        self.assertEqual(position([{"names":["Anna"]}], {"anna":1}, ["Luca"]), 0)
        self.assertEqual(position([{"names":["Anna"]}], {"luca":1}, ["Luca","Gio"]), 1)

    def test_lrc(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/"test.lrc"
            f.write_text("[offset:100]\n[00:02.30][00:00.20]Ciao!\n[00:04]Fine")
            self.assertEqual([round(x[0],1) for x in lyrics(f)], [.1,2.2,3.9])

    def test_symlink(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"lib"
            root.mkdir()
            outside=Path(d)/"private.wav"
            outside.touch()
            (root/"link.wav").symlink_to(outside)
            self.assertFalse(scan(root))


class ApiTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for i in range(5):
            (self.root/f"Coro - Song {i}.mp3").write_bytes(b"0123456789")
        self.room=Room(self.root)
        self.keys=list(scan(self.root))
        self.app=make_app(self.room,self.root,"192.168.10.2",8787,True)
        self.client=TestClient(TestServer(self.app))
        await self.client.start_server()
        self.addAsyncCleanup(self.client.close)
        self.lan="192.168.10.2:8787"
        self.local="127.0.0.1:8787"
        self.luca=await self.join("Luca")
        self.gia=await self.join("Giada")

    async def post(self, action, who="", status=200, host=None, **data):
        host=host or self.lan
        r=await self.client.post("/api/"+action,json=data,headers={
            "Origin":"http://"+host,"Host":host,"Authorization":"Bearer "+who})
        self.assertEqual(r.status,status,await r.text())
        return await r.json()

    async def join(self,name):
        return (await self.post("join",name=name,code=self.room.code))["token"]

    async def admin(self):
        await self.post("host",self.luca,code=self.room.host)

    async def test_roles(self):
        await self.post("state",status=401)
        await self.post("host",self.gia,403,code="no")
        for act in ["volume","play","skip","lock","reset","scan"]:
            await self.post(act,self.gia,403)
        s=await self.post("add",self.luca,song=self.keys[0])
        ident=s["queue"][0]["id"]
        self.assertNotIn("owner",s["queue"][0])
        await self.post("remove",self.gia,403,id=ident)
        await self.post("remove",self.luca,id=ident)

    async def test_play(self):
        await self.admin()
        for i in range(2):
            await self.post("add",self.luca,song=self.keys[i])
        await self.post("add",self.gia,song=self.keys[2],partner="Nico")
        s=await self.post("play",self.luca)
        self.assertEqual(s["queue"][0]["names"],["Giada","Nico"])
        ident=s["current"]["id"]
        for _ in range(2):
            s=await self.post("clap",self.gia,id=ident)
            self.assertEqual(s["applause"],1)
        await self.post("pause",self.luca,id=ident)
        await self.post("play",self.luca,id=ident)
        await self.post("restart",self.luca,id=ident)
        old=await self.post("tv",host=self.local,id=ident,restart=0,ended=True,elapsed=10,duration=10)
        self.assertEqual(old["current"]["id"],ident)
        tv=await self.post("tv",host=self.local,id=ident,restart=1,ended=True,elapsed=10,duration=10)
        self.assertEqual(tv["current"]["names"],["Giada","Nico"])
        self.assertEqual(tv["history"][0]["applause"],1)
        await self.post("skip",self.luca,409,id=ident)
        self.assertFalse(Room(self.root).playing)
        self.assertEqual(Room(self.root).current["id"],tv["current"]["id"])

    async def test_files(self):
        for path in ["/","/app.js","/tv","/tv.js","/stage.webp","/style.css","/icon.svg"]:
            r=await self.client.get(path,headers={"Host":self.local})
            self.assertEqual(r.status,200,path)
            self.assertTrue(await r.read())
        url="/media/"+self.keys[0]
        r=await self.client.get(url,headers={"Host":self.local,"Range":"bytes=2-5"})
        self.assertEqual(r.status,206)
        self.assertEqual(await r.read(),b"2345")
        for path in [url,"/tv"]:
            r=await self.client.get(path,headers={"Host":self.lan})
            self.assertEqual(r.status,403)
        await self.post("tv",status=403)
        self.assertIn("<svg",(await self.post("tv",host=self.local))["qr"])

    async def test_origin(self):
        r=await self.client.post("/api/join",json={},headers={"Host":self.lan,"Origin":"http://example.org"})
        self.assertEqual(r.status,403)
        await self.post("state",self.luca,403,host="example.org")

    async def test_queue(self):
        for i in range(3):
            await self.post("add",self.luca,song=self.keys[i])
        await self.post("add",self.gia,409,song=self.keys[1])
        await self.post("add",self.luca,400,song=self.keys[3])
        await self.admin()
        await self.post("lock",self.luca,value=True)
        await self.post("add",self.gia,403,song=self.keys[4])
        await self.post("reset",self.luca)
        await self.post("state",self.gia,401)
        self.assertEqual(Room(self.root).queue,[])

    async def test_links(self):
        s=await self.post("search",self.gia,query="https://youtu.be/abcdefghijk?t=20")
        self.assertEqual(s[0]["id"],"yt-abcdefghijk")
        await self.post("add",self.gia,song=s[0]["id"])
        await self.post("search",self.gia,400,query="https://example.org/abcdefghijk")
        await self.post("add",self.gia,404,song="yt-bad")

    async def test_rate(self):
        for _ in range(6):
            await self.post("join",status=403,code="bad")
        await self.post("join",status=429,code="bad")

    async def test_leave(self):
        await self.admin()
        await self.post("leave",self.luca)
        await self.post("state",self.luca,401)

    async def test_local_only(self):
        app=make_app(self.room,self.root,"192.168.10.2",8787,False)
        async with TestClient(TestServer(app)) as client:
            for action, status in [("search",403),("add",404)]:
                r=await client.post("/api/"+action,json={"song":"yt-abcdefghijk","query":"ciao"},
                                    headers={"Host":self.lan,"Origin":"http://"+self.lan,
                                             "Authorization":"Bearer "+self.gia})
                self.assertEqual(r.status,status)

    async def test_error_retry(self):
        await self.admin()
        await self.post("add",self.gia,song=self.keys[0])
        s=await self.post("play",self.luca)
        ident=s["current"]["id"]
        s=await self.post("tv",host=self.local,id=ident,restart=0,elapsed=0,duration=0,failed=True)
        self.assertTrue(s["error"])
        self.assertFalse(s["playing"])
        s=await self.post("play",self.luca,id=ident)
        self.assertEqual(s["restart"],1)
        self.assertTrue(s["playing"])

    async def upload(self, who, content, status):
        r=await self.client.post("/api/theme-pack",data=content,headers={
            "Host":self.lan,"Origin":"http://"+self.lan,"Content-Type":"application/octet-stream",
            "Authorization":"Bearer "+who})
        self.assertEqual(r.status,status,await r.text())

    async def test_theme_access(self):
        for act in ["theme","forget-theme"]:
            await self.post(act,self.gia,403,value=True)
        await self.upload(self.gia,b"zip",403)
        await self.post("cast",status=401)
        await self.post("tv-scene",self.gia,403)
        await self.post("scene",self.luca,404)
        await self.admin()
        await self.upload(self.luca,b"wrong zip",400)
        await self.post("theme",self.luca,400,value=True)
        self.assertFalse((self.root/"natale.zip").exists())

    async def test_theme_assets(self):
        from io import BytesIO
        from hashlib import sha256
        from zipfile import ZipFile
        from unittest.mock import patch
        from party import Party
        buf=BytesIO()
        with ZipFile(buf,"w") as archive:
            archive.writestr("palco.webp",b"scene"*8000)
            archive.writestr("locandina.jpg",b"poster")
        data=buf.getvalue()
        await self.admin()
        with patch("party.PACK_SHA256",sha256(data).hexdigest()):
            await self.upload(self.luca,data,200)
            await self.upload(self.luca,data+b"extra",400)
            self.assertTrue(Room(self.root).festive)
            self.assertEqual(Party(self.root).images["cast"][0],b"poster")
            r=await self.client.post("/api/tv-scene",json={},headers={
                "Host":self.local,"Origin":"http://"+self.local})
            self.assertEqual(await r.read(),b"scene"*8000)
            self.assertEqual(r.headers["Cache-Control"],"no-store")
            r=await self.client.post("/api/cast",json={},headers={
                "Host":self.lan,"Origin":"http://"+self.lan,"Authorization":"Bearer "+self.gia})
            self.assertEqual(await r.read(),b"poster")
            await self.post("theme",self.luca,value=False)
            await self.post("cast",self.gia,404)
            self.assertFalse(Room(self.root).festive)
            await self.post("theme",self.luca,value=True)
            await self.post("forget-theme",self.luca)
            self.assertFalse((self.root/"natale.zip").exists())
            self.assertFalse(Room(self.root).festive)

    async def test_avatar(self):
        self.room.festive=True
        await self.admin()
        await self.post("add",self.luca,song=self.keys[0])
        await self.post("add",self.gia,song=self.keys[1])
        state=await self.post("play",self.luca)
        other=state["queue"][0]["avatar"]
        for invalid in [True, -1, 9, "5"]:
            await self.post("avatar",self.luca,400,value=invalid)
        for avatar in range(9):
            state=await self.post("avatar",self.luca,value=avatar)
            self.assertEqual(state["current"]["avatar"],avatar)
            self.assertEqual(state["queue"][0]["avatar"],other)
            self.assertTrue(state["playing"])
        self.assertEqual(Room(self.root).current["avatar"],8)

    async def test_tv_invitation(self):
        from server import qr
        for festive in [False, True]:
            self.room.festive=festive
            self.room.code="012345" if festive else "789012"
            r=await self.client.get("/tv",headers={"Host":self.local})
            html=await r.text()
            self.assertIn(qr("http://"+self.lan+"/#"+self.room.code),html)
            self.assertIn(self.room.code[:3]+" "+self.room.code[3:],html)
            self.assertIn('path fill="#000"',html)
            self.assertIn('fill="white"',html)
            self.assertEqual(r.headers["Cache-Control"],"no-store")
            r=await self.client.get("/",headers={"Host":self.lan})
            self.assertNotIn(self.room.code,await r.text())
        css=await self.client.get("/style.css",headers={"Host":self.local})
        self.assertIn("#qr svg path{fill:#000}",await css.text())

    async def test_rescan_local_labels(self):
        await self.admin()
        path=self.root/"883 - GLI ANNI - Karaoke (Fair Use).mp4"
        path.write_bytes(b"fixture")
        await self.post("scan",self.luca)
        songs=await self.post("catalog",self.gia)
        song=next(entry for entry in songs if entry["artist"]=="883")
        self.assertEqual(song["title"],"GLI ANNI")
        await self.post("add",self.luca,song=song["id"])
        await self.post("play",self.luca)
        self.room.current["song"]=dict(song,title="Karaoke (Fair Use)",artist="883 - GLI ANNI")
        state=await self.post("scan",self.luca)
        self.assertTrue(state["playing"])
        self.assertEqual(state["current"]["song"],song)
        self.assertEqual(path.read_bytes(),b"fixture")
        tv=await self.post("tv",host=self.local)
        self.assertEqual(tv["current"]["song"],song)

    async def test_saved_local_turns_repaired_on_start(self):
        from hashlib import sha256
        filename="883 - GLI ANNI - Karaoke (Fair Use).mp4"
        (self.root/filename).touch()
        key=sha256(filename.encode()).hexdigest()[:20]
        old=dict(title="Karaoke (Fair Use)",artist="883 - GLI ANNI",kind="Video",id=key)
        def turn(ident):
            return dict(id=ident,names=["Ada"],owner="old",avatar=7,song=old.copy())
        self.room.current=turn("live")
        self.room.queue=[turn("next"),turn("online")]
        self.room.queue[1]["song"].update(id="yt-abcdefghijk",kind="YouTube",title="Original")
        self.room.history=[dict(turn("past"),complete=True,applause=4)]
        self.room.save()
        restored=Room(self.root)
        make_app(restored,self.root,"127.0.0.1",8787)
        saved=Room(self.root)
        self.assertEqual([x["id"] for x in saved.queue],["next","online"])
        self.assertEqual(saved.queue[1]["song"]["title"],"Original")
        for item in [saved.current,saved.queue[0],saved.history[0]]:
            self.assertEqual(item["song"],dict(old,title="GLI ANNI",artist="883"))
            self.assertEqual(item["avatar"],7)
        self.assertEqual(saved.history[0]["applause"],4)
