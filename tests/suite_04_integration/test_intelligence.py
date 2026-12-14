from importlib.util import find_spec
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from orion.adapter import dispatch
from orion.agents.team import route
from orion.core import Core
from orion.memory import Memory
from orion.workspace import Workspace


class IntelligenceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.memory = Memory(self.root / "data.sqlite3")
        self.core = Core(self.memory, system_enabled=True, workspace=Workspace(self.root))

    def call(self, method, **fields):
        return dispatch(self.core, json.dumps({"protocol": 1, "method": method, **fields}).encode())

    def index(self, name="ملخص.txt", semantic=False):
        return self.call("library-index", name=name, semantic=semantic, confirmed=True)

    def search(self, text, semantic=False):
        return self.call("library-search", text=text, semantic=semantic, confirmed=True)

    def test_local_index_and_replacement(self):
        path = self.root / "ملخص.txt"
        path.write_text("الأَنْظِمَة الرقمية", encoding="utf-8")
        self.assertIn(path.name, self.call("library-files")["names"])
        self.assertEqual(self.index()["chunks"], 1)
        self.assertIn("ملخص.txt · L1", self.search("الانظمة")["text"])
        path.write_text("ORION", encoding="utf-8")
        self.index()
        self.assertFalse(self.search("الانظمة")["matches"])
        self.assertEqual(self.search("orion")["matches"][0]["name"], path.name)
        path.write_bytes(b"\x00")
        self.assertFalse(self.index()["ok"])
        self.assertTrue(self.search("ORION")["matches"])
        self.assertFalse(self.call("library-remove", name=path.name, confirmed=False)["ok"])
        self.assertEqual(self.call("library-remove", name=path.name, confirmed=True)["removed"], 1)
        self.assertTrue(path.exists())
        self.assertFalse(self.search("ORION")["matches"])

    def test_import_boundaries(self):
        for name in (
            "../../outside.txt",
            "C:\\secret.pdf",
            "data.sqlite3",
            "CON.xlsx",
            ".env",
            "/tmp/file.txt",
            "x.docm",
        ):
            self.assertFalse(self.index(name)["ok"])
        with patch("orion.library.embed") as embed:
            self.assertFalse(
                self.call("library-index", name="test.txt", semantic=True, confirmed=1)["ok"]
            )
            for name in ("library", "file-read", "system", "agent-memory"):
                self.core = Core(
                    self.memory, system_enabled=True, workspace=Workspace(self.root), denied={name}
                )
                self.assertEqual(self.index(semantic=True)["code"], "permission_denied")
            embed.assert_not_called()

    @unittest.skipUnless(
        all(find_spec(n) for n in ("docx", "openpyxl", "pypdf", "reportlab")), "optional readers"
    )
    def test_office_and_pdf(self):
        from docx import Document
        from openpyxl import Workbook
        from reportlab.pdfgen.canvas import Canvas

        doc = Document()
        doc.add_paragraph("قيمة المقاومة")
        doc.save(self.root / "note.docx")
        book = Workbook()
        book.active.append(["تيار", 10])
        book.save(self.root / "book.xlsx")
        book.close()
        pdf = Canvas(str(self.root / "text.pdf"))
        pdf.drawString(30, 720, "circuit impedance")
        pdf.save()
        for name, term, source in (
            ("note.docx", "المقاومة", "¶1"),
            ("book.xlsx", "تيار", "R1"),
            ("text.pdf", "impedance", "p.1"),
        ):
            self.assertTrue(self.index(name)["ok"])
            self.assertIn(source, self.search(term)["text"])

    @unittest.skipUnless(find_spec("faiss"), "optional semantic search")
    def test_faiss_local_embeddings(self):
        (self.root / "bike.txt").write_text("bicycle")
        (self.root / "lamp.txt").write_text("lamp")

        def embed(url, payload, headers, timeout, **kw):
            self.assertEqual(url, "http://127.0.0.1:11434/api/embed")
            self.assertEqual(payload["model"], "bge-m3")
            return {
                "embeddings": [
                    ([1, 0] if text == "lamp" else [0, 1]) + [0] * 1022 for text in payload["input"]
                ]
            }

        with patch("orion.library.http_json", side_effect=embed):
            for name in ("bike.txt", "lamp.txt"):
                self.assertTrue(self.index(name, True)["ok"])
            self.assertEqual(self.search("دراجة", True)["matches"][0]["name"], "bike.txt")
        with patch("orion.library.http_json", return_value={"embeddings": [[0] * 1024]}):
            self.assertFalse(self.index("bike.txt", True)["ok"])
        self.assertIn("bike.txt", self.search("bicycle")["text"])

    def test_team_routes_and_checks_evidence(self):
        for text, role in [
            ("اكتب كود", "coding"),
            ("PID", "engineering"),
            ("خطط لمشروع", "planner"),
            ("قارن", "researcher"),
        ]:
            self.assertEqual(route(text), role)
        (self.root / "one.txt").write_text("PID controller")
        self.index("one.txt")
        fields = dict(text="PID", semantic=False, sources=True, role="auto", confirmed=True)
        with patch("orion.agents.team.ask", return_value={"text": "Check [1]"}) as ask:
            self.assertEqual(self.call("team-route", text="PID", role="auto")["text"], "engineering")
            ask.assert_not_called()
            result = self.call("team-answer", **fields)
            self.assertIn("one.txt", result["sources"])
            self.assertEqual(ask.call_args.args[0], "engineering")
            self.assertTrue(
                self.call(
                    "team-review",
                    text="PID",
                    answer=result["text"],
                    sources=result["sources"],
                    confirmed=True,
                )["ok"]
            )
            self.assertEqual(ask.call_args.args[0], "critic")
            ask.return_value = {"text": "[4]"}
            self.assertFalse(self.call("team-answer", **fields)["ok"])
            ask.reset_mock()
            self.assertFalse(self.call("team-answer", **{**fields, "text": "unmatched"})["ok"])
            for name in (
                "team",
                "lab",
                "cognitive",
                "agent-engineering",
                "agent-supervisor",
                "library",
                "agent-memory",
            ):
                self.core = Core(self.memory, denied={name})
                self.assertEqual(self.call("team-answer", **fields)["code"], "permission_denied")
            ask.assert_not_called()

    def test_history_requires_consent_and_errors_exclude_content(self):
        fields = {"messages": [["YOU", "secretcontent"]]}
        self.assertFalse(self.call("history-save", **fields, confirmed=False)["ok"])
        self.assertEqual(self.call("history-search", text="")["text"], "—")
        self.assertTrue(self.call("history-save", **fields, confirmed=True)["ok"])
        self.assertIn("secretcontent", self.call("history-search", text="SECRET")["text"])
        with patch("orion.agents.rpc.ask", side_effect=ValueError("secretcontent")):
            self.call("agent-ask", role="general", text="secretcontent", confirmed=True)
        log = self.call("diagnostic-errors")["text"]
        self.assertIn("model_error", log)
        self.assertNotIn("secretcontent", log)
        self.core = Core(self.memory, {"read"})
        self.assertFalse(self.call("history-clear", confirmed=True)["ok"])
        self.core = Core(self.memory)
        self.assertTrue(self.call("history-clear", confirmed=True)["ok"])
        self.assertEqual(self.call("history-search", text="")["text"], "—")

    def test_iraqi(self):
        self.assertEqual(self.call("prepare", text="شعندي مهام؟")["plan"]["intent"], "tasks")
        for text in ("ضيفلي مهمة مراجعة", "كملت مهمة ٢"):
            plan = self.call("prepare", text=text)["plan"]
            self.assertTrue(plan["requires_approval"])
        self.assertEqual(plan["steps"][0]["args"], ("2",))
