"""Integration tests with the installed Spec Kit and a recording Copilot double."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "ciclo.py"
FOLDER = "specs/001-example"


class Flow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.home = self.root / "home"
        self.env = dict(os.environ, COPILOT_HOME=str(self.home))
        self.env.pop("SPECIFY_FEATURE_DIRECTORY", None)

    def invoke(self, *args, success=True):
        r = subprocess.run([sys.executable, str(SCRIPT), *args], env=self.env,
                           cwd=self.root, text=True, capture_output=True, timeout=35)
        self.assertEqual(r.returncode == 0, success, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def test_install(self):
        self.invoke("instalar")
        self.invoke("instalar")
        path = self.home / "skills/ciclo/SKILL.md"
        self.assertIn("## feature", path.read_text())
        path.write_text("personalizado")
        self.invoke("instalar", success=False)
        self.assertEqual(path.read_text(), "personalizado")

    def test_uninitialized(self):
        self.invoke("iniciar", "hello", success=False)
        self.assertFalse((self.root / ".specify").exists())

    def project(self):
        if os.name != "posix" or not shutil.which("specify"):
            self.skipTest("Integration requires POSIX and specify-cli")
        self.invoke("instalar")
        cli = self.root / "copilot"
        cli.write_text("""#!/usr/bin/env python3
import sys, json, os
assert os.environ['SPECKIT_COPILOT_ALLOW_ALL_TOOLS']=='0'
with open("calls", "a") as f:
    print(json.dumps(sys.argv[1:]),file=f)
""")
        cli.chmod(0o755)
        self.env["PATH"] = str(self.root) + os.pathsep + self.env["PATH"]
        self.assertEqual(Path(shutil.which("copilot", path=self.env["PATH"])), cli)
        subprocess.run(["specify", "init", "--here", "--force", "--non-interactive",
                        "--integration", "copilot", "--ignore-agent-tools"],
                       env=self.env, cwd=self.root, stdout=subprocess.DEVNULL,
                       check=True, timeout=35)
        self.invoke("diagnostico")
        self.invoke("iniciar", "validar página $(touch unexpected)")
        self.run_dir, = (self.root / ".specify/workflows/runs").iterdir()
        self.key = self.run_dir.name
        self.assertEqual(self.state()["current_step_id"], "revisar-spec")

    def state(self):
        return json.loads((self.run_dir / "state.json").read_text())

    def test_reject(self):
        self.project()
        self.invoke("rejeitar", self.key, "requisitos", success=False)
        self.assertEqual(self.state()["status"], "aborted")
        self.assertNotIn("speckit-plan", (self.root / "calls").read_text())

    def test_flow(self):
        self.project()
        def approve(gate, ok=True, folder=FOLDER):
            self.invoke("aprovar", self.key, gate, folder, success=ok)
        feature = self.root / FOLDER
        feature.mkdir(parents=True)
        (self.root / ".specify/feature.json").write_text(json.dumps({"feature_directory": FOLDER}))
        approve("requisitos", False)
        (feature / "spec.md").write_text("Aceitar 100")
        approve("requisitos", False, "specs/outra")
        approve("requisitos")
        self.assertEqual(self.state()["current_step_id"], "revisar-plano")
        approve("requisitos", False)
        approve("desenho", False)
        (feature / "plan.md").write_text("Validar limite")
        (feature / "tasks.md").write_text("- [ ] T001 teste")
        approve("desenho")
        self.assertEqual(self.state()["current_step_id"], "revisar-entrega")
        approve("entrega", False)
        (feature / "tasks.md").write_text("- [x] T001 teste")
        approve("entrega")
        self.assertEqual(self.state()["status"], "completed")
        calls = [json.loads(row) for row in (self.root / "calls").read_text().splitlines()]
        self.assertEqual(len(calls), 10)
        self.assertTrue(all(c[0] == "-p" and len(c) == 2 for c in calls))
        self.assertEqual([c[1].split()[0] for c in calls if c[1].startswith("/")],
                         ["/speckit-" + cmd for cmd in "specify clarify plan tasks analyze implement converge".split()])
        self.assertIn("ciclo-cenarios", calls[2][1])
        self.assertIn("ciclo-revisao", calls[8][1])
        self.assertFalse((self.root / "unexpected").exists())
