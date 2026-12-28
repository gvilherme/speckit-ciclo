"""Entradas locais para o fluxo ciclo. Use Python 3.10+."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
FILES = ("skills/ciclo/SKILL.md", "agents/ciclo-cenarios.agent.md", "agents/ciclo-revisao.agent.md")
COMMANDS = "specify clarify plan tasks analyze implement converge".split()
GATES = {"revisar-spec": "requisitos", "revisar-plano": "desenho", "revisar-entrega": "entrega"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def install():
    home = Path(os.environ.get("COPILOT_HOME") or Path.home() / ".copilot").expanduser()
    items = [(ROOT / f, home / f) for f in FILES]
    for source, target in items:
        require(source.is_file(), f"Arquivo ausente: {source}")
        require(not target.is_symlink() and target.resolve().is_relative_to(home.resolve()),
                f"Destino inseguro: {target}")
        require(not target.exists() or target.read_bytes() == source.read_bytes(),
                f"Versão local diferente. Compare e mova a anterior antes de instalar: {target}")
    for source, target in items:
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as out:
                out.write(source.read_bytes())
        print(target)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check():
    require(Path(".specify/integration.json").is_file(), "Entre na raiz do projeto Spec Kit inicializado.")
    for binary in ("specify", "copilot"):
        require(shutil.which(binary), f"{binary} ausente do PATH.")
    for name in COMMANDS:
        f = Path(".github/skills") / ("speckit-" + name) / "SKILL.md"
        require(f.is_file() and f.stat().st_size, f"Falta {f}. Use a integração Copilot em modo skills.")
    for path in FILES[1:]:
        base = Path(os.environ.get("COPILOT_HOME") or Path.home() / ".copilot").expanduser()
        require((base / path).is_file() or (Path(".github") / path).is_file(),
                f"Falta {path}. Use instalar ou copie os perfis para .github/agents.")
    print("Pré-requisitos locais encontrados. Confirme permissões e acesso ao modelo no CLI.", flush=True)


def validate_feature(stage, folder):
    active = os.environ.get("SPECIFY_FEATURE_DIRECTORY")
    if not active:
        active = read_json(Path(".specify/feature.json")).get("feature_directory")
    require(isinstance(active, str) and active.strip(), "Sem feature ativa.")
    feature = Path(active).resolve()
    require(feature.is_relative_to(Path.cwd()) and feature == Path(folder).resolve(),
            f"Confira o diretório da feature ativa: {feature}")
    names = ["spec.md"] if stage == "requisitos" else ["spec.md", "plan.md", "tasks.md"]
    for name in names:
        path = feature / name
        require(path.resolve().is_relative_to(feature) and path.is_file() and
                path.read_text(encoding="utf-8-sig").strip(), f"Artefato ausente ou vazio: {name}")
    if stage == "entrega":
        tasks = (feature / "tasks.md").read_text(encoding="utf-8-sig")
        require(not re.search(r"^\s*[-*+]\s+\[ \]", tasks, re.M),
                "Há tarefas abertas. Resolva-as, valide e execute converge novamente.")


def resume(args):
    require(re.fullmatch(r"[a-zA-Z0-9_-]+", args.id), "ID inválido.")
    run = Path(".specify/workflows/runs") / args.id
    state = read_json(run / "state.json")
    require(state.get("workflow_id") == "ciclo" and state.get("run_id") == args.id,
            "A execução não pertence a este fluxo.")
    if args.action == "retomar":
        require(state["status"] == "failed", "Use retomar apenas após falha de execução.")
        return ["resume", args.id]
    step = GATES.get(state.get("current_step_id"))
    require(state["status"] == "paused" and step and step == args.etapa,
            f"Etapa divergente ou encerrada. Etapa atual: {step}")
    if args.action == "aprovar":
        validate_feature(step, args.pasta)
    verdict = "approve" if args.action == "aprovar" else "reject"
    return ["resume", args.id, "--input", f"{step}={verdict}"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("instalar")
    commands.add_parser("diagnostico")
    commands.add_parser("iniciar").add_argument("demanda")
    for name in ("aprovar", "rejeitar", "retomar"):
        p = commands.add_parser(name)
        p.add_argument("id")
        if name != "retomar":
            p.add_argument("etapa", choices=list(GATES.values()))
        if name == "aprovar":
            p.add_argument("pasta", help="Diretório da feature revisada, relativo à raiz")
    args = parser.parse_args()
    if args.action == "instalar":
        install()
        return 0
    check()
    if args.action == "diagnostico":
        return 0
    if args.action == "iniciar":
        require(args.demanda.strip(), "Informe uma demanda.")
        call = ["run", str(ROOT / "workflow.yml"), "--input", "demanda=" + args.demanda]
    else:
        call = resume(args)
    env = dict(os.environ, SPECKIT_COPILOT_ALLOW_ALL_TOOLS="0", SPECKIT_ALLOW_ALL_TOOLS="0")
    # No modo sem terminal, o Spec Kit pausa nos gates. Não injete aprovações futuras.
    return subprocess.run(["specify", "workflow", *call, "--json"],
                          env=env, stdin=subprocess.DEVNULL).returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(f"Ciclo: {exc}")
