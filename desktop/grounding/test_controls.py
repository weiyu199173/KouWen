from copy import deepcopy
import math
import unittest

from desktop.grounding.controls import candidates


def control(name, bounds, visible=True, cid=None):
    return {"id": cid or name, "role": "listitem", "name": name,
            "bounds": bounds, "visible": visible}


class CandidatesTests(unittest.TestCase):
    def test_single_visible_control_returns_its_id(self):
        controls = [control("记录甲", [0.1, 0.1, 0.4, 0.2])]
        self.assertEqual(candidates(controls, 0.2, 0.15), ["记录甲"])

    def test_point_outside_misses_every_control(self):
        controls = [control("记录甲", [0.1, 0.1, 0.4, 0.2])]
        self.assertEqual(candidates(controls, 0.9, 0.9), [])

    def test_same_name_controls_are_told_apart_by_bounds_only(self):
        controls = [control("金额", [0.1, 0.1, 0.4, 0.2]),
                    control("金额", [0.1, 0.5, 0.4, 0.6])]
        self.assertEqual(candidates(controls, 0.2, 0.55), ["金额"])

    def test_same_name_controls_covering_one_point_stay_ambiguous(self):
        controls = [control("金额", [0.1, 0.1, 0.4, 0.2]),
                    control("金额", [0.1, 0.1, 0.4, 0.2])]
        self.assertEqual(candidates(controls, 0.2, 0.15), ["金额", "金额"])

    def test_overlap_returns_all_candidates_in_input_order(self):
        controls = [control("外层", [0.0, 0.0, 1.0, 1.0]),
                    control("内层", [0.2, 0.2, 0.3, 0.3]),
                    control("旁边", [0.6, 0.6, 0.9, 0.9])]
        self.assertEqual(candidates(controls, 0.25, 0.25), ["外层", "内层"])

    def test_every_edge_and_corner_counts_as_inside(self):
        controls = [control("格子", [0.2, 0.3, 0.6, 0.7])]
        for x, y in ((0.2, 0.3), (0.6, 0.7), (0.2, 0.7), (0.6, 0.3),
                     (0.2, 0.5), (0.6, 0.5), (0.4, 0.3), (0.4, 0.7)):
            self.assertEqual(candidates(controls, x, y), ["格子"], (x, y))

    def test_point_just_past_an_edge_misses(self):
        controls = [control("格子", [0.2, 0.3, 0.6, 0.7])]
        for x, y in ((0.2 - 1e-9, 0.5), (0.6 + 1e-9, 0.5),
                     (0.4, 0.3 - 1e-9), (0.4, 0.7 + 1e-9)):
            self.assertEqual(candidates(controls, x, y), [], (x, y))

    def test_shared_border_keeps_both_neighbours(self):
        controls = [control("上一行", [0.1, 0.1, 0.8, 0.3]),
                    control("下一行", [0.1, 0.3, 0.8, 0.5])]
        self.assertEqual(candidates(controls, 0.4, 0.3), ["上一行", "下一行"])

    def test_invisible_or_unstated_visibility_is_skipped(self):
        hidden = control("隐藏", [0.1, 0.1, 0.4, 0.2], visible=False)
        unstated = control("未说明", [0.1, 0.1, 0.4, 0.2])
        del unstated["visible"]
        shown = control("可见", [0.1, 0.1, 0.4, 0.2])
        self.assertEqual(candidates([hidden, unstated, shown], 0.2, 0.15), ["可见"])

    def test_frame_scales_the_point_onto_pixel_bounds(self):
        controls = [control("提交", [400, 100, 600, 300])]
        self.assertEqual(candidates(controls, 0.5, 0.25, frame=(1000, 800)), ["提交"])
        self.assertEqual(candidates(controls, 0.39, 0.25, frame=(1000, 800)), [])

    def test_pixel_bounds_need_a_frame_to_be_compared(self):
        controls = [control("提交", [400, 100, 600, 300])]
        self.assertEqual(candidates(controls, 0.5, 0.25), [])

    def test_invalid_point_is_rejected(self):
        controls = [control("格子", [0.1, 0.1, 0.9, 0.9])]
        for x, y in ((-0.1, 0.5), (1.1, 0.5), (0.5, -0.1), (0.5, 1.1),
                     (math.nan, 0.5), (0.5, math.inf), ("0.5", 0.5),
                     (None, 0.5), (True, 0.5)):
            with self.assertRaises(ValueError):
                candidates(controls, x, y)

    def test_invalid_frame_is_rejected(self):
        controls = [control("格子", [0.1, 0.1, 0.9, 0.9])]
        for frame in ((0, 800), (1000, -1), (1000,), (1000, 800, 1),
                      "1000x800", (math.nan, 800), (1000, math.inf), (True, 800)):
            with self.assertRaises(ValueError):
                candidates(controls, 0.5, 0.5, frame=frame)

    def test_malformed_controls_are_skipped_not_fatal(self):
        controls = [
            {"bounds": [0, 0, 1, 1], "visible": True},
            control("空编号", [0, 0, 1, 1], cid=" "),
            control("布尔编号", [0, 0, 1, 1], cid=True),
            {"id": "缺边界", "role": "button", "name": "甲", "visible": True},
            control("三边界", [0.1, 0.1, 0.9]),
            control("反序", [0.9, 0.9, 0.1, 0.1]),
            control("文字边界", ["0.1", 0.1, 0.9, 0.9]),
            control("非有限", [0.1, math.nan, 0.9, 0.9]),
            "不是字典",
            control("正常", [0.1, 0.1, 0.9, 0.9]),
        ]
        self.assertEqual(candidates(controls, 0.5, 0.5), ["正常"])

    def test_zero_area_control_is_hit_only_on_its_line(self):
        controls = [control("折线", [0.5, 0.1, 0.5, 0.9])]
        self.assertEqual(candidates(controls, 0.5, 0.5), ["折线"])
        self.assertEqual(candidates(controls, 0.51, 0.5), [])

    def test_empty_controls_return_no_candidates(self):
        self.assertEqual(candidates([], 0.5, 0.5), [])

    def test_inputs_are_not_modified(self):
        controls = [control("格子", [0.1, 0.1, 0.9, 0.9])]
        before = deepcopy(controls)
        candidates(controls, 0.5, 0.5)
        self.assertEqual(controls, before)


if __name__ == "__main__":
    unittest.main()
