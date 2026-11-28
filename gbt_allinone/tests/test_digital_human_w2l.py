# -*- coding: utf-8 -*-
"""digital_human 双引擎判据：sadtalker（原样）+ wav2lip（本地 onnx 免费链路）。"""
import unittest

from gbt_allinone import digital_human as dh


class TestDigitalHumanWav2Lip(unittest.TestCase):
    def test_probe_wav2lip_reports_engine_and_missing(self):
        r = dh.run_op('probe', engine='wav2lip')
        self.assertTrue(r.get('ok'), "wav2lip 引擎应就绪：%s" % r.get('why'))
        self.assertEqual(r.get('engine'), 'wav2lip')
        self.assertIn('wav2lip', r)
        self.assertEqual(r.get('missing'), [])

    def test_probe_default_stays_sadtalker_backward_compatible(self):
        # 不传 engine 仍走 sadtalker 原结构（engine 是引擎详情 dict），缺件如实报
        r = dh.run_op('probe')
        self.assertIn('engine', r)
        self.assertIn('ready', r['engine'])   # sadtalker 原结构：engine.ready
        self.assertIn('can_render_now', r)

    def test_status_exposes_both_engines(self):
        r = dh.run_op('status')
        engines = r.get('engines') or {}
        self.assertEqual(set(engines.keys()), {'sadtalker', 'wav2lip'})

    def test_render_wav2lip_requires_face_and_audio(self):
        r = dh.run_op('render', engine='wav2lip', face='', audio='')
        self.assertFalse(r.get('ok'))
        self.assertIn('face', r.get('why', ''))

    def test_render_wav2lip_rejects_outside_write_roots(self):
        r = dh.run_op('render', engine='wav2lip', face='x.mp4', audio='x.wav',
                      out='C:/Windows/Temp/evil.mp4')
        self.assertFalse(r.get('ok'))
        self.assertIn('白名单', r.get('why', ''))

    def test_render_wav2lip_calls_runner_and_returns_probe(self):
        from unittest import mock
        marker = {'ok': True, 'out': 'out.mp4', 'secs': 1.0, 'bytes': 100,
                  'probe': {'ok': 1}, 'engine': 'wav2lip-onnx'}
        with mock.patch.object(dh, '_w2l_run_job', return_value=marker) as patched:
            out = dh.run_op('render', engine='wav2lip', face='f.mp4', audio='a.wav',
                            out=str(dh.OUTDIR / 'x.mp4'))
        self.assertTrue(out['ok'])
        self.assertEqual(out['engine'], 'wav2lip-onnx')   # runner 回执原样透传
        self.assertIn('probe', out)
        self.assertEqual(patched.call_count, 1)
        self.assertEqual(patched.call_args[0][0]['face'], 'f.mp4')


if __name__ == '__main__':
    unittest.main()
