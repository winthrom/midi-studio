"""Right-click help on buttons and tabs (v22ze-353): the table of topics, the lookup, and the bindings.  No window is started."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)


def _gui():
    try:
        import gui
    except Exception:
        raise unittest.SkipTest("gui could not be imported here")
    return gui


def _src():
    with open(os.path.join(ROOT, "gui.py"), encoding="utf-8") as f:
        return f.read()


class Fake:
    def __init__(self, cls, text="", tv=None, tabs=None, own=False):
        self._cls, self._text, self._tv, self._tabs, self._own = cls, text, tv, tabs or [], own

    def winfo_class(self):
        return self._cls

    def cget(self, k):
        return {"text": self._text, "textvariable": self._tv[0] if self._tv else ""}[k]

    def getvar(self, name):
        return self._tv[1]

    def index(self, s):
        return 1 if s.startswith("@5") else len(self._tabs) - 1

    def tab(self, i, opt):
        return self._tabs[i]

    def tabs(self):
        return list(self._tabs)

    def bind(self, seq):
        return "x" if self._own else ""


class Topics(unittest.TestCase):
    def test_every_section_is_a_heading_in_the_guide(self):
        from tests.test_guide_anchors import heading_ids, guide
        gui = _gui()
        ids = heading_ids(guide())
        bad = sorted(set(s for s, _l in gui._HELP_TOPICS.values() if s not in ids))
        self.assertEqual(bad, [])

    def test_every_entry_has_a_one_line_explanation_and_a_button_in_the_program(self):
        gui = _gui()
        literals = set(gui._help_key(m) for m in re.findall(r'"([^"\n]{1,40})"', _src()))
        for key, (section, line) in gui._HELP_TOPICS.items():
            self.assertTrue(line.endswith("."), key)
            self.assertIn(key, literals, "no button or tab in gui.py is called %r" % key)

    def test_lookup_ignores_case_spaces_and_dots(self):
        gui = _gui()
        self.assertEqual(gui.help_topic_for("▶  Play")[0], "the-row-of-buttons-across-the-top")
        self.assertEqual(gui.help_topic_for("Fit Width −")[0], "buttons-at-the-top-of-the-score")
        self.assertEqual(gui.help_topic_for("Note/Rest")[0], "the-editing-tabs")
        self.assertIsNone(gui.help_topic_for("Close"))
        self.assertIsNone(gui.help_topic_for(""))
        self.assertIsNone(gui.help_topic_for(None))


class Widgets(unittest.TestCase):
    def test_a_button_is_found_by_its_text_and_by_its_text_variable(self):
        gui = _gui()
        self.assertEqual(gui._help_widget_topic(Fake("Button", "Zoom +"))[1], "buttons-at-the-top-of-the-score")
        hit = gui._help_widget_topic(Fake("Button", "Click: OFF", tv=("v", "Click: ON")))
        self.assertEqual(hit[0], "Click: ON")

    def test_a_tab_is_found_under_the_pointer(self):
        gui = _gui()
        nb = Fake("TNotebook", tabs=["Note/Rest", "Accidental", "Select"])
        self.assertEqual(gui._help_widget_topic(nb, 5, 5)[0], "Accidental")

    def test_the_tab_that_has_its_own_right_click_menu_is_left_to_it(self):
        gui = _gui()
        nb = Fake("TNotebook", tabs=["Note/Rest", "Accidental", "Select"], own=True)
        self.assertIsNone(gui._help_widget_topic(nb, 99, 5, skip_own_tab_menu=True))
        self.assertEqual(gui._help_widget_topic(nb, 99, 5)[0], "Select")   # F1 has no such menu to clash with

    def test_other_widgets_get_no_help_menu(self):
        gui = _gui()
        for cls in ("Canvas", "Listbox", "Entry", "Label", "Text", "Treeview"):
            self.assertIsNone(gui._help_widget_topic(Fake(cls, "Zoom +")), cls)


class Bindings(unittest.TestCase):
    def test_the_bindings_are_installed_and_control_click_is_not_one_of_them(self):
        src = _src()
        i = src.index("def _install_help_bindings(")
        body = src[i:src.index("    def _help_open(", i)]
        for s in ('"<Button-3>"', '"<Button-2>"', '"<F1>"'):
            self.assertIn(s, body)
        self.assertNotIn("Control-Button-1", body)   # on Windows and Linux that click would also press the button
        self.assertIn("self._install_help_bindings()", src)


if __name__ == "__main__":
    unittest.main()
