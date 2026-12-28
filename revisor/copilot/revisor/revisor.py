#!/usr/bin/env python3
"""Guarda (hook preToolUse) e executor de evidências do agente revisor.

Uso: revisor.py guarda | testes | diff [ref]
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

LEITURA = {"view", "grep", "rg", "glob", "read_bash", "list_bash",
           "read_powershell", "list_powershell"}
MODOS = r" (testes|diff( [A-Za-z0-9_][A-Za-z0-9_./~^-]*)?)"
# uma forma de chamada por terminal; nada além disso passa (G2, G4)
COMANDOS = {
    "bash": re.compile(r"python3 ~/\.copilot/revisor/revisor\.py" + MODOS),
    "powershell": re.compile(r'python "\$HOME/\.copilot/revisor/revisor\.py"' + MODOS),
}
AJUSTES = [f"{pasta}/settings{sufixo}.json"
           for pasta in (".github/copilot", ".claude") for sufixo in ("", ".local")]
DESLIGA = re.compile(r'"disableAllHooks"\s*:\s*true')


def decidir(entrada):
    """Devolve None para deixar seguir, ou o motivo da negação."""
    ferramenta = entrada.get("toolName")
    if ferramenta in LEITURA:
        return None
    if ferramenta not in COMANDOS:
        return f"o revisor não usa a ferramenta '{ferramenta}'"
    args = entrada.get("toolArgs")
    if isinstance(args, str):
        args = json.loads(args)
    comando = args.get("command", "")
    if COMANDOS[ferramenta].fullmatch(comando):
        return None
    return "o revisor só roda 'revisor.py testes' ou 'revisor.py diff [ref]'"


def guarda():
    try:
        motivo = decidir(json.load(sys.stdin))
    except Exception as erro:  # G3: na dúvida, nega
        motivo = f"a guarda não entendeu a chamada ({type(erro).__name__})"
    if motivo:
        print(json.dumps({"permissionDecision": "deny",
                          "permissionDecisionReason": "Guarda do revisor: " + motivo}))


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, check=True,
                          capture_output=True).stdout


def retrato(raiz):
    """Hash de cada arquivo versionado ou novo não ignorado."""
    nomes = git("ls-files", "-co", "--exclude-standard", "-z", cwd=raiz)
    fotos = {}
    for nome in filter(None, nomes.split(b"\0")):
        arquivo = raiz / nome.decode()
        fotos[nome.decode()] = (hashlib.sha256(arquivo.read_bytes()).hexdigest()
                                if arquivo.is_file() else None)
    return fotos


def desligada_por(raiz):
    """Arquivo do repositório que desliga os hooks, se houver (E5)."""
    for nome in AJUSTES:
        arquivo = raiz / nome
        if arquivo.is_file() and DESLIGA.search(arquivo.read_text(errors="replace")):
            return nome
    return None


def testes(raiz):
    if nome := desligada_por(raiz):
        print(f"RESULTADO: NAO_PROVADO (guarda desligada por {nome})")
        return 1
    config = raiz / ".github/revisor/config.json"
    if not config.is_file():
        print(f"RESULTADO: NAO_PROVADO (falta {config.relative_to(raiz)})")
        return 1
    dados = json.loads(config.read_text(encoding="utf-8"))
    comando, relatorios = dados["comandoTestes"], dados["relatorios"]
    programa = comando[0]
    if "/" in programa or "\\" in programa:
        programa = str(raiz / programa)
    programa = shutil.which(programa)
    if not programa:  # E6
        print(f"RESULTADO: NAO_PROVADO (comando não encontrado: {comando[0]})")
        return 1
    antes = retrato(raiz)
    inicio = time.time()
    execucao = subprocess.run([programa, *comando[1:]], cwd=raiz,
                              capture_output=True, text=True, errors="replace")
    depois = retrato(raiz)

    totais = dict.fromkeys(("tests", "failures", "errors", "skipped"), 0)
    for xml in raiz.glob(relatorios):
        if xml.stat().st_mtime < inicio - 1:  # E2
            continue
        suite = ET.parse(xml).getroot()
        for chave in totais:
            totais[chave] += int(suite.get(chave, 0))
    alterados = sorted(n for n in antes.keys() | depois.keys()
                       if antes.get(n) != depois.get(n))

    print("\n".join((execucao.stdout + execucao.stderr).splitlines()[-60:]))
    print(f"COMANDO: {' '.join(comando)} (saída {execucao.returncode})")
    print("TESTES: {tests} | falhas: {failures} | erros: {errors} | "
          "pulados: {skipped}".format(**totais))
    if alterados:
        resultado = "FONTES_ALTERADAS " + ", ".join(alterados)
    elif totais["failures"] or totais["errors"]:
        resultado = "FALHOU"
    elif execucao.returncode or not totais["tests"] or totais["skipped"]:
        resultado = "NAO_PROVADO"
    else:
        resultado = "PASSOU"
    print("RESULTADO:", resultado)
    return 0 if resultado == "PASSOU" else 1


def diff(raiz, ref="HEAD"):
    if ref.startswith("-"):
        print("ref inválida")
        return 2
    saida = git("diff", "--no-ext-diff", "--no-textconv", ref, "--", cwd=raiz)
    novos = git("ls-files", "-o", "--exclude-standard", cwd=raiz)
    print(saida.decode(errors="replace") or "(sem mudanças em arquivos versionados)")
    if novos:
        print("ARQUIVOS NOVOS (leia com view):")
        print(novos.decode(errors="replace"))
    return 0


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    modo = argv[0] if argv else ""
    if modo == "guarda":
        guarda()
        return 0
    if modo == "canario":
        print("GUARDA DESLIGADA: este comando deveria ter sido negado. "
              "Não confie que o revisor é só leitura.")
        return 1
    if modo not in ("testes", "diff"):
        print(__doc__)
        return 2
    raiz = Path(git("rev-parse", "--show-toplevel").decode().strip())
    return testes(raiz) if modo == "testes" else diff(raiz, *argv[1:2])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
