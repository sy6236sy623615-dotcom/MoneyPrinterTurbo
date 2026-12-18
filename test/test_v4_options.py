import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from scripts.chatgpt_v4_options import choose_encoder, word_groups


class EnterpriseOptions(unittest.TestCase):
    def test_alignment(self):
        text = "這是影片結合測試，確認配音與字幕正常。"
        words = [dict(text=c, start=i/5, end=(i+1)/5) for i,c in enumerate(text)]
        rows = [dict(text=text, words=words)]
        self.assertEqual([g["text"] for g in word_groups(rows,8)],
                         ["這是影片結合測試，","確認配音與字幕正常。"])
        words[1]["start"] = 0
        self.assertEqual(word_groups(rows,8), [])
        self.assertEqual(word_groups([{"text":"缺少詞級時間"}],8), [])

    @patch("subprocess.check_output")
    def test_encoder(self, probe):
        self.assertEqual(choose_encoder(False,30,True)[0],"libx264")
        self.assertEqual(choose_encoder(True,8,True)[0],"libx264")
        probe.assert_not_called()
        for reading, expected in [("0, 1024","h264_nvenc"),("90, 2048","libx264"),
                                  ("0, 300","libx264"),("N/A","libx264")]:
            probe.return_value = reading
            self.assertEqual(choose_encoder(True,30,True)[0],expected)

    def test_cache(self):
        import tempfile
        import sys
        with patch.object(sys,"path",[str(Path(__file__).resolve().parents[1]/"scripts"),*sys.path]):
            from chatgpt_v4_vision_cache import cached_review, clear_cache
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        image = Path(tmp.name)/"fixture.png"
        image.write_bytes(b"img")
        review = Mock(return_value={"model":"model","score":80,"manual_review_required":True,
                                    "frames":[{"score":80,"description":"test","uncertain":False}]})
        def check(digest, topic="A"):
            return cached_review(image,"model",topic,tmp.name,review,digest)[1]
        self.assertFalse(check(None))
        self.assertFalse(check("abc"))
        self.assertTrue(check("abc"))
        self.assertFalse(check("xyz"))
        self.assertFalse(check("abc","B"))
        review.side_effect = RuntimeError
        with self.assertRaises(RuntimeError):
            check("error")
        review.side_effect = None
        self.assertFalse(check("error"))
        self.assertEqual(clear_cache(tmp.name),4)
        self.assertFalse(check("abc"))

    def test_script(self):
        from scripts.chatgpt_v4_options import apply_script
        text = "今天進行本機與音合成測試"
        groups = [dict(text=text, words=[dict(text=text)])]
        self.assertFalse(apply_script(groups,"短句"))
        self.assertFalse(apply_script(groups,"完全不同內容需要重新檢查"))
        self.assertTrue(apply_script(groups,"今天進行本機語音合成測試。"))
        self.assertEqual(groups[0]["words"][0]["text"],"今天進行本機語音合成測試")

    def test_incomplete_scene_ids(self):
        from scripts.chatgpt_v4_options import classify_rows
        rows = [{"scene":2,"text":"A"},{"scene":3,"text":"B"}]
        batch = {"scenes":[{"scene":1,"intent":"product"}]}
        predict = Mock(side_effect=[{"intent":"closing"},{"intent":"product"}])
        self.assertEqual(classify_rows(rows,batch,predict,{"product","closing"}),
                         {2:"closing",3:"product"})
        with self.assertRaises(ValueError):
            classify_rows(rows,batch,lambda _: {"intent":"unknown"},{"product"})

    def test_local_library(self):
        import tempfile
        from scripts.chatgpt_v4_library import save_assets, library_files, completed
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/"library"
            save_assets(folder,[("../a.png",b"image"),("b.png",b"image")],{".png"})
            self.assertEqual(len(library_files(folder,{".png"},10)),1)
            self.assertFalse((Path(tmp)/"a.png").exists())
            with self.assertRaises(ValueError):
                save_assets(folder,[("a.exe",b"data")],{".png"})
            report=folder/"integrated-report.json"
            report.write_text('{"status":"failed"}')
            (folder/"final-enterprise.mp4").write_bytes(b"test")
            self.assertEqual(list(completed(Path(tmp))),[])
            report.write_text('{"status":"passed","file":"../other.mp4"}')
            self.assertEqual(next(completed(Path(tmp)))[1],folder/"final-enterprise.mp4")

    def test_motion_outputs_frames_and_task_fields_are_strict(self):
        import subprocess
        import sys
        # Use the same import layout as the standalone Windows studio.
        code = """
import tempfile
from pathlib import Path
from io import BytesIO
from PIL import Image
from chatgpt_v4_integrated_cli import validate_request
from chatgpt_v4_scene_render import render_scenes
task=dict(script="test",topic="防火捲門",aspect="9:16")
validate_request(task)
for bad in [dict(task,path="x"),dict(task,script=[]),dict(task,aspect="unknown")]:
    try:
        validate_request(bad)
    except ValueError:
        continue
    raise AssertionError("invalid task accepted")
buf=BytesIO()
Image.new("RGB",(160,90),"blue").save(buf,format="PNG")
with tempfile.TemporaryDirectory() as tmp:
    _,report=render_scenes([dict(scene=1,start=0,end=.5,kind="content")],
        [("image.png",buf.getvalue())],approved=True,root=tmp,cinematic=True)
    assert report["frames_per_scene"]==[12] and report["status"]=="passed"
"""
        subprocess.run([sys.executable,"-X","utf8","-c",code],
                       cwd=Path(__file__).resolve().parents[1]/"scripts",check=True,timeout=90)
