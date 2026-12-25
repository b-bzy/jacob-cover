import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from agent_scene import products
from pick_style import random_style


class PipelineTests(unittest.TestCase):
    def test_products(self):
        names = {hit["name"] for hit in products("Claude Code、Codex 和 GitHub Copilot")}
        self.assertEqual(names, {"Claude Code", "Codex", "GitHub Copilot"})
        self.assertEqual(products("没有提到任何产品"), [])

    def test_selection(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            state = root / "state.json"
            packs = ["a", "b", "c"]
            source = root / "input"
            seen = []
            for i in range(3):
                source.write_text(str(i))
                seen.append(random_style(source, packs, state)[0])
            self.assertEqual(set(seen), set(packs))
            other = root / "copy"
            other.write_text("0")
            self.assertEqual(random_style(other, packs, state), (seen[0], False))
            other.write_text("new")
            self.assertTrue(random_style(other, packs, state)[1])
