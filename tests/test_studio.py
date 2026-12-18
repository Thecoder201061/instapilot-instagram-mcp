import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from pilot import studio
from pilot.core import Manager
from pilot.media import asset
import os


class StudioTests(unittest.TestCase):
    def setUp(self):
        env=patch.dict(os.environ,{'PILOT_MODE':'demo'})
        env.start()
        self.addCleanup(env.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.m = Manager(self.path)
        self.addCleanup(self.m.db.close)
        self.video = self.m.assets/'sample.mp4'
        self.video.write_bytes(b'fixture')
        self.brief = self.path/'new.json'
        self.brief.write_text(json.dumps(dict(clips=['sample.mp4'],hook='Look',caption='summer')))

    def test_modified_source(self):
        release = studio.release(self.m,self.brief)
        self.video.write_bytes(b'substituted')
        self.assertEqual(studio.process_releases(self.m),[])
        self.assertTrue(release.with_suffix('.failed').exists())
        self.assertFalse(self.m.jobs())

    def test_wrong_destination(self):
        release = studio.release(self.m,self.brief)
        data = json.loads(release.read_text())
        data['account']='1234'
        release.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            studio.ingest(self.m,release)

    def test_disabled(self):
        studio.release(self.m,self.brief)
        self.m.pause(True)
        self.assertEqual(studio.process_releases(self.m),[])
        self.assertFalse(self.m.jobs())

    def test_subtitles(self):
        out = studio.parse_srt('1\r\n00:00:00,550 --> 00:00:02,220\r\nHello')
        self.assertAlmostEqual(out[0].start,.55)
        self.assertEqual(out[0].text,'Hello')

    def test_drafts(self):
        self.m.sync()
        self.m.draft('dm_2','Can you share which product you purchased?')
        self.assertTrue(self.m.rows("SELECT 1 FROM events WHERE id='dm_2' AND state='review'"))
        self.assertEqual(self.m.inbox()[0]['draft'],'Can you share which product you purchased?')

    def test_block_symlink(self):
        try:
            (self.m.assets/'bad.mp4').symlink_to(self.video)
        except OSError:
            self.skipTest('No symlink support')
        with self.assertRaises(ValueError):
            asset(self.m.assets,'bad.mp4')

    def test_trim_silence(self):
        from pilot import media
        with patch.object(media,'probe',return_value={'seconds':3,'streams':[{'codec_type':'audio'}]}),patch.object(media,'execute',return_value=media.np.repeat(media.np.array([.1,0,.2],dtype='<f4'),8000).tobytes()):
            cuts = media.speech_cuts(self.m.assets,'sample.mp4')
            self.assertEqual(len(cuts),2)
            self.assertGreater(cuts[-1]['start'],1.5)
