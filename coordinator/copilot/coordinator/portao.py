#!/usr/bin/env python3
"""Portão do agente coordinator: regras que não podem falhar (REGRAS.md).

Uso (chamado pelos hooks): portao.py pre | post | prompt | subfim | fim
"""
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PADRAO = {"regras": "docs/regras.md",
          "testes": ["src/test/"],
          "producao": ["src/main/"],
          "portas": ["port/in/", "port/out/"]}
AGENTES = {"revisor", "explore"}
EDICAO = {"edit", "create", "apply_patch", "str_replace_editor",
          "str_replace_based_edit_tool"}
TERMINAL = {"bash", "powershell"}
PROIBIDO = re.compile(r"\bgit\b[^|;&\n]*\s(commit|push|reset|rebase|stash)\b"
                      r"|\.copilot\b|portao\.py")
VEREDITO = re.compile(r"\b(REPROVADO|NÃO PROVADO|APROVADO)\b")
MAX_REPROVADO, MAX_BARRADAS = 3, 3


def git(raiz, *args):
    return subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=raiz,
                          check=True, capture_output=True).stdout


def secoes(texto):
    """{'RN-001': texto da seção}, sem depender de fim de linha."""
    partes = re.split(r"^#{1,6}\s*(RN-\d+)", "\n".join(texto.splitlines()), flags=re.M)
    return {i: corpo.strip() for i, corpo in zip(partes[1::2], partes[2::2])}


class Repo:
    def __init__(self, cwd):
        self.raiz = Path(git(cwd, "rev-parse", "--show-toplevel").decode().strip()).resolve()
        arquivo = self.raiz / ".github/coordinator/config.json"
        self.cfg = dict(PADRAO)
        if arquivo.is_file():
            self.cfg.update(json.loads(arquivo.read_text(encoding="utf-8")))

    def relativo(self, caminho, cwd):
        completo = (Path(cwd) / caminho).resolve()
        try:
            return completo.relative_to(self.raiz).as_posix()
        except ValueError:
            return completo.as_posix()

    def tem(self, chave, rel):
        return any("/" + trecho in "/" + rel for trecho in self.cfg[chave])

    def protegido(self, rel):
        return (rel == self.cfg["regras"] or self.tem("testes", rel)
                or rel.startswith((".github/revisor/", ".github/coordinator/")))

    def no_head(self, rel):
        return subprocess.run(["git", "cat-file", "-e", "HEAD:" + rel], cwd=self.raiz,
                              capture_output=True).returncode == 0

    def hash(self, rel):
        arquivo = self.raiz / rel
        if not arquivo.is_file():
            return None
        return hashlib.sha256(arquivo.read_bytes()).hexdigest()

    def alterados(self):
        """Arquivos diferentes do HEAD, inclusive novos não ignorados."""
        nomes = git(self.raiz, "diff", "--name-only", "--no-renames", "-z", "HEAD", "--")
        nomes += git(self.raiz, "ls-files", "-o", "--exclude-standard", "-z")
        return sorted({n.decode() for n in nomes.split(b"\0") if n})

    def rns_sem_teste(self):
        """RNs criadas ou alteradas em relação ao HEAD e sem teste."""
        regras = self.raiz / self.cfg["regras"]
        if not regras.is_file():
            return []
        antes = ""
        if self.no_head(self.cfg["regras"]):
            antes = git(self.raiz, "show", "HEAD:" + self.cfg["regras"]).decode("utf-8")
        antes = secoes(antes)
        ids = [i for i, texto in secoes(regras.read_text(encoding="utf-8")).items()
               if antes.get(i) != texto]
        nomes = git(self.raiz, "ls-files", "-co", "--exclude-standard", "-z").split(b"\0")
        testes = ""
        for nome in (n.decode() for n in nomes if n):
            if self.tem("testes", nome) and (self.raiz / nome).is_file():
                testes += (self.raiz / nome).read_text(encoding="utf-8", errors="replace")
        return [i for i in ids
                if not re.search(i.replace("-", "[-_]") + r"(?!\d)", testes)]

    def retrato_producao(self):
        nomes = [n for n in self.alterados() if self.tem("producao", n)]
        if not nomes:
            return None
        return hashlib.sha256(json.dumps([[n, self.hash(n)] for n in nomes]).encode()).hexdigest()


# ---------- estado por sessão ----------

def pasta_estado():
    return Path(os.environ.get("PORTAO_ESTADO") or Path.home() / ".copilot/coordinator/estado")


def arquivo_estado(entrada, repo):
    chave = f"{entrada.get('sessionId', '')}|{repo.raiz}"
    return pasta_estado() / (hashlib.sha256(chave.encode()).hexdigest()[:24] + ".json")


def ler(entrada, repo):
    arquivo = arquivo_estado(entrada, repo)
    if arquivo.is_file():
        return json.loads(arquivo.read_text(encoding="utf-8"))
    # o que já estava alterado antes da sessão é do usuário
    return {"aprovados": {n: repo.hash(n) for n in repo.alterados() if repo.protegido(n)},
            "reprovados": 0, "barradas": 0, "revisto": repo.retrato_producao()}


def gravar(entrada, repo, estado):
    arquivo = arquivo_estado(entrada, repo)
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(estado), encoding="utf-8")


# ---------- eventos ----------

def argumentos(entrada):
    args = entrada.get("toolArgs")
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            pass  # apply_patch manda o patch como texto puro
    return args


