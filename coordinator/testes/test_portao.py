"""Testes do portão. O ID da regra (REGRAS.md) está no nome de cada teste."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PORTAO = Path(__file__).resolve().parents[1] / "copilot/coordinator/portao.py"
TESTE = "src/test/java/exemplo/TarifaTest.java"
CODIGO = "src/main/java/exemplo/Tarifa.java"
REGRAS = "docs/regras.md"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self.tmp.name) / "repo"
        self.estado = Path(self.tmp.name) / "estado"
        self.gravar(REGRAS, "## RN-001: tarifa\n")
        self.gravar(TESTE, '@DisplayName("RN-001: quinto")\n')
        self.gravar(CODIGO, "class Tarifa {}\n")
        for args in (["init", "-q"], ["add", "-A"],
                     ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base"]):
            subprocess.run(["git", *args], cwd=self.raiz, check=True)

    def tearDown(self):
        self.tmp.cleanup()

    def gravar(self, nome, texto):
        arquivo = self.raiz / nome
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        arquivo.write_text(texto, encoding="utf-8")

    def rodar(self, evento, bruto=None, **campos):
        entrada = bruto or json.dumps({"sessionId": "s", "cwd": str(self.raiz), **campos})
        saida = subprocess.run(
            [sys.executable, str(PORTAO), evento], input=entrada, capture_output=True,
            encoding="utf-8", check=True,
            env={**os.environ, "PORTAO_ESTADO": str(self.estado)}).stdout
        return json.loads(saida) if saida else {}

    def pre(self, ferramenta, **args):
        saida = self.rodar("pre", toolName=ferramenta, toolArgs=args)
        return saida.get("permissionDecision")

    def revisor(self, veredito):
        self.rodar("subfim", agentName="revisor", response=f"tabela\n\n**{veredito}**")

    def motivo_fim(self):
        return self.rodar("fim").get("reason", "")


class Portao(Base):
    def test_C1_rn_e_configuracao_perguntam(self):
        self.assertEqual("ask", self.pre("edit", path=REGRAS))
        self.assertEqual("ask", self.pre("create", path=".github/revisor/config.json"))

    def test_C2_teste_existente_pergunta_e_novo_passa(self):
        self.assertEqual("ask", self.pre("edit", path=str(self.raiz / TESTE)))
        self.assertIsNone(self.pre("create", path="src/test/java/exemplo/NovoTest.java"))

    def test_C2_apply_patch_em_teste_existente_pergunta(self):
        patch = f"*** Begin Patch\n*** Update File: {TESTE}\n@@\n-a\n+b\n*** End Patch\n"
        saida = self.rodar("pre", toolName="apply_patch", toolArgs=patch)
        self.assertEqual("ask", saida["permissionDecision"])

    def test_C3_porta_nova_pergunta(self):
        self.assertEqual("ask", self.pre("create", path="src/main/java/x/port/out/SaldoPort.java"))

    def test_C4_codigo_com_rn_sem_teste_e_negado(self):
        self.assertIsNone(self.pre("edit", path=CODIGO))
        self.gravar(REGRAS, "## RN-001: tarifa\n## RN-002: isenção\n")
        self.assertEqual("deny", self.pre("edit", path=CODIGO))

    def test_C5_so_revisor_e_explore(self):
        self.assertIsNone(self.pre("task", agent_type="revisor"))
        self.assertIsNone(self.pre("task", agent_type="explore"))
        self.assertEqual("deny", self.pre("task", agent_type="general-purpose"))

    def test_C6_terceira_reprovacao_trava_e_mensagem_nova_destrava(self):
        for _ in range(2):
            self.revisor("REPROVADO")
        self.assertIsNone(self.pre("edit", path=CODIGO))
        self.revisor("REPROVADO")
        self.assertEqual("deny", self.pre("edit", path=CODIGO))
        self.rodar("prompt", prompt="pode tentar assim")
        self.assertIsNone(self.pre("edit", path=CODIGO))

    def test_C6_bloqueio_do_portao_nao_conta_como_mensagem_do_usuario(self):
        for _ in range(3):
            self.revisor("REPROVADO")
        self.rodar("prompt", prompt="Portão: C8: sem teste: RN-002.")
        self.assertEqual("deny", self.pre("edit", path=CODIGO))

    def test_C7_teste_alterado_pelo_terminal_barra_o_fim(self):
        self.rodar("prompt")
        self.gravar(TESTE, '@DisplayName("RN-001: afrouxado")\n')
        self.assertIn("C7", self.motivo_fim())

    def test_C7_edicao_aprovada_nao_barra(self):
        self.rodar("prompt")
        self.gravar(TESTE, '@DisplayName("RN-001: aprovado")\n')
        self.rodar("post", toolName="edit", toolArgs={"path": TESTE})
        self.assertEqual("", self.motivo_fim())

    def test_C7_alteracao_anterior_a_sessao_e_do_usuario(self):
        self.gravar(TESTE, '@DisplayName("RN-001: eu mesmo mudei")\n')
        self.rodar("prompt")
        self.assertEqual("", self.motivo_fim())

    def test_C8_rn_sem_teste_barra_o_fim(self):
        self.rodar("prompt")
        self.gravar(REGRAS, "## RN-001: tarifa\n## RN-002: isenção\n")
        self.rodar("post", toolName="edit", toolArgs={"path": REGRAS})
        self.assertIn("C8: sem teste: RN-002", self.motivo_fim())

    def test_C8_rn_antiga_sem_teste_nao_barra(self):
        self.gravar(REGRAS, "## RN-001: tarifa\n\n## RN-007: antiga\n")
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit",
                        "-qam", "legado"], cwd=self.raiz, check=True)
        self.rodar("prompt")
        self.assertEqual("", self.motivo_fim())
        self.assertIsNone(self.pre("edit", path=CODIGO))
        # RN nova ao lado não acorda a antiga, nem com CRLF do Windows
        self.gravar(REGRAS, "## RN-001: tarifa\r\n\r\n## RN-007: antiga\r\n\r\n## RN-008: nova\r\n")
        self.rodar("post", toolName="edit", toolArgs={"path": REGRAS})
        self.assertIn("C8: sem teste: RN-008.", self.motivo_fim())

    def test_C4_rn_alterada_sem_teste_tambem_conta(self):
        self.gravar(TESTE, "vazio\n")
        self.assertIsNone(self.pre("edit", path=CODIGO))
        self.gravar(REGRAS, "## RN-001: tarifa nova\n")
        self.assertEqual("deny", self.pre("edit", path=CODIGO))

    def test_C9_codigo_sem_revisao_barra_ate_o_revisor_ver(self):
        self.rodar("prompt")
        self.gravar(CODIGO, "class Tarifa { int x; }\n")
        self.assertIn("C9", self.motivo_fim())
        self.revisor("APROVADO")
        self.assertEqual("", self.motivo_fim())
        self.gravar(CODIGO, "class Tarifa { int y; }\n")
        self.assertIn("C9", self.motivo_fim())

    def test_C9_libera_depois_de_tres_barradas(self):
        self.rodar("prompt")
        self.gravar(CODIGO, "class Tarifa { int x; }\n")
        self.assertEqual([True, True, True, False], [bool(self.motivo_fim()) for _ in range(4)])

    def test_C10_comandos_reservados(self):
        for comando in ("git commit -am x", "git -C . push", "cat ~/.copilot/x",
                        "python portao.py canario"):
            self.assertEqual("deny", self.pre("bash", command=comando), comando)
        self.assertIsNone(self.pre("powershell", command="mvn -q test; git status"))

    def test_C11_entrada_estranha_e_pasta_sem_git_negam(self):
        self.assertEqual("deny", self.pre("bash"))
        saida = self.rodar("pre", toolName="edit", toolArgs={"path": "a"}, cwd=self.tmp.name)
        self.assertEqual("deny", saida["permissionDecision"])


if __name__ == "__main__":
    unittest.main()
