# The guide and "Where do I find..." (v22ze-338).  No window is started: this reads docs/USER_GUIDE.md and the text of gui.py.
# Every guide anchor that the program opens must be a heading in the guide, every link inside the guide must land on a
# heading, and the guide must not lose its big sections (build 329 once replaced the guide with an old copy).
import os, re, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def slug(heading):
    """The id pandoc gives a heading: lower case, letters digits _ - . kept, spaces become hyphens."""
    h = re.sub(r"[^\w\s.\-]", "", heading.strip().lower(), flags=re.UNICODE)
    h = re.sub(r"\s+", "-", h)
    return re.sub(r"^[^a-z]+", "", h)


def guide():
    with open(os.path.join(ROOT, "docs", "USER_GUIDE.md"), encoding="utf-8") as f:
        return f.read()


def heading_ids(text):
    ids = set()
    for line in text.split("\n"):
        m = re.match(r"#{1,3} (.+)$", line)
        if m:
            ids.add(slug(m.group(1)))
    return ids


def where_anchors():
    with open(os.path.join(ROOT, "gui.py"), encoding="utf-8") as f:
        src = f.read()
    i = src.index("def _where_dialog(")
    j = src.index("\n    def ", i + 10)
    return sorted(set(re.findall(r'",\s*"([a-z0-9-]+)"\)', src[i:j])))


class GuideAnchors(unittest.TestCase):
    def test_every_where_do_i_find_anchor_is_a_heading(self):
        ids = heading_ids(guide())
        anchors = where_anchors()
        self.assertGreater(len(anchors), 20)
        missing = [a for a in anchors if a not in ids]
        self.assertEqual(missing, [], "gui.py _where_dialog points at headings the guide does not have")

    def test_every_link_inside_the_guide_lands_on_a_heading(self):
        text = guide()
        ids = heading_ids(text)
        bad = sorted(set(a for a in re.findall(r"\]\(#([^)]+)\)", text) if a not in ids))
        self.assertEqual(bad, [])

    def test_the_big_sections_are_all_there(self):
        text = guide()
        for h in ("Octave Lines (two hands)", "Afterword: About MIDI files", "Words (lyrics) and the singing line",
                  "The editing tabs", "Telling me about a problem", "Fingering Numbers"):
            self.assertIn(slug(h), heading_ids(text), h)
        for s in ("Arrow keys", "Boxing a clef", "**Octave**", "**Clef**", "Instrument changes inside a piece",
                  "Background", "Edit lyrics", "Piano Roll, vertical", "View the selected file"):
            self.assertIn(s, text, s)
        self.assertGreater(len(text.split("\n")), 700)

    def test_the_index_names_the_new_topics(self):
        idx = guide().split("# Index", 1)[1]
        for s in ("Background slider", "Clef, changing", "Lyrics (words)", "Karaoke", "Octave marks", "Saving safely"):
            self.assertIn(s, idx, s)


if __name__ == "__main__":
    unittest.main()