def alvos(ferramenta, args):
    """Caminhos que uma ferramenta de edição vai tocar."""
    if ferramenta == "apply_patch":
        texto = args if isinstance(args, str) else args.get("patch") or args.get("input")
        achados = re.findall(r"^\*\*\* (?:Add File|Update File|Delete File|Move to): (.+?)\s*$",
                             texto, re.M)
        if not achados:
            raise ValueError("patch sem arquivos")
        return achados
    return [args["path"]]


def decidir(entrada):
    """None deixa seguir; ('deny'|'ask', motivo) caso contrário."""
    ferramenta, args = entrada.get("toolName"), argumentos(entrada)
    if ferramenta == "task":
        agente = args.get("agent_type")
        if agente not in AGENTES:
            return "deny", f"C5: o agente '{agente}' escapa do portão. Use revisor ou explore, ou faça você mesmo."
        return None
    if ferramenta in TERMINAL:
        if PROIBIDO.search(args["command"]):
            return "deny", "C10: comando reservado ao usuário (commit, push, reset, stash, .copilot, portão)."
        return None
    if ferramenta not in EDICAO:
        return None
    repo = Repo(entrada["cwd"])
    estado = ler(entrada, repo)
    pergunta = None
    for caminho in alvos(ferramenta, args):
        rel = repo.relativo(caminho, entrada["cwd"])
        if "/.copilot/" in "/" + rel:
            return "deny", "C10: o coordinator não edita a própria guarda."
        if estado["reprovados"] >= MAX_REPROVADO:
            return "deny", ("C6: o revisor reprovou 3 vezes. Pare, encerre o turno explicando o impasse "
                            "e espere a resposta do usuário.")
        if repo.tem("producao", rel) and (faltam := repo.rns_sem_teste()):
            return "deny", f"C4: escreva primeiro o teste de {', '.join(faltam)}."
        existe = (repo.raiz / rel).is_file()
        if rel == repo.cfg["regras"] or rel.startswith((".github/revisor/", ".github/coordinator/")):
            pergunta = f"C1: alterar RN ou configuração: {rel}"
        elif repo.tem("testes", rel) and repo.no_head(rel):
            pergunta = f"C2: alterar teste que já existe: {rel}"
        elif repo.tem("portas", rel) and not existe:
            pergunta = f"C3: porta nova na arquitetura: {rel}"
    return ("ask", pergunta) if pergunta else None


def pre(entrada):
    try:
        decisao = decidir(entrada)
    except Exception as erro:  # C11: na dúvida, nega
        decisao = "deny", f"C11: o portão não entendeu a chamada ({type(erro).__name__})"
    if decisao:
        return {"permissionDecision": decisao[0],
                "permissionDecisionReason": "Portão: " + decisao[1]}


def post(entrada):
    """Só roda se a ferramenta executou, ou seja, depois da aprovação."""
    ferramenta = entrada.get("toolName")
    if ferramenta not in EDICAO:
        return
    repo = Repo(entrada["cwd"])
    estado = ler(entrada, repo)
    for caminho in alvos(ferramenta, argumentos(entrada)):
        rel = repo.relativo(caminho, entrada["cwd"])
        if repo.protegido(rel):
            estado["aprovados"][rel] = repo.hash(rel)
    gravar(entrada, repo, estado)


def prompt(entrada):
    # o CLI também dispara este evento para o motivo de bloqueio do agentStop
    if entrada.get("prompt", "").startswith("Portão:"):
        return
    repo = Repo(entrada["cwd"])
    estado = ler(entrada, repo)
    estado["reprovados"] = estado["barradas"] = 0
    gravar(entrada, repo, estado)


def subfim(entrada):
    if entrada.get("agentName") != "revisor":
        return
    vereditos = VEREDITO.findall(entrada.get("response", ""))
    if not vereditos:
        return
    repo = Repo(entrada["cwd"])
    estado = ler(entrada, repo)
    estado["revisto"] = repo.retrato_producao()
    if vereditos[-1] == "REPROVADO":
        estado["reprovados"] += 1
    gravar(entrada, repo, estado)


def pendencias(repo, estado):
    faltas = []
    mexidos = [n for n in repo.alterados()
               if repo.protegido(n) and repo.no_head(n)
               and estado["aprovados"].get(n, "") != repo.hash(n)]
    if mexidos:
        faltas.append(f"C7: alterado sem aprovação: {', '.join(mexidos)}. Desfaça a sua alteração.")
    if semteste := repo.rns_sem_teste():
        faltas.append(f"C8: sem teste: {', '.join(semteste)}.")
    retrato = repo.retrato_producao()
    if retrato and retrato != estado["revisto"]:
        faltas.append("C9: o revisor não viu o código atual. Acione o agente revisor.")
    return faltas


def fim(entrada):
    repo = Repo(entrada["cwd"])
    estado = ler(entrada, repo)
    faltas = pendencias(repo, estado)
    if not faltas or estado["barradas"] >= MAX_BARRADAS:
        return
    estado["barradas"] += 1
    gravar(entrada, repo, estado)
    return {"decision": "block", "reason": "Portão: " + " ".join(faltas)}


EVENTOS = {"pre": pre, "post": post, "prompt": prompt, "subfim": subfim, "fim": fim}


def main(argv):
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) != 1 or argv[0] not in EVENTOS:
        print(__doc__)
        return 2
    saida = EVENTOS[argv[0]](json.load(sys.stdin))
    if saida:
        print(json.dumps(saida, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
