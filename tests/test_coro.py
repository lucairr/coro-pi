import tempfile
import unittest
from pathlib import Path

from aiohttp.test_utils import TestClient, TestServer

from media import scan, lyrics
from pikabase import normalize_name, position
from room import Room
from server import make_app


class MediaTest(unittest.TestCase):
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
