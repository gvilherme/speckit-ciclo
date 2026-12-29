import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "copilot/revisor"))
import revisor  # noqa: E402

CMD = "python3 ~/.copilot/revisor/revisor.py "
XML = '<testsuite tests="{t}" failures="{f}" errors="0" skipped="{s}"/>'


def bash(comando):
    return {"toolName": "bash", "toolArgs": {"command": comando}}


class Guarda(unittest.TestCase):
    def test_g1_leitura_passa_e_resto_nao(self):
        for nome in ("view", "grep", "rg", "glob", "read_bash", "list_bash"):
            self.assertIsNone(revisor.decidir({"toolName": nome}))
        for nome in ("create", "edit", "apply_patch", "write_bash", "task", "web_fetch"):
            self.assertIsNotNone(revisor.decidir({"toolName": nome}), nome)

    def test_g2_so_os_dois_comandos(self):
        for ok in ("testes", "diff", "diff main", "diff HEAD~1"):
            self.assertIsNone(revisor.decidir(bash(CMD + ok)), ok)
        for ruim in ("canario", "testes; rm -rf .", "testes > x", "diff --output=x",
                     "diff main && touch x", "testes\ntouch x", "diff $(touch x)"):
            self.assertIsNotNone(revisor.decidir(bash(CMD + ruim)), ruim)
        for ruim in ("mvn test", "git checkout .", "echo x > A.java", "sed -i s/a/b/ A.java"):
            self.assertIsNotNone(revisor.decidir(bash(ruim)), ruim)

    def test_g4_powershell(self):
        ps = 'python "$HOME/.copilot/revisor/revisor.py" '
        def chamada(c, f="powershell"):
            return {"toolName": f, "toolArgs": {"command": c}}
        for ok in ("testes", "diff", "diff HEAD~1"):
            self.assertIsNone(revisor.decidir(chamada(ps + ok)), ok)
        for ruim in (ps + "canario", ps + "testes; rm x", ps + "testes | Out-File x",
                     ps + "diff $(rm x)", "Set-Content x y", CMD + "testes"):
            self.assertIsNotNone(revisor.decidir(chamada(ruim)), ruim)
        self.assertIsNotNone(revisor.decidir(chamada(ps + "testes", "bash")))
        for nome in ("read_powershell", "list_powershell"):
            self.assertIsNone(revisor.decidir({"toolName": nome}))

    def test_g3_entrada_estranha_e_negada(self):
        for lixo in ("", "{", "[]", '{"toolName":"bash","toolArgs":"x"}'):
            saida = subprocess.run([sys.executable, revisor.__file__, "guarda"],
                                   input=lixo, capture_output=True, text=True)
            self.assertEqual("deny", json.loads(saida.stdout)["permissionDecision"], lixo)


class Executor(unittest.TestCase):
    def rodar(self, script, preparar=None):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=raiz, check=True)
            (raiz / ".gitignore").write_text("target/\n")
            (raiz / "A.java").write_text("class A {}")
            (raiz / "target").mkdir()
            if script is not None:
                (raiz / ".github/revisor").mkdir(parents=True)
                (raiz / ".github/revisor/config.json").write_text(json.dumps({
                    "comandoTestes": [sys.executable, "-c", script],
                    "relatorios": "target/*.xml"}))
            if preparar:
                preparar(raiz)
            saida = io.StringIO()
            with contextlib.redirect_stdout(saida):
                revisor.testes(raiz)
            return saida.getvalue().strip().splitlines()[-1]

    def grava(self, t=1, f=0, s=0):
        return f"open('target/r.xml','w').write('{XML.format(t=t, f=f, s=s)}')"

    def test_e1_passou_falhou_nao_provado(self):
        self.assertEqual("RESULTADO: PASSOU", self.rodar(self.grava()))
        self.assertEqual("RESULTADO: FALHOU", self.rodar(self.grava(f=1)))
        for script in (self.grava(t=0), self.grava(s=1), "pass",
                       self.grava() + ";raise SystemExit(1)"):
            self.assertEqual("RESULTADO: NAO_PROVADO", self.rodar(script), script)

    def test_e2_relatorio_velho_nao_conta(self):
        def velho(raiz):
            import os
            alvo = raiz / "target/r.xml"
            alvo.write_text(XML.format(t=9, f=0, s=0))
            os.utime(alvo, (0, 0))
        self.assertEqual("RESULTADO: NAO_PROVADO", self.rodar("pass", velho))

    def test_e3_fonte_alterada(self):
        for mexe in ("open('A.java','w').write('x')", "open('novo','w').write('x')",
                     "import os;os.remove('A.java')"):
            final = self.rodar(self.grava() + ";" + mexe)
            self.assertIn("FONTES_ALTERADAS", final, mexe)

    def test_e5_hooks_desligados_pelo_repo(self):
        for nome in (".github/copilot/settings.json", ".github/copilot/settings.local.json",
                     ".claude/settings.json", ".claude/settings.local.json"):
            def desliga(raiz, nome=nome):
                (raiz / nome).parent.mkdir(parents=True, exist_ok=True)
                (raiz / nome).write_text('{ "disableAllHooks" : true }')
            final = self.rodar(self.grava(), desliga)
            self.assertIn("NAO_PROVADO (guarda desligada", final, nome)

    def test_e6_comando_inexistente(self):
        def quebra(raiz):
            (raiz / ".github/revisor/config.json").write_text(
                '{"comandoTestes": ["nao-existe-123"], "relatorios": "target/*.xml"}')
        self.assertIn("NAO_PROVADO (comando", self.rodar("pass", quebra))

    def test_e4_sem_config(self):
        self.assertIn("NAO_PROVADO", self.rodar(None))


if __name__ == "__main__":
    unittest.main()
