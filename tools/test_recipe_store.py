"""Run with python -B tools/test_recipe_store.py. No desktop or device access."""
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('recipes', Path(__file__).with_name('recipe_store.py'))
recipes = importlib.util.module_from_spec(spec)
spec.loader.exec_module(recipes)

ZONE = [40, 19] + [19] * 6 + [2, 2] + [0] * 6 + [15] + [0] * 7 + [3, 1, 2]
VALUES = ZONE * 2 + [100, 1, 2]


class RecipePickerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='cvd-recipe-test-')
        self.addCleanup(temporary.cleanup)
        self.library = recipes.Library(temporary.name)
        self.original = self.library.save('Original', VALUES)[1]

    def request(self, picker, action='load', values=VALUES):
        lines = [action, 'Original', str(self.original), *map(str, values)]
        raw = ('\r\n'.join(lines) + '\r\n').encode('utf-8')
        reply = recipes.process_request(raw, self.library, picker)
        fields = reply.decode('utf-8').split('\t')
        self.assertEqual(len(fields), 61)
        return fields

    def test_new_selection_replaces_prior_name_and_file_in_one_call(self):
        updated = VALUES.copy()
        updated[0], updated[27], updated[54:] = 35, 50, [150, 2, 3]
        second = self.library.save('Other recipe', updated)[1]
        picker = Mock(return_value=second)
        result = self.request(picker)
        picker.assert_called_once_with(self.library.root)
        self.assertEqual(result[:3], ['OK', 'Other recipe', str(second)])
        self.assertEqual(list(map(float, result[4:])), updated)

    def test_cancel_returns_non_success_without_opening_previous_recipe(self):
        with patch.object(self.library, 'load') as load:
            result = self.request(lambda _: None)
        self.assertEqual(result[:4], ['CANCEL', '', '', 'Load cancelled. Recipe unchanged.'])
        load.assert_not_called()

    def test_invalid_selection_and_picker_error_are_non_success(self):
        corrupted = self.library.root / 'Bad.cvdrecipe.json'
        corrupted.write_text('{', encoding='utf-8')
        for path in (corrupted, self.library.root / 'Missing.cvdrecipe.json',
                     self.library.root.parent / 'Other.cvdrecipe.json', self.library.root / 'Wrong.json'):
            with self.subTest(path=path):
                self.assertEqual(self.request(lambda _: path)[0], 'ERROR')
        error = self.request(Mock(side_effect=OSError('Picker failed')))
        self.assertEqual(error[0], 'ERROR')
        self.assertIn('Picker failed', error[3])

    def test_legacy_recipe_defaults_both_tolerances_to_off(self):
        document = json.loads(self.original.read_text(encoding='utf-8'))
        document['schemaVersion'] = 1
        for zone in document['zones'].values():
            del zone['holdbackC']
        self.original.write_text(json.dumps(document), encoding='utf-8')
        result = self.request(lambda _: self.original, values=VALUES[:55])
        self.assertEqual(result[0], 'OK')
        self.assertEqual(list(map(float, result[4:])), VALUES[:55] + [0, 0])

    def test_schema_and_count_fields_require_actual_json_integers(self):
        for field in ('schemaVersion', 'endType', 'activeStages'):
            for bad in (True, False, 1.0, 2.0, '1', None):
                with self.subTest(field=field, value=bad):
                    doc = recipes.document('Original', VALUES)
                    obj = doc if field == 'schemaVersion' else doc['zones']['right']
                    obj[field] = bad
                    self.original.write_text(json.dumps(doc), encoding='utf-8')
                    self.assertEqual(self.request(lambda _: self.original)[0], 'ERROR')

    def test_json_numbers_reject_boolean_string_null_and_nonfinite_values(self):
        for field in ('targetsC', 'rampsCPerMin', 'dwellsMin', 'holdbackC', 'requestedFlowSccm'):
            for bad in (True, False, '0', None, [], {}, float('nan'), float('inf'), 10**400):
                with self.subTest(field=field, value=bad):
                    doc = recipes.document('Original', VALUES)
                    obj = doc if field == 'requestedFlowSccm' else doc['zones']['left']
                    if isinstance(obj[field], list):
                        obj[field][0] = bad
                    else:
                        obj[field] = bad
                    self.original.write_text(json.dumps(doc), encoding='utf-8')
                    result = self.request(lambda _: self.original)
                    self.assertEqual(result[:3], ['ERROR', '', ''])

    def test_valid_mixed_json_numbers_and_labview_decimal_input(self):
        doc = recipes.document('Original', VALUES)
        doc['zones']['left']['rampsCPerMin'][:2] = [2, 1.5]
        doc['zones']['right']['holdbackC'] = 1.5
        self.original.write_text(json.dumps(doc), encoding='utf-8')
        result = self.request(lambda _: self.original)
        self.assertEqual(result[0], 'OK')
        self.assertEqual([float(result[i]) for i in (12, 13, 60)], [2.0, 1.5, 1.5])
        text_values = [format(n, '.17e') for n in VALUES]
        self.assertEqual(self.request(Mock(), action='save', values=text_values)[0], 'OK')

    def test_preview_limit_and_notice_survive_file_roundtrip(self):
        for base, zone in ((0, 'Left'), (27, 'Right')):
            for i in range(8):
                for rate in (0, 5, 5.01, 10, 20):
                    with self.subTest(zone=zone, stage=i+1, rate=rate):
                        values = VALUES.copy()
                        values[base + 26] = 8
                        values[base + 8 + i] = rate
                        saved = self.request(Mock(), action='save', values=values)
                        loaded = self.request(lambda _: self.original)
                        for reply in (saved, loaded):
                            self.assertEqual(reply[0], 'OK')
                            self.assertEqual(list(map(float, reply[4:])), values)
                            self.assertEqual('Preview only' in reply[3], rate > 5)
                            if rate > 5:
                                self.assertIn(f'{zone} stage {i + 1}', reply[3])

    def test_bad_ramp_rejects_load_and_preserves_saved_file(self):
        for base, zone in ((0, 'left'), (27, 'right')):
            for rate in (-0.01, 20.0001, 50):
                with self.subTest(zone=zone, rate=rate):
                    values = VALUES.copy()
                    values[base + 8] = rate
                    before = self.original.read_bytes()
                    self.assertEqual(self.request(Mock(), action='save', values=values)[0], 'ERROR')
                    self.assertEqual(self.original.read_bytes(), before)
                    doc = recipes.document('Bad', VALUES)
                    doc['zones'][zone]['rampsCPerMin'][0] = rate
                    bad = self.library.root / 'Bad.cvdrecipe.json'
                    bad.write_text(json.dumps(doc), encoding='utf-8')
                    self.assertEqual(self.request(lambda _: bad)[0], 'ERROR')

    def test_hour_resolution_from_either_zone_keeps_minutes(self):
        for base in (0, 27):
            values = VALUES.copy()
            values[base + 25] = 0
            values[base + 26] = 4
            values[base + 16:base + 20] = [200, 30, 180, 0]
            saved = self.request(Mock(), action='save', values=values)
            loaded = self.request(lambda _: self.original)
            values[base + 25] = 1
            for reply in (saved, loaded):
                self.assertEqual(reply[0], 'OK')
                self.assertEqual(list(map(float, reply[4:])), values)
            values[base + 25] = 2
            self.assertEqual(self.request(Mock(), action='save', values=values)[0], 'ERROR')

    def test_save_keeps_history_and_does_not_open_picker(self):
        picker = Mock(side_effect=AssertionError('Unexpected file dialog'))
        result = self.request(picker, action='save')
        picker.assert_not_called()
        self.assertEqual(result[0], 'OK')
        self.assertEqual(len(list((self.library.root / 'history').glob('*.json'))), 1)

    @unittest.skipUnless(os.name == 'nt', 'Windows common dialog layout')
    def test_native_dialog_parameters_without_showing_a_window(self):
        user, dialog = Mock(), Mock()
        user.GetForegroundWindow.return_value = 0

        def select(p):
            fields = p._obj
            self.assertEqual(fields.lStructSize, 152 if ctypes.sizeof(ctypes.c_void_p) == 8 else 88)
            self.assertEqual(fields.lpstrFile, str(self.library.root / '*.cvdrecipe.json'))
            self.assertEqual(fields.lpstrFilter, 'CVD recipes (*.cvdrecipe.json)')
            self.assertTrue(fields.Flags & 0x1000)
            self.assertFalse(fields.Flags & 0x200)
            addr = ctypes.addressof(fields) + type(fields).lpstrFile.offset
            buf = ctypes.c_void_p.from_address(addr).value
            selected = ctypes.create_unicode_buffer(str(self.original))
            ctypes.memmove(buf, selected, ctypes.sizeof(selected))
            return True

        with patch.object(ctypes, 'WinDLL', side_effect={'user32': user, 'comdlg32': dialog}.__getitem__):
            dialog.GetOpenFileNameW.side_effect = select
            self.assertEqual(recipes.choose_recipe(self.library.root), self.original)
            dialog.GetOpenFileNameW.side_effect = None
            dialog.GetOpenFileNameW.return_value = False
            dialog.CommDlgExtendedError.return_value = 0
            self.assertIsNone(recipes.choose_recipe(self.library.root))
            dialog.CommDlgExtendedError.return_value = 2
            with self.assertRaises(OSError):
                recipes.choose_recipe(self.library.root)


if __name__ == '__main__':
    unittest.main()
