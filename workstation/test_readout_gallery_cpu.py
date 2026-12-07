"""CPU checks for gallery column order, filenames, and archived-pair sampling."""

from collections import Counter
import unittest

from PIL import Image

from gallery_readout_nocontext import AREA_BINS, HEADER, TILE, columns, compose_row, row_filename, row_specs, select_people


class GalleryTests(unittest.TestCase):
    def test_column_order(self):
        original = [key for _, key, _ in columns(False)]
        self.assertEqual(original, [
            'source', 'truth_rgb', 'truth_depth', 'official_rgb', 'P2b_rgb', 'S25a_depth',
            'S25b_rgb', 'S25b_depth', 'P2f_rgb', 'S25aF_depth', 'S25bF_rgb', 'S25bF_depth',
            'S25aB_depth', 'S25bB_rgb', 'S25bB_depth',
        ])
        self.assertEqual([key for _, key, _ in columns(True)],
                         original + ['donor_source', 'donor_rgb', 'donor_depth'])
        self.assertEqual(TILE, 256)

    def test_row_canvas(self):
        for swapped, count in ((False, 15), (True, 18)):
            images = {key: Image.new('RGB', (32, 32), (index, 0, 0))
                      for index, (_, key, _) in enumerate(columns(swapped))}
            row = compose_row(images, swapped)
            self.assertEqual(row.size, (count * 256, 256 + HEADER))
            for index in range(count):
                self.assertEqual(row.getpixel((index * TILE + 128, HEADER + 128)), (index, 0, 0))

    def test_filename_and_swap_scope(self):
        original = list(row_specs(False))
        self.assertEqual(original, [(mode, step, False) for mode in ('all_black', 'rectangular')
                                    for step in (5, 25, 45)])
        paired = list(row_specs(True))
        self.assertEqual(paired[:5], original[:5])
        self.assertEqual(paired[5:], [('rectangular', 25, True), original[-1]])
        self.assertEqual(row_filename(285, *paired[5]), 'person_0285__rectangular__step_025__swap.png')
        self.assertEqual(row_filename(3, *original[0]), 'person_0003__all_black__step_005__original.png')
        names = {row_filename(index, *row) for index in range(16) for row in row_specs(index >= 8)}
        self.assertEqual(len(names), 104)

    def test_stratified_selection(self):
        groups = {name: list(range(start, start + 8)) for start, name in zip(range(0, 32, 8), AREA_BINS)}
        matched = {index for candidates in groups.values() for index in candidates[:2]}
        selected = select_people(groups, matched)
        self.assertEqual(selected, select_people({key: reversed(value) for key, value in groups.items()}, matched))
        self.assertEqual(len(set(selected)), 16)
        self.assertEqual(Counter(index // 8 for index in selected), {0: 4, 1: 4, 2: 4, 3: 4})
        self.assertEqual(set(selected) & matched, matched)
        with self.assertRaisesRegex(ValueError, '30%-40%'):
            select_people(groups, matched - {24})


if __name__ == '__main__':
    unittest.main(verbosity=2)
